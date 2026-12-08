/**
 * Automação de vagas do Alexsander — parte do Gmail (roda no Google Apps Script, sem o Claude).
 *
 * 1) atualizarStatusPeloEmail()  — de 2 em 2 horas: lê os e-mails de candidatura, classifica por regras
 *    (recusa, vaga cancelada, teste/entrevista, confirmação, banco de talentos) e atualiza dados/status.js no GitHub.
 *    Confirmação de candidatura feita por fora para uma vaga do site: a vaga sai de Vagas e entra em Status.
 *    Candidatura "Aguardando retorno" com mais de 30 dias vira "Encerrada sem retorno".
 * 2) enviarResumoDiario()  — às 23h: e-mail "Vagas Aplicadas pelo site" com as candidaturas automáticas
 *    e, no fim, os e-mails de candidatura que as regras não souberam classificar (para você olhar).
 *
 * Configuração (uma vez): ver LEIA-ME.md nesta mesma pasta.
 */

const REPO = 'Alexsander-Ornelas/Vagas-Alexsander';
const PARA = 'ornelasalexsander@gmail.com';
const SITE = 'https://alexsander-ornelas.github.io/Vagas-Alexsander/status.html';
const TZ = 'America/Sao_Paulo';

// ---------------------------------------------------------------- instalação
function instalar() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('atualizarStatusPeloEmail').timeBased().everyHours(2).create();
  ScriptApp.newTrigger('enviarResumoDiario').timeBased().atHour(23).nearMinute(0).everyDays(1).inTimezone(TZ).create();
  const p = PropertiesService.getScriptProperties();
  if (!p.getProperty('ULTIMO')) p.setProperty('ULTIMO', String(Math.floor(Date.now() / 1000) - 3 * 86400));
  if (!p.getProperty('GITHUB_TOKEN')) throw new Error('Falta a propriedade GITHUB_TOKEN (Configurações do projeto → Propriedades do script).');
  Logger.log('Pronto: status de 2 em 2 horas e resumo às 23h.');
}

// ---------------------------------------------------------------- utilidades
function norm(s) {
  return String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
}
function hojeISO(d) { return Utilities.formatDate(d || new Date(), TZ, 'yyyy-MM-dd'); }
function ddmm(d) { return Utilities.formatDate(d, TZ, 'dd/MM/yyyy'); }
function agoraISO() { return Utilities.formatDate(new Date(), TZ, "yyyy-MM-dd'T'HH:mm:ssXXX"); }

