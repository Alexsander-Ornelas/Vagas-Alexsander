# Revisão diária do Claude (22:10) — deixar o resultado igual ao de antes, gastando pouco

A coleta roda sozinha (GitHub Actions, computador do Alexsander e Google Apps Script). A revisão só faz o que precisa de julgamento.
Regras de economia: nunca abrir navegador; ler só o resumo das vagas (`listar`); usar `ver <id>` só quando o resumo não bastar;
no Gmail usar search_threads com view THREAD_VIEW_SUMMARY e get_thread (PLAIN_TEXT) só quando o resumo não deixar claro.

Preparar: add_repo Alexsander-Ornelas/Vagas-Alexsander (push), clonar, `pip install reportlab --break-system-packages -q` (para os currículos).

1. **Conferir as vagas novas** — `python3 automacao/revisao.py listar`. Para cada uma, aplicar as regras (as mesmas de sempre):
   cargo de dados/BI (Analista de Dados, Engenheiro de Dados, BI e parecidos); só Júnior, Pleno ou sem nível no título;
   sem nível no título + mais de 5 anos exigidos = fora; Brasil só remoto, Brasília/DF qualquer modelo; remota que exige morar
   em outra cidade = fora; PcD exclusiva/afirmativa = fora; a mesma vaga repetida com outro título = fica uma só.
   Fora de Brasília só fica vaga **remota confirmada**: se a descrição falar em híbrido/presencial, citar escritório em outra
   cidade ou não deixar claro que é remota, descartar (o filtro de remoto do LinkedIn às vezes falha).
   Errada → `revisao.py descartar <id> --motivo "..."` (não volta mais). Dado errado (título, empresa, local, modalidade, contrato;
   comum nas vagas do WhatsApp e do Indeed) → `revisao.py corrigir <id> ...`.
2. **Pretensão salarial (mostrada no site)** — para as vagas novas cujo salário é estimativa (fonte começa com "Estimativa" ou "Referência") e que não
   divulgam faixa, pesquisar na web nesta ordem e parar no primeiro nível que achar faixa mensal:
   a) **empresa + cargo** (Glassdoor, Indeed, vaga da própria empresa): `"<empresa> <cargo> salário"`;
   b) **cargo + local da vaga**: `"<cargo> <nível> salário <cidade/UF>"` (Brasília/DF para vagas de Brasília; para vaga remota, o Brasil). Use fonte que
      detalhe o local (Robert Half, Indeed, Jooble, Portal Salário/CAGED); não usar valor de outra cidade como se fosse da vaga;
   c) só se nada servir, manter a estimativa geral por cargo e nível.
   Gravar com `revisao.py salario <id> --valor "R$ X – R$ Y/mês" --fonte "<Fonte>: <empresa+cargo | cargo em Brasília/DF | cargo no Brasil> (N salários; faixa típica)" --url <link>`.
   A fonte deve dizer qual nível foi usado (empresa+cargo ou cargo+local), pois é isso que aparece no site.
   Isto vale só para o que o site mostra; a pretensão digitada nos formulários segue `automacao/PRETENSAO_SALARIAL.md`.
   No máximo 15 por dia; vaga internacional: valor em US$ quando a fonte for em dólar.
3. **Alertas de outros sites no Gmail** (o Indeed já entra sozinho) — `after:<ontem AAAA/MM/DD> (from:glassdoor.com OR from:jobseeker.com OR
   from:jobalerts-noreply@linkedin.com OR from:catho.com.br OR from:infojobs.com.br OR from:vagas.com.br OR from:gupy.io OR from:solides.com.br)`.
   Vagas que passarem nas regras e ainda não estiverem no site (comparar empresa + cargo com o `listar --desde <7 dias atrás>`) vão para
   `busca_revisao.json` no formato `{id, src:[plataforma], tit, emp, dia, mod, loc, ct, tipo, link, desc}` e
   `python3 automacao/rodar.py busca_revisao.json` (gera currículo e entra no site). Apagar o busca_revisao.json depois.
