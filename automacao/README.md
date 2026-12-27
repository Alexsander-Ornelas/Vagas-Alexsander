# Automação de vagas — como funciona (versão econômica, desde 06/12/2026)

O repositório é a **fonte única** dos dados do site (`dados/vagas.js`, `dados/status.js`, `curriculos/<id>.pdf`).
Quase tudo roda sem o Claude:

| Parte | Onde roda | Quando |
|---|---|---|
| Gupy, Sólides, Trampos, LinkedIn (busca pública) | GitHub Actions — `.github/workflows/busca.yml` → `coletar_publicas.py` | 00, 04, 08, 12, 16, 20h |
| Catho, InfoJobs, Vagas.com.br, WhatsApp Dados BSB, posts de vaga no feed do LinkedIn (busca de conteúdo, só leitura) | Computador do Alexsander — `local/coletar_local.py` (Agendador do Windows, Chrome com perfil próprio) | 00:20, 04:20, … |
| Filtros, currículo por vaga, `vagas.js`, publicação | `filtros.py`, `rodar.py` → `rodada.py` → `gerar_curriculo.py` | em cada coleta |
| Indeed (pelos alertas de vaga no e-mail: analista de dados e engenheiro de dados remoto, dados em Brasília) | Apps Script grava `busca_email.json` → GitHub Actions filtra (`filtrar_email.py`) e publica | de 2 em 2 h |
| Status pelo Gmail + e-mail das 23h | Google Apps Script — `google_apps_script/Codigo.gs` | de 2 em 2 h / 23h |
| Revisão diária (regras, salário pesquisado, alertas de outros sites, status duvidoso, resumo) | Claude (tarefa agendada) seguindo `REVISAO.md` com `revisao.py` | 22:10 |
| Candidaturas pedidas pelo botão Candidatar | Claude (tarefa agendada), só quando há issue `[Candidatar]` aberta | 09:47, 13:47, 18:47 |

Regras da busca: ver o topo de `filtros.py` (as mesmas de antes). Logs: `automacao/log_publicas.json`, `automacao/ultima_rodada.json`
e, no computador, `Documents\Automacao Vagas\logs\coleta_local.log`.

Rodar à mão: aba **Actions** → "Busca de vagas (plataformas abertas)" → **Run workflow** (opção "publicar = nao" para só testar).
Quando um site mudar o layout, o coletor dele falha sozinho (aparece no log) e os outros continuam; aí é só pedir ao Claude para ajustar o coletor.

## LinkedIn: como a varredura fica completa (desde 08/12/2026)
- **Cache** (`linkedin_estado.json`): vagas já avaliadas não são abertas de novo; só as novas gastam requisição.
- **Retomada**: cada busca (palavra-chave × região) guarda quando terminou. Se o LinkedIn bloquear (429), as que faltam vão na frente da fila na próxima execução, buscando desde a última vez que terminaram.
- **Ritmo**: pausas variáveis, no máximo 70 buscas e 60 páginas de vaga por execução; para sozinho quando o bloqueio é firme.
- **Dois lugares**: GitHub (4 em 4 h) e o computador do Alexsander (IP de casa); os dois compartilham o mesmo estado pelo repositório.
- **Alertas por e-mail**: o Apps Script lê os e-mails "Alertas de vaga do LinkedIn" e grava `busca_linkedin_email.json`; essas vagas entram no mesmo funil (a página pública só é aberta para confirmar remoto/híbrido). É o que cobre a vaga mesmo quando a busca é bloqueada.
- O log (`log_publicas.json`) mostra `completo`, `buscas_interrompidas`, `buscas_para_proxima` e `detalhes_para_proxima`.

## Filtro anti-repetida e anti-fora-do-perfil (desde 27/12/2026)
`rodar.py` barra a vaga **antes** de ela entrar no site (a lista do que foi barrado aparece na saída da rodada):
- **Repetida**: mesma empresa + cargo parecido (tokens do título, ignorando nível/remoto/“dados”) de qualquer candidatura em `dados/status.js` ou de `descartadas.json`. Pega repostagem por agregador/post com título diferente.
- **Sênior/especialista** no título ou, em post do feed, no texto do post quando ele não cita júnior/pleno.
- **Exige formação em Engenharia** (sem citar Computação/TI).
Descartar com `revisao.py descartar` continua valendo: a vaga também não volta.