function gh(path, opts) {
  const token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  const o = Object.assign({ muteHttpExceptions: true, headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json' } }, opts || {});
  const r = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + path, o);
  if (r.getResponseCode() >= 300) throw new Error('GitHub ' + r.getResponseCode() + ': ' + r.getContentText().slice(0, 300));
  return JSON.parse(r.getContentText());
}
function lerArquivo(caminho) {
  const j = gh('/contents/' + caminho + '?ref=main');
  const txt = Utilities.newBlob(Utilities.base64Decode(j.content.replace(/\n/g, ''))).getDataAsString('UTF-8');
  return { sha: j.sha, cab: txt.slice(0, txt.indexOf('{')), dados: JSON.parse(txt.slice(txt.indexOf('{'), txt.lastIndexOf('}') + 1)) };
}
function gravarArquivo(caminho, arq, mensagem) {
  const txt = arq.cab + JSON.stringify(arq.dados, null, 1) + ';\n';
  gh('/contents/' + caminho, { method: 'put', contentType: 'application/json', payload: JSON.stringify({
    message: mensagem, branch: 'main', sha: arq.sha,
    content: Utilities.base64Encode(Utilities.newBlob(txt, 'text/plain').getBytes()),
    committer: { name: 'Automacao Vagas', email: 'Alexsander-Ornelas@users.noreply.github.com' } }) });
}

// ---------------------------------------------------------------- classificação
const REGRAS = [
  ['Em andamento', /(temporariamente )?(congelad|pausad|em pausa|suspens)[^.]{0,80}(n[aã]o foi cancelad|retomad|retomar)|n[aã]o foi cancelad[oa]|on hold|paused/i],
  ['Vaga cancelada', /(vaga|processo|posi[cç][aã]o)[^.]{0,40}(cancelad|encerrad|suspens|descontinuad|congelad)|n[aã]o (est[aá]|estamos) mais recrutando|position (has been|was) (filled|closed|cancel)|no longer (hiring|recruiting|accepting)|job (has been|was) (closed|filled)/i],
  ['Não avançou', /infelizmente|n[aã]o (seguir[aá]|seguiremos|vamos seguir|foi selecionad|avan[cç]ou|avan[cç]ar[aá])|optamos por (seguir|dar continuidade) com|decidimos (seguir|n[aã]o)|outros? candidat[oa]s?[^.]{0,40}(perfil|alinhad)|unfortunately|not (be )?moving forward|decided (not )?to (move|proceed|pursue)|other candidates|not selected|n[aã]o (ser[aá]|ir[aá]) poss[ií]vel (seguir|dar)/i],
  ['Banco de talentos', /banco de talentos|talent (pool|community)|vagas futuras|futuras oportunidades/i],
  ['Em andamento', /(\bteste\b|desafio|\bcase t[eé]cnico|assessment|avalia[cç][aã]o (t[eé]cnica|online|comportamental)|\bdisc\b|entrevista|interview|bate[- ]papo|pr[oó]xima etapa|next (step|stage)|agendar|agendamento|convite para)/i],
  ['Aguardando retorno', /candidatura (foi )?(enviada|recebida|confirmada|realizada|registrada|conclu[ií]da)|inscri[cç][aã]o (foi )?(realizada|confirmada|conclu[ií]da|recebida)|application (was )?(received|submitted|sent)|thank(s| you) for (applying|your application|your interest)|obrigad[oa] (por|pela) (se candidatar|sua candidatura|seu interesse)|recebemos (a )?sua candidatura/i],
];
const ETAPA = {
  'Vaga cancelada': 'Vaga cancelada pela empresa',
  'Não avançou': 'Candidatura recusada',
  'Banco de talentos': 'Seu currículo está no banco de talentos da empresa',
  'Aguardando retorno': 'Candidatura confirmada',
};

function classificar(texto) {
  for (const [status, rx] of REGRAS) {
    const m = texto.match(rx);
    if (m) {
      let etapa = ETAPA[status];
      if (status === 'Em andamento' && /congelad|pausad|em pausa|suspens|on hold|paused|n[aã]o foi cancelad/i.test(m[0])) return { status, etapa: 'Processo pausado temporariamente pela empresa' };
      if (status === 'Em andamento') etapa = (/entrevista|interview|bate[- ]papo/i.test(m[0]) ? 'Entrevista' : /disc/i.test(m[0]) ? 'Teste DISC' : /teste|desafio|case|assessment|avalia/i.test(m[0]) ? 'Teste/avaliação' : 'Próxima etapa') + ' solicitado(a)';
      return { status, etapa };
    }
  }
  return null;
}

// Tenta tirar cargo e empresa do assunto (LinkedIn, Gupy e padrões comuns)
function cargoEmpresaDoAssunto(assunto, corpo) {
  const pads = [
    /candidatura (?:para|a|à|ao|na vaga(?: de)?) (.+?) (?:na|no|em|at) (.+?)(?:\s*[-|·]|$)/i,
    /application (?:for|to) (?:the )?(.+?) (?:position |role )?at (.+?)(?:\s*[-|·]|$)/i,
    /vaga (?:de )?(.+?) (?:na|no|da|do) (.+?)(?:\s*[-|·]|$)/i,
  ];
  for (const rx of pads) { const m = assunto.match(rx); if (m) return { cargo: m[1].trim(), empresa: m[2].trim() }; }
  const m = corpo.match(/(?:vaga|posi[cç][aã]o|position|role)(?: de| of| para)?:?\s+([^\n.]{4,80}?)(?:\s+(?:na|no|at|da|do)\s+([^\n.,]{2,60}))?[\n.]/i);
  return m ? { cargo: m[1].trim(), empresa: (m[2] || '').trim() } : { cargo: '', empresa: '' };
}

function empresaDoRemetente(from) {
  const nome = (from.match(/^\s*"?([^"<]+?)"?\s*</) || [, ''])[1];
  return nome.replace(/\b(via|recrutamento|recruiting|talent|careers?|vagas|jobs?|no-?reply|gupy|inhire|greenhouse|workday|ashby|lever|solides|linkedin)\b/gi, '').replace(/[|\-–·]+/g, ' ').trim();
}

// Acha a candidatura (ou vaga) que o e-mail menciona: empresa no texto + palavras do cargo
function casar(lista, texto, empresaHint, cargoHint) {
  const t = ' ' + norm(texto) + ' ';
  const fortes = w => (w.length > 2 || w === 'bi') && !/^\d+$/.test(w) && !/^(de|da|do|em|na|no|para|com|dados|data|analista|analyst|pleno|junior|jr|remoto|remote|vaga|the|and)$/.test(w);
  const pontua = c => {
    const ne = norm(c.empresa).replace(/\b(ltda|s a|sa|brasil|brazil|group|grupo|inc|tecnologia|consultoria|solucoes|servicos)\b/g, ' ').trim().split(' ').filter(w => w.length > 1).slice(0, 2).join(' ');
    if (!ne || ne.length < 2) return 0;
    const emp = t.includes(' ' + ne + ' ') || (empresaHint && norm(empresaHint).includes(ne));
    if (!emp) return 0;
    const pc = norm(c.titulo).split(' ').filter(fortes);
    const alvo = cargoHint ? ' ' + norm(cargoHint) + ' ' : t;
    const hits = pc.filter(w => alvo.includes(' ' + w + ' ')).length;
    if (cargoHint && pc.length && !hits) return 0; // cargo do e-mail não bate com o desta candidatura
    return 1 + hits / Math.max(1, pc.length);
  };
  // desempate: cargo idêntico ao do e-mail > processo ainda ativo > candidatura mais recente
  const fim = ['Não avançou', 'Vaga cancelada', 'Encerrada sem retorno'];
  const extra = c => (cargoHint && norm(c.titulo) === norm(cargoHint) ? 0.5 : 0) + (fim.indexOf(c.status) < 0 ? 0.2 : 0);
  const r = lista.map(c => [pontua(c), c]).filter(x => x[0] > 0).map(x => [x[0] + extra(x[1]), x[1]])
    .sort((a, b) => b[0] - a[0] || String(b[1].data_aprox || '').localeCompare(String(a[1].data_aprox || '')));
  if (!r.length) return null;
  if (r.length > 1 && r[0][0] === r[1][0] && r[0][0] < 1.5 && norm(r[0][1].titulo) !== norm(r[1][1].titulo)) return 'ambiguo';
  return r[0][1];
}

// ---------------------------------------------------------------- 1) status pelo e-mail
function atualizarStatusPeloEmail() {
  try { coletarAlertasIndeed(); } catch (e) { Logger.log('Alertas do Indeed: ' + e); }
  try { coletarAlertasLinkedIn(); } catch (e) { Logger.log('Alertas do LinkedIn: ' + e); }
  const props = PropertiesService.getScriptProperties();
  const ultimo = Number(props.getProperty('ULTIMO') || 0);
  const feitos = JSON.parse(props.getProperty('FEITOS') || '[]');
  const revisar = JSON.parse(props.getProperty('REVISAR') || '[]');
  const q = 'after:' + ultimo + ' -from:me -from:jobalerts-noreply@linkedin.com -from:jobalert.indeed.com -from:match.indeed.com ' +
    '(subject:(candidatura OR inscrição OR inscricao OR "processo seletivo" OR feedback OR devolutiva OR retorno OR application OR entrevista OR interview OR teste OR etapa OR vaga) ' +
    'OR from:jobs-noreply@linkedin.com)';
  const threads = GmailApp.search(q, 0, 100);
  const msgs = [];
  threads.forEach(th => th.getMessages().forEach(m => {
    if (m.getDate().getTime() / 1000 > ultimo && feitos.indexOf(m.getId()) < 0) msgs.push(m);
  }));
  if (!msgs.length) { props.setProperty('ULTIMO', String(Math.floor(Date.now() / 1000) - 600)); encerrarAntigas(); return; }
  msgs.sort((a, b) => a.getDate() - b.getDate());

  const st = lerArquivo('dados/status.js'), vg = lerArquivo('dados/vagas.js');
  const C = st.dados.candidaturas, V = vg.dados.vagas;
  let mudouSt = false, mudouVg = false;
  const log = [];

  msgs.forEach(m => {
    const assunto = m.getSubject() || '', from = m.getFrom() || '';
    const corpo = (m.getPlainBody() || '').slice(0, 6000);
    const texto = assunto + '\n' + corpo;
    // LinkedIn "Sua candidatura a ..." usa o modelo application_rejected = recusa
    let cls = /jobs-noreply@linkedin\.com/.test(from) && /email_jobs_application_rejected|candidatura a /i.test(texto) && !/foi enviada/i.test(texto)
      ? { status: 'Não avançou', etapa: 'Candidatura recusada' } : classificar(texto);
    if (/jobs-noreply@linkedin\.com/.test(from) && /foi enviada|was sent/i.test(assunto)) cls = { status: 'Aguardando retorno', etapa: 'Candidatura enviada pelo LinkedIn' };
    feitos.push(m.getId());
    if (!cls) return;
    const ce = cargoEmpresaDoAssunto(assunto, corpo);
    const empHint = ce.empresa || empresaDoRemetente(from);
    const quando = ddmm(m.getDate()), origem = (from.match(/@([\w.-]+)/) || [, ''])[1];
    const obs = 'E-mail de ' + (empresaDoRemetente(from) || origem) + ' em ' + quando;
    const link = 'https://mail.google.com/mail/u/0/#all/' + m.getId();

    const c = casar(C, texto, empHint, ce.cargo);
    if (c && c !== 'ambiguo') {
      const fim = ['Não avançou', 'Vaga cancelada', 'Encerrada sem retorno'];
      // não "rebaixa": confirmação não desfaz recusa/andamento
      if (cls.status === 'Aguardando retorno' && c.status !== 'Aguardando retorno') return;
      if (fim.indexOf(c.status) >= 0 && cls.status !== c.status && cls.status !== 'Em andamento') return;
      c.status = cls.status; c.etapa = (c.etapas_total && cls.status === 'Em andamento' ? 'Etapa ' + c.etapa_atual + ' de ' + c.etapas_total + ' · ' : '') + cls.etapa + (cls.status === 'Em andamento' ? ' (' + quando + ')' : '');
      if (cls.status !== 'Em andamento') { c.etapa_atual = null; c.etapas_total = null; }
      c.observacao = obs; c.fonte_email = true; mudouSt = true;
      log.push(c.empresa + ' — ' + c.titulo + ': ' + cls.status);
      return;
    }
    if (c === 'ambiguo') { revisar.push({ data: quando, assunto: assunto.slice(0, 120), motivo: 'mais de uma candidatura parecida', link }); return; }

    // não está em Status: se for confirmação de uma vaga do site, ela sai de Vagas e entra em Status
    const v = cls.status !== 'Não avançou' ? casar(V.filter(x => !(x.candidatura && x.candidatura.status === 'enviada')), texto, empHint, ce.cargo) : null;
    const dataISO = hojeISO(m.getDate());
    if (v && v !== 'ambiguo') {
      v.candidatura = { status: 'enviada', data: dataISO, obs: 'Candidatura feita por você (confirmação por e-mail em ' + quando + ')' };
      C.push({ titulo: v.titulo, empresa: v.empresa, local: [v.local, v.modalidade].filter(Boolean).join(' · '), plataforma: (v.plataformas || [''])[0],
        candidatura: ddmm(m.getDate()), data_aprox: dataISO, status: cls.status, etapa: cls.status === 'Aguardando retorno' ? 'Candidatura feita por você (confirmação por e-mail em ' + quando + ')' : cls.etapa,
        etapa_atual: null, etapas_total: null, observacao: obs, link: v.link, fonte_email: true });
      mudouSt = mudouVg = true; log.push(v.empresa + ' — ' + v.titulo + ': saiu de Vagas (' + cls.status + ')');
      return;
    }
    if (ce.cargo && empHint) {
      C.push({ titulo: ce.cargo, empresa: empHint, local: '', plataforma: origem.replace(/^(mail|email|e|no-?reply)\./, ''), candidatura: '', data_aprox: dataISO,
        status: cls.status, etapa: cls.etapa, etapa_atual: null, etapas_total: null, observacao: obs,
        link: 'https://mail.google.com/mail/u/0/#search/' + encodeURIComponent(empHint), fonte_email: true });
      mudouSt = true; log.push(empHint + ' — ' + ce.cargo + ': nova (' + cls.status + ')');
      return;
    }
    revisar.push({ data: quando, assunto: assunto.slice(0, 120), motivo: 'não achei a vaga/empresa (' + cls.status + ')', link });
  });

  if (encerrarAntigas(st)) mudouSt = true;
  if (mudouSt) {
    st.dados.email_lido_em = 'Gmail, lido em ' + Utilities.formatDate(new Date(), TZ, "dd/MM/yyyy 'às' HH:mm");
    gravarArquivo('dados/status.js', st, 'Status pelo e-mail (Apps Script): ' + (log.length ? log.slice(0, 5).join('; ') : 'candidaturas antigas encerradas'));
  }
  if (mudouVg) gravarArquivo('dados/vagas.js', vg, 'Vaga(s) com candidatura feita por fora saem de Vagas (Apps Script)');
  props.setProperty('FEITOS', JSON.stringify(feitos.slice(-800)));
  props.setProperty('REVISAR', JSON.stringify(revisar.slice(-60)));
  props.setProperty('ULTIMO', String(Math.floor(Date.now() / 1000) - 600));
  Logger.log(log.join('\n') || 'nada mudou');
}

// "Aguardando retorno" há mais de 30 dias -> "Encerrada sem retorno". Sem argumento: lê e grava sozinho.
function encerrarAntigas(st) {
  const sozinho = !st;
  st = st || lerArquivo('dados/status.js');
  const limite = hojeISO(new Date(Date.now() - 30 * 86400000));
  let mudou = false;
  st.dados.candidaturas.forEach(c => {
    if (c.status === 'Aguardando retorno' && c.data_aprox && c.data_aprox < limite) {
      c.status = 'Encerrada sem retorno'; c.etapa = 'Sem retorno há mais de 30 dias'; mudou = true;
    }
  });
  if (sozinho && mudou) gravarArquivo('dados/status.js', st, 'Status: candidaturas sem retorno há mais de 30 dias encerradas (Apps Script)');
  return mudou;
}

// ---------------------------------------------------------------- 2) resumo das 23h
function enviarResumoDiario() {
  const props = PropertiesService.getScriptProperties();
  const hoje = hojeISO();
  if (props.getProperty('RESUMO_ENVIADO') === hoje) return; // nunca duas vezes no mesmo dia
  const r = UrlFetchApp.fetch('https://raw.githubusercontent.com/' + REPO + '/main/dados/status.js?t=' + Date.now(), { muteHttpExceptions: true });
  const txt = r.getContentText();
  const C = JSON.parse(txt.slice(txt.indexOf('{'), txt.lastIndexOf('}') + 1)).candidaturas;
  const auto = C.filter(c => c.automatica || /pela automa[cç][aã]o/i.test(c.etapa || ''));
  const quando = c => c.aplicada_em || c.data_aprox || '';
  auto.sort((a, b) => quando(b).localeCompare(quando(a)));
  const fmt = c => {
    if (c.aplicada_em) { const d = new Date(c.aplicada_em); return Utilities.formatDate(d, TZ, 'dd/MM/yyyy HH:mm'); }
    return c.data_aprox ? c.data_aprox.split('-').reverse().join('/') + ' (horário não registrado)' : 'não registrado';
  };
  const local = c => { const m = (c.etapa || '').match(/·\s*(site da empresa[^·]*)/i); return c.plataforma + (m ? ' → ' + m[1].trim() : ''); };
  const deHoje = auto.filter(c => quando(c).slice(0, 10) === hoje).length;
  const esc = s => String(s || '').replace(/[&<>]/g, x => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[x]));
  let html = '<div style="font-family:Arial,sans-serif;font-size:14px;color:#222">';
  html += '<p><b>Total de candidaturas automáticas: ' + auto.length + '</b> &nbsp;|&nbsp; <b>Feitas hoje (' + ddmm(new Date()) + '): ' + deHoje + '</b></p>';
  let txtp = 'Total de candidaturas automáticas: ' + auto.length + ' | Feitas hoje: ' + deHoje + '\n\n';
  if (auto.length) {
    html += '<table cellpadding="8" cellspacing="0" border="1" style="border-collapse:collapse;border-color:#ccc;font-size:14px"><tr style="text-align:left;background:#f3f3f3">' +
      '<th>Local da candidatura (Plataforma)</th><th>Nome da vaga</th><th>Nome da empresa</th><th>Data e horário (Brasília)</th><th>Status atual</th></tr>';
    auto.forEach((c, i) => {
      html += '<tr><td>' + esc(local(c)) + '</td><td>' + esc(c.titulo) + '</td><td>' + esc(c.empresa) + '</td><td>' + fmt(c) + '</td><td>' + esc(c.status) + '</td></tr>';
      txtp += (i + 1) + ') ' + local(c) + ' | ' + c.titulo + ' | ' + c.empresa + ' | ' + fmt(c) + ' | ' + c.status + '\n';
    });
    html += '</table>';
  } else { html += '<p>Ainda não há candidaturas feitas pelo site.</p>'; txtp += 'Ainda não há candidaturas feitas pelo site.\n'; }
  const revisar = JSON.parse(props.getProperty('REVISAR') || '[]');
  if (revisar.length) {
    html += '<p style="margin-top:20px"><b>E-mails de candidatura que as regras não souberam classificar (' + revisar.length + '):</b></p><ul>';
    revisar.forEach(x => { html += '<li>' + x.data + ' — <a href="' + x.link + '">' + esc(x.assunto) + '</a> <i>(' + esc(x.motivo) + ')</i></li>'; txtp += '\nRevisar: ' + x.data + ' — ' + x.assunto; });
    html += '</ul>';
  }
  html += '<p style="margin-top:16px">Acompanhe tudo no site: <a href="' + SITE + '">' + SITE + '</a></p></div>';
  MailApp.sendEmail({ to: PARA, subject: 'Vagas Aplicadas pelo site', htmlBody: html, body: txtp + '\nSite: ' + SITE });
  props.setProperty('RESUMO_ENVIADO', hoje);
  props.setProperty('REVISAR', '[]');
}