4. **Status das candidaturas** — `revisao.py status-hoje` mostra o que o Apps Script mudou hoje; conferir cada mudança no e-mail de origem.
   Depois, os e-mails de candidatura desde ontem (`after:<ontem> -from:me subject:(candidatura OR inscrição OR "processo seletivo" OR feedback
   OR devolutiva OR retorno OR application OR entrevista OR teste OR etapa)` e `from:jobs-noreply@linkedin.com`) que não viraram mudança:
   classificar (recusa → Não avançou; vaga cancelada/fechada → Vaga cancelada; congelada/pausada → continua Em andamento com a nota;
   teste/entrevista/próxima etapa → Em andamento com o que foi pedido e a data; confirmação → Aguardando retorno; banco de talentos → Banco de talentos)
   e gravar com `revisao.py status ...` (já existe) ou `revisao.py nova-candidatura ...` (não existe). Candidatura feita por fora para uma vaga que
   está no site: `python3 automacao/marcar_candidatura.py --status enviada --nome "Empresa|trecho do cargo" --data <AAAA-MM-DD> --etapa
   "Candidatura feita por você (confirmação por e-mail em DD/MM)" --status-js dados/status.js -- dados/vagas.js`.
5. **Publicar** — `git pull --rebase`, `git add -A dados curriculos automacao/descartadas.json`, commit "Revisão diária DD/MM: ...", push.
6. **Resumo para o Alexsander** (SendUserMessage + PushNotification), curto, em português: vagas novas do dia (cargo · empresa · plataforma),
   o que foi descartado e por quê, salários pesquisados, mudanças de status (destacando teste/entrevista que pedem ação dele) e
   falhas da coleta (ver automacao/log_publicas.json e as mensagens dos commits "Busca automática" do dia). Link: https://alexsander-ornelas.github.io/Vagas-Alexsander/

Nunca: candidatar-se, responder/apagar e-mails, mexer em contas, abrir navegador, criar conta, digitar senha ou código.

## Passo extra — última busca do dia (20h): conferir TODAS as candidaturas abertas (pedido do Alexsander, 08/12/2026)
Na última busca de 4 em 4 h (20h, rodando no computador dele com Claude in Chrome logado) e antes do resumo das 22:10:
1. Pegar todas as candidaturas em **Em andamento**, **Aguardando retorno** e **Banco de talentos** (`dados/status.js`).
2. Para cada uma, ver o estado real **no e-mail (Gmail, só leitura) e na plataforma** (Gupy, LinkedIn, Indeed etc.) e atualizar com
   `revisao.py status ...`: recusa → Não avançou; vaga fechada/cancelada → Vaga cancelada; sem resposta por muito tempo → Encerrada sem retorno;
   teste/entrevista/documento pedido → Em andamento com o que foi pedido e a data (aparece em "precisa de atenção"); nova etapa → atualizar etapa_atual/etapas_total.
3. Ordem exibida na aba Status (já aplicada em `status.html`): 1) etapas mais longes; 2) precisam de atenção; 3) aguardando retorno;
   4) não avançou; 5) vaga cancelada; 6) encerrada sem retorno.
4. Publicar (commit + push) e incluir no resumo o que mudou. Nunca responder/apagar e-mails, nunca digitar senha/código; fechar as abas que abrir.
5. **Site sem login (pedido do Alexsander, 08/12/2026):** usar a opção "Entrar com Google" e escolher a conta ornelasalexsander@gmail.com,
   já logada no Chrome (vale para Gupy, Sólides e os demais sites). Não digitar senha, código, CPF ou RG e não criar conta nova;
   se o site pedir algum desses, ou o Google pedir mais que nome e e-mail, parar nesse site e avisar no resumo.

   Quando a tela pedir cadastro mas oferecer "Entrar com Google" (ou Gmail), usar essa opção para entrar na conta que ele já tem,
   com ornelasalexsander@gmail.com. Se ela for criar uma conta nova (pedir para completar cadastro ou aceitar termos de novo usuário),
   não concluir: avisar no resumo qual site é, para o Alexsander criar a conta; depois disso, entrar normalmente.