// ---------------------------------------------------------------- 3) vagas dos alertas do Indeed (e-mail)
// O Indeed bloqueia busca automatizada; os alertas por e-mail são o caminho permitido. Cada vaga do alerta vira um
// registro em automacao/busca_email.json; o GitHub Actions aplica os filtros, gera o currículo e publica.
function coletarAlertasIndeed() {
  const props = PropertiesService.getScriptProperties();
  const desde = Number(props.getProperty('ULTIMO_INDEED') || Math.floor(Date.now() / 1000) - 2 * 86400);
  const threads = GmailApp.search('from:jobalert.indeed.com after:' + desde, 0, 50);
  const novas = [];
  threads.forEach(th => th.getMessages().forEach(m => {
    if (m.getDate().getTime() / 1000 <= desde) return;
    const quando = m.getDate();
    const remotoAlerta = /remoto/i.test(m.getSubject() + ' ' + (m.getPlainBody() || '').slice(0, 200));
    (m.getPlainBody() || '').split(/\n\s*\n/).forEach(bloco => {
      const jk = (bloco.match(/[?&]jk=([0-9a-f]{16})/) || [])[1];
      if (!jk) return;
      const L = bloco.split('\n').map(x => x.trim()).filter(x => x && !/^https?:/.test(x));
      if (L.length < 2) return;
      const tit = L[0], empLoc = L[1], i = empLoc.lastIndexOf(' - ');
      const emp = i > 0 ? empLoc.slice(0, i) : empLoc, loc = i > 0 ? empLoc.slice(i + 3) : '';
      const sal = (L.find(x => /^R\$/.test(x)) || '');
      const idade = L.find(x => /^(h[áa] \d+ dias?|Recém publicada|Publicada hoje|hoje|ontem)/i.test(x)) || '';
      const dias = /(\d+) dias?/.test(idade) ? Number(idade.match(/(\d+) dias?/)[1]) : (/ontem/i.test(idade) ? 1 : 0);
      const dia = hojeISO(new Date(quando.getTime() - dias * 86400000));
      const trecho = L.slice(2).filter(x => x !== sal && x !== idade && !/Candidate-se facilmente/i.test(x)).join(' ');
      novas.push({ id: 'indeed-' + jk, src: ['Indeed'], tit, emp, dia, loc_txt: loc, remoto: remotoAlerta || /remoto|home ?office/i.test(loc),
        sal: sal.replace(/ por mês/, '/mês'), link: 'https://br.indeed.com/viewjob?jk=' + jk, desc: trecho });
    });
  }));
  props.setProperty('ULTIMO_INDEED', String(Math.floor(Date.now() / 1000) - 600));
  if (!novas.length) return;
  const caminho = 'automacao/busca_email.json';
  let atual = { sha: null, lista: [] };
  try {
    const j = gh('/contents/' + caminho + '?ref=main');
    atual = { sha: j.sha, lista: JSON.parse(Utilities.newBlob(Utilities.base64Decode(j.content.replace(/\n/g, ''))).getDataAsString('UTF-8')) };
  } catch (e) { /* arquivo ainda não existe */ }
  const ids = new Set(atual.lista.map(v => v.id));
  const limite = hojeISO(new Date(Date.now() - 7 * 86400000));
  const lista = atual.lista.filter(v => v.dia >= limite).concat(novas.filter(v => !ids.has(v.id)));
  const txt = JSON.stringify(lista, null, 1);
  gh('/contents/' + caminho, { method: 'put', contentType: 'application/json', payload: JSON.stringify(Object.assign({
    message: 'Alertas do Indeed por e-mail: ' + novas.length + ' vaga(s) recebida(s) (Apps Script)', branch: 'main',
    content: Utilities.base64Encode(Utilities.newBlob(txt, 'text/plain').getBytes()),
    committer: { name: 'Automacao Vagas', email: 'Alexsander-Ornelas@users.noreply.github.com' } }, atual.sha ? { sha: atual.sha } : {})) });
  Logger.log('Alertas do Indeed: ' + novas.length + ' vaga(s) enviadas ao GitHub');
}

// ---------------------------------------------------------------- 4) vagas dos alertas do LinkedIn (e-mail)
// O LinkedIn limita a busca pública feita por robô; os alertas de vaga por e-mail chegam sempre. Cada vaga do alerta
// (cargo, empresa, local, número) vira um registro em automacao/busca_linkedin_email.json; o coletor da busca abre a página
// pública de cada vaga nova só para confirmar a modalidade (remoto/híbrido) e aplica os mesmos filtros.
function coletarAlertasLinkedIn() {
  const props = PropertiesService.getScriptProperties();
  const desde = Number(props.getProperty('ULTIMO_LINKEDIN') || Math.floor(Date.now() / 1000) - 8 * 86400);
  const threads = GmailApp.search('from:jobalerts-noreply@linkedin.com after:' + desde, 0, 100);
  const novas = [];
  threads.forEach(th => th.getMessages().forEach(m => {
    if (m.getDate().getTime() / 1000 <= desde) return;
    const dia = hojeISO(m.getDate());
    (m.getPlainBody() || '').split(/\n-{10,}\n/).forEach(bloco => {
      const id = (bloco.match(/linkedin\.com\/comm\/jobs\/view\/(\d+)/) || [])[1];
      if (!id) return;
      let L = bloco.split('\n').map(x => x.trim()).filter(x => x);
      const k = L.findIndex(x => /Isso é baseado no seu alerta/i.test(x));
      if (k >= 0) L = L.slice(k + 1);
      if (L.length < 3 || /^Visualizar vaga/i.test(L[2])) return;
      novas.push({ id: id, t: L[0], c: L[1], l: L[2], dia: dia });
    });
  }));
  props.setProperty('ULTIMO_LINKEDIN', String(Math.floor(Date.now() / 1000) - 600));
  if (!novas.length) return;
  const caminho = 'automacao/busca_linkedin_email.json';
  let atual = { sha: null, lista: [] };
  try {
    const j = gh('/contents/' + caminho + '?ref=main');
    atual = { sha: j.sha, lista: JSON.parse(Utilities.newBlob(Utilities.base64Decode(j.content.replace(/\n/g, ''))).getDataAsString('UTF-8')) };
  } catch (e) { /* arquivo ainda não existe */ }
  const ids = new Set(atual.lista.map(v => v.id));
  const limite = hojeISO(new Date(Date.now() - 10 * 86400000));
  const lista = atual.lista.filter(v => v.dia >= limite).concat(novas.filter((v, i, a) => !ids.has(v.id) && a.findIndex(x => x.id === v.id) === i));
  const txt = JSON.stringify(lista, null, 1);
  gh('/contents/' + caminho, { method: 'put', contentType: 'application/json', payload: JSON.stringify(Object.assign({
    message: 'Alertas do LinkedIn por e-mail: ' + novas.length + ' vaga(s) recebida(s) (Apps Script)', branch: 'main',
    content: Utilities.base64Encode(Utilities.newBlob(txt, 'text/plain').getBytes()),
    committer: { name: 'Automacao Vagas', email: 'Alexsander-Ornelas@users.noreply.github.com' } }, atual.sha ? { sha: atual.sha } : {})) });
  Logger.log('Alertas do LinkedIn: ' + novas.length + ' vaga(s) enviadas ao GitHub');
}

// Teste manual: manda o resumo agora sem marcar o dia como enviado (o das 23h continua valendo)
function testarResumo() {
  const p = PropertiesService.getScriptProperties();
  const antes = p.getProperty('RESUMO_ENVIADO'), rev = p.getProperty('REVISAR');
  p.deleteProperty('RESUMO_ENVIADO');
  enviarResumoDiario();
  if (antes) p.setProperty('RESUMO_ENVIADO', antes); else p.deleteProperty('RESUMO_ENVIADO');
  if (rev) p.setProperty('REVISAR', rev);
}
