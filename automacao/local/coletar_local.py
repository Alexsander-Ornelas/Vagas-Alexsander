"""Coletor que roda no computador do Alexsander (sem o Claude): Catho, InfoJobs, Vagas.com.br, Indeed e o grupo de WhatsApp.

Usa o Google Chrome instalado, com um perfil só da automação (pasta perfil_automacao), então não mexe no Chrome do dia a dia.
Depois de coletar, atualiza o repositório (git pull), roda automacao/rodar.py e publica (git push).

Uso:
  python coletar_local.py                  -> rodada normal (o Agendador do Windows chama assim)
  python coletar_local.py --primeira-vez   -> abre o navegador da automação para você entrar no WhatsApp (QR code) e passar pela checagem do Indeed
  python coletar_local.py --so catho,infojobs --sem-publicar   -> teste
"""
import argparse, hashlib, json, os, re, subprocess, sys, time, traceback
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(AQUI))
sys.path.insert(0, os.path.dirname(AQUI))
from filtros import titulo_fora_de_bsb, cargo_ok, exige_outra_cidade, eh_pcd, tipo, BSB

PASTA = os.path.dirname(REPO)                       # ...\Documents\Automacao Vagas
PERFIL = os.path.join(PASTA, "perfil_automacao")
LOGF = os.path.join(PASTA, "logs", "coleta_local.log")
BRT = timezone(timedelta(hours=-3))
HOJE = datetime.now(BRT).date()
_ULT = os.path.join(PASTA, "logs", "ultima_coleta_local.json")


def _desde_padrao():
    """Ontem, ou o dia anterior à última coleta local completa se ela ficou para trás (máx. 14 dias)."""
    d = HOJE - timedelta(days=1)
    try:
        ult = json.load(open(_ULT, encoding="utf-8")).get("ultima_ok")
        if ult:
            d = min(d, datetime.fromisoformat(ult).date() - timedelta(days=1))
    except Exception:
        pass
    return max(d, HOJE - timedelta(days=14)).isoformat()


DESDE = os.environ.get("DESDE") or _desde_padrao()   # DESDE=AAAA-MM-DD para recuperar dias parados
MESES = {m: i for i, m in enumerate("jan fev mar abr mai jun jul ago set out nov dez".split(), 1)}
TERMOS = ["analista de dados", "engenheiro de dados", "analista de bi", "business intelligence", "data engineer", "power bi",
          # nomes parecidos (sem acento, porque entram na URL dos sites)
          "inteligencia de negocios", "analista de indicadores", "analista de informacoes gerenciais",
          "analista de insights", "analista de reporting", "especialista em dados", "dba", "administrador de banco de dados", "dba sql server", "dba pleno", "dba junior", "analista de banco de dados", "engenheiro de banco de dados", "especialista em banco de dados", "administrador de dados", "database administrator", "database engineer", "sql server", "desenvolvedor sql", "sql developer", "analista sql", "administrador de banco de dados sql server"]
RES = {}


def log(*a):
    os.makedirs(os.path.dirname(LOGF), exist_ok=True)
    linha = datetime.now(BRT).strftime("%d/%m %H:%M:%S ") + " ".join(str(x) for x in a)
    print(linha)
    open(LOGF, "a", encoding="utf-8").write(linha + "\n")


def dia_relativo(s):
    """'Hoje', 'Ontem', 'Há 2 dias', '3 dez', 'Publicada em 04/12' -> AAAA-MM-DD (ou '')."""
    s = (s or "").strip().lower()
    if "hoje" in s or re.search(r"\bh[áa] \d+ ?(h|hora|min)", s):
        return HOJE.isoformat()
    if "ontem" in s:
        return (HOJE - timedelta(days=1)).isoformat()
    m = re.search(r"h[áa] (\d+) dias?", s)
    if m:
        return (HOJE - timedelta(days=int(m.group(1)))).isoformat()
    m = re.search(r"(\d{1,2})/(\d{1,2})", s)
    if m:
        d, mm = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(r"(\d{1,2}) (jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)", s)
        if not m:
            return ""
        d, mm = int(m.group(1)), MESES[m.group(2)]
    ano = HOJE.year - (1 if mm > HOJE.month else 0)
    return "%04d-%02d-%02d" % (ano, mm, d)


def aceita(tit, desc, remoto, bsb):
    if eh_pcd(tit + " " + desc) or not cargo_ok(tit, desc) or not (remoto or bsb):
        return False
    if not bsb and titulo_fora_de_bsb(tit):
        return False
    return not (remoto and not bsb and exige_outra_cidade(desc))


def registro(id_, src, tit, emp, dia, remoto, bsb, link, desc, mod=None, sal=""):
    v = {"id": id_, "src": [src], "tit": re.sub(r"\s+", " ", tit).strip(), "emp": (emp or "").strip(), "dia": dia,
         "mod": mod or ("Remoto" if remoto and not bsb else "Não informado"), "loc": "Brasília, DF" if bsb else "Brasil",
         "ct": "CLT" if re.search(r"\bCLT\b|efetiv", desc) else "PJ" if re.search(r"\bPJ\b|pessoa jur", desc) else "Não informado",
         "tipo": tipo(tit), "link": link, "desc": desc[:2500]}
    if sal:
        v["sal"] = sal
    return v


def texto_da_pagina(page, url, seletores="main, article, body"):
    """Baixa a página da vaga no contexto do site (mesma sessão) e devolve o texto principal."""
    return page.evaluate("""async ([u, sel]) => { const h = await fetch(u).then(r => r.text());
        const d = new DOMParser().parseFromString(h, 'text/html'); d.querySelectorAll('script,style,nav,header,footer').forEach(e => e.remove());
        const el = d.querySelector(sel) || d.body; return (el.innerText || el.textContent || '').replace(/[ \\t]+/g,' ').replace(/\\n\\s*\\n+/g,'\\n').trim().slice(0, 6000); }""",
                         [url, seletores])


# ---------------------------------------------------------------- Catho
def catho(page, ja):
    out, vistos = [], set()
    for termo in TERMOS:
        slug = termo.replace(" ", "-")
        for url in ("https://www.catho.com.br/vagas/%s/?order=dataAtualizacao" % slug,
                    "https://www.catho.com.br/vagas/%s/brasilia-df/?order=dataAtualizacao" % slug):
            page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(2500)
            cards = page.evaluate("""() => [...document.querySelectorAll('article')].map(a => ({
                t: (a.querySelector('h2 a, h2, a') || {}).textContent || '', link: (a.querySelector('h2 a, a') || {}).href || '',
                emp: (a.querySelector('span.text-12') || {}).textContent || '', pub: (a.querySelector('span.tag, [class*=pub_]') || {}).textContent || '',
                txt: a.innerText }))""")
            for c in cards:
                dia = dia_relativo(c["pub"])
                if not dia or dia < DESDE or not c["link"] or c["link"] in vistos:
                    continue
                vistos.add(c["link"])
                bsb = bool(BSB.search(c["txt"])) or "brasilia-df" in url
                remoto = bool(re.search(r"home ?office|remot", c["txt"], re.I))
                if not cargo_ok(c["t"]) or not (remoto or bsb):
                    continue
                jid = "catho-" + (re.search(r"/(\d+)/?$", c["link"]) or [None, hashlib.md5(c["link"].encode()).hexdigest()[:10]])[1]
                if jid in ja:
                    continue
                desc = texto_da_pagina(page, c["link"])
                remoto = remoto or bool(re.search(r"home ?office|100% remot|trabalho remoto", desc, re.I))
                if aceita(c["t"], desc, remoto, bsb):
                    sal = (re.search(r"R\$ ?[\d.]+(?:,\d+)?(?: a R\$ ?[\d.]+(?:,\d+)?)?", c["txt"]) or [""])[0]
                    out.append(registro(jid, "Catho", c["t"], c["emp"], dia, remoto, bsb, c["link"], desc, sal=sal))
    return out


# ---------------------------------------------------------------- InfoJobs
def infojobs(page, ja):
    out, vistos = [], set()
    for termo in TERMOS:
        page.goto("https://www.infojobs.com.br/empregos.aspx?palabra=%s&antiguedad=%d" % (termo.replace(" ", "+"), 2 if (HOJE - datetime.fromisoformat(DESDE).date()).days <= 2 else 3), wait_until="domcontentloaded")
        page.wait_for_timeout(2500)
        cards = page.evaluate("""() => [...document.querySelectorAll('.js_vacancyLoad')].map(x => ({ id: x.dataset.id,
            link: location.origin + (x.dataset.href || ''), t: (x.querySelector('h2') || {}).textContent || '',
            linhas: x.innerText.split('\\n').map(s => s.trim()).filter(Boolean) }))""")
        for c in cards:
            if c["id"] in vistos:
                continue
            vistos.add(c["id"])
            L = c["linhas"]
            i = L.index(c["t"].strip()) if c["t"].strip() in L else 1
            dia = dia_relativo(L[i + 1] if i + 1 < len(L) else "")
            if not dia or dia < DESDE:
                continue
            resto = [x for x in L[i + 2:] if not re.fullmatch(r"[\d,]+", x)]
            emp = resto[0] if resto else ""
            loc = next((x for x in resto if re.search(r" - [A-Z]{2}$", x)), "")
            mod = next((x for x in resto if re.fullmatch(r"(Presencial|H[íi]brido|Home office|Remoto)", x, re.I)), "")
            bsb = bool(BSB.search(loc))
            remoto = bool(re.search(r"home office|remoto", mod, re.I))
            if not cargo_ok(c["t"]) or not (remoto or bsb):
                continue
            jid = "infojobs-" + c["id"]
            if jid in ja:
                continue
            desc = texto_da_pagina(page, c["link"])
            if aceita(c["t"], desc, remoto, bsb):
                out.append(registro(jid, "InfoJobs", c["t"].title() if c["t"].isupper() else c["t"], emp, dia, remoto, bsb, c["link"], desc,
                                    mod={"home office": "Remoto"}.get(mod.lower(), mod or None)))
    return out


# ---------------------------------------------------------------- Vagas.com.br
def vagascom(page, ja):
    out, vistos = [], set()
    for termo in TERMOS:
        page.goto("https://www.vagas.com.br/vagas-de-%s?ordenar_por=mais_recentes" % termo.replace(" ", "-"), wait_until="domcontentloaded")
        page.wait_for_timeout(2000)
        cards = page.evaluate("""() => [...document.querySelectorAll('li.vaga')].map(x => ({
            t: (x.querySelector('h2') || {}).innerText || '', emp: (x.querySelector('.emprVaga') || {}).innerText || '',
            loc: (x.querySelector('.vaga-local') || {}).innerText || '', dt: (x.querySelector('.data-publicacao') || {}).innerText || '',
            link: (x.querySelector('h2 a') || {}).href || '' }))""")
        for c in cards:
            dia = dia_relativo(c["dt"])
            if not dia or dia < DESDE or c["link"] in vistos:
                continue
            vistos.add(c["link"])
            bsb = bool(BSB.search(c["loc"]))
            remoto = bool(re.search(r"home ?office|remot", c["loc"], re.I))
            if not cargo_ok(c["t"]) or not (remoto or bsb):
                continue
            jid = "vagascom-" + (re.search(r"/v(\d+)/", c["link"]) or [None, hashlib.md5(c["link"].encode()).hexdigest()[:10]])[1]
            if jid in ja:
                continue
            desc = texto_da_pagina(page, c["link"], ".job-description, .texto, main, body")
            if aceita(c["t"], desc, remoto, bsb):
                out.append(registro(jid, "Vagas.com.br", c["t"], c["emp"], dia, remoto, bsb, c["link"], desc))
    return out


# ---------------------------------------------------------------- Indeed
def indeed(page, ja):
    urls = [("https://br.indeed.com/jobs?q=%s&l=Brasil&fromage=2&sc=0kf%%3Aattr%%28DSQF7%%29%%3B" % t.replace(" ", "+"), False)
            for t in ["analista de dados", "engenheiro de dados", "data engineer", "analista de bi", "power bi", "data analyst", "dba", "administrador de banco de dados", "analista de banco de dados", "sql server", "database administrator"]]
    urls += [("https://br.indeed.com/jobs?q=%s&l=Bras%%C3%%ADlia%%2C+DF&fromage=2" % t.replace(" ", "+"), True)
             for t in ["analista de dados", "engenheiro de dados", "business intelligence", "dba"]]
    mapa = {}
    for url, bsb in urls:
        page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(3000)
        if "Security Check" in page.title() or "Verifica" in page.title():
            raise RuntimeError("Indeed pediu verificação de segurança (rode --primeira-vez e resolva a checagem uma vez)")
        r = page.evaluate("""() => (window.mosaic?.providerData?.['mosaic-provider-jobcards']?.metaData?.mosaicProviderJobCardsModel?.results || [])
            .map(j => ({ jk: j.jobkey, t: j.title, c: j.company, l: j.formattedLocation, pub: j.pubDate, sal: j.salarySnippet?.text || '' }))""")
        for j in r:
            j["bsb"] = mapa.get(j["jk"], {}).get("bsb") or bsb
            mapa[j["jk"]] = j
        page.wait_for_timeout(1500)
    out = []
    for j in mapa.values():
        dia = datetime.fromtimestamp(j["pub"] / 1000, BRT).date().isoformat() if j.get("pub") else ""
        if not dia or dia < DESDE or "indeed-" + j["jk"] in ja or not cargo_ok(j["t"]):
            continue
        bsb = j["bsb"] or bool(BSB.search(j["l"] or ""))
        remoto = not j["bsb"] or bool(re.search(r"remot", j["l"] or "", re.I))
        html = page.evaluate("async u => await fetch(u).then(r => r.text())", "https://br.indeed.com/viewjob?jk=" + j["jk"])
        m = re.search(r'"sanitizedJobDescription"\s*:\s*"((?:[^"\\]|\\.)*)"', html)
        desc = ""
        if m:
            desc = json.loads('"' + m.group(1) + '"')
            desc = re.sub(r"<[^>]+>", " ", desc); desc = re.sub(r"\s+", " ", desc).strip()
        if aceita(j["t"], desc, remoto, bsb):
            out.append(registro("indeed-" + j["jk"], "Indeed", j["t"], j["c"], dia, remoto, bsb,
                                "https://br.indeed.com/viewjob?jk=" + j["jk"], desc, sal=j.get("sal", "")))
        page.wait_for_timeout(1200)
    return out


# ---------------------------------------------------------------- WhatsApp (grupo Dados BSB) — só leitura
SCAN_JS = open(os.path.join(AQUI, "whatsapp_scan.js"), encoding="utf-8").read()


def whatsapp(page, ja):
    page.goto("https://web.whatsapp.com/", wait_until="domcontentloaded")
    try:
        page.wait_for_selector("#pane-side, canvas[aria-label]", timeout=60000)
    except Exception:
        raise RuntimeError("WhatsApp Web não carregou")
    if page.query_selector("canvas[aria-label]") and not page.query_selector("#pane-side"):
        raise RuntimeError("WhatsApp pediu QR code (rode --primeira-vez)")
    page.wait_for_timeout(3000)
    grupo = page.locator("#pane-side span[title*='Dados BSB']").first
    if not grupo.count():
        # campo de pesquisa das conversas (o WhatsApp muda o layout de vez em quando: tenta vários jeitos)
        caixa = page.locator("#side div[contenteditable='true'], #side input[type='text'], input[aria-label*='esquis'], "
                             "div[contenteditable='true'][aria-label*='esquis'], div[contenteditable='true'][data-tab='3']").first
        try:
            caixa.click(timeout=8000)
        except Exception:
            page.keyboard.press("Control+Alt+/")
        page.wait_for_timeout(500); page.keyboard.type("Dados BSB", delay=60); page.wait_for_timeout(2500)
        grupo = page.locator("span[title*='Dados BSB']").first
    grupo.click(timeout=15000); page.wait_for_timeout(4000)
    msgs = page.evaluate(SCAN_JS, DESDE)
    # sai da conversa sem digitar nada
    page.keyboard.press("Escape")
    out = []
    for m in msgs:
        tx = m["tx"]
        linhas = [re.sub(r"[*_~]|[^\w\s/&()|+.,:-]", "", l).strip() for l in tx.split("\n")]
        tit = next((l for l in linhas if cargo_ok(l)), "")
        if not tit:
            continue
        emp = next((re.sub(r"(?i)^.*?empresa\s*[:\-]\s*", "", l) for l in linhas if re.search(r"(?i)empresa\s*[:\-]", l)), "") or "Grupo Dados BSB"
        url = (re.search(r"https?://\S+", tx) or [""])[0]
        remoto = bool(re.search(r"remot|home ?office|100% online", tx, re.I))
        bsb = bool(BSB.search(tx)) or not remoto
        desc = re.sub(r"\+?\d[\d ()-]{8,}\d", "(contato no post do grupo)", tx)           # sem telefones no site
        desc = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "(contato no post do grupo)", desc)      # sem e-mails no site
        jid = "whatsapp-dadosbsb-%s-%s" % (m["d"].replace("-", ""), hashlib.md5(tx[:300].encode()).hexdigest()[:8])
        if jid in ja or not aceita(tit, desc, remoto, bsb):
            continue
        out.append(registro(jid, "WhatsApp", tit, emp, m["d"], remoto, bsb, url or "https://web.whatsapp.com/", desc))
    return out


def linkedin_local(page, ja):
    """LinkedIn (busca pública) pelo IP de casa: o GitHub leva 429 do LinkedIn, aqui costuma passar."""
    os.environ["LI_ESTADO_DIR"] = os.path.join(PASTA, "logs", "estado")   # o publicar() copia o estado de volta para o repositório
    import coletar_publicas as cp   # precisa do pacote requests (pip install requests)
    return cp.linkedin(ja)


FEED_JS = """() => [...document.querySelectorAll('[role="listitem"]')].filter(e => /^\\s*Publica..o no feed/i.test(e.innerText || '')).map(e => {
  const tx = (e.innerText || '').replace(/^\\s*Publica..o no feed\\s*/i, '').replace(/[ \\t]+/g, ' ').replace(/\\n\\s*\\n+/g, '\\n').trim();
  const a = [...e.querySelectorAll('a[href]')].map(x => x.href);
  const html = e.outerHTML.match(/urn:li:(?:activity|ugcPost|share):\\d+/);
  const link = a.find(h => /\\/feed\\/update\\/|\\/posts\\//.test(h)) || (html ? 'https://www.linkedin.com/feed/update/' + html[0] + '/' : '');
  const ext = a.filter(h => !/linkedin\\.com/.test(h));
  return {tx: tx.slice(0, 3000), urn: html ? html[0] : '', link: link.split('?')[0], ext: ext.slice(0, 3)};
}).filter(x => x.tx.length > 80)"""
BUSCAS_FEED = ["contratando analista de dados", "vaga engenheiro de dados", "vaga analista de BI", "estamos contratando power bi",
               "vaga analista de dados remoto", "hiring data engineer brasil", "vaga dados Brasília", "vaga DBA", "vaga administrador de banco de dados", "vaga analista de banco de dados", "vaga SQL Server", "hiring database administrator brasil"]


def linkedin_feed(page, ja):
    """Posts de vaga no feed do LinkedIn (recrutadores que postam a vaga sem anunciar na aba Vagas).
    Usa a sessão logada do perfil da automação; poucas buscas, devagar, só leitura (não curte, não comenta, não manda mensagem)."""
    out, vistos = [], set()
    for q in BUSCAS_FEED:
        url = "https://www.linkedin.com/search/results/content/?keywords=%s&datePosted=%%22past-24h%%22&sortBy=%%22date_posted%%22" % q.replace(" ", "%20")
        page.goto(url, wait_until="domcontentloaded")
        if "/login" in page.url or "authwall" in page.url or "checkpoint" in page.url:
            raise RuntimeError("LinkedIn pediu login (rode --primeira-vez e entre no LinkedIn)")
        page.wait_for_timeout(4000)
        for _ in range(4):
            page.mouse.wheel(0, 2500); page.wait_for_timeout(1500)
        posts = page.evaluate(FEED_JS)
        log("feed:", q, "| url:", page.url[:60], "| posts lidos:", len(posts), "| com 'vaga':", sum(1 for m in posts if re.search(r'(?i)vaga|contrat|hiring', m['tx'])), "| com cargo:", sum(1 for m in posts if any(cargo_ok(l.strip()) for l in m['tx'].split('\\n'))))
        for m in posts:
            tx = m["tx"]
            if not re.search(r"(?i)vaga|contrat|hiring|oportunidade|estamos buscando|candidat", tx):
                continue
            linhas = [l.strip() for l in tx.split("\n") if l.strip()]
            tit = next((re.sub(r"^[^\w]+|^\d+[.)]\s*[^\w]*", "", l).strip() for l in linhas
                        if 8 < len(l) < 95 and not l.startswith(("#", "•")) and not re.search(r"(?i)certified|certifica|curso|webinar|aula|dica", l)
                        and re.search(r"(?i)\b(dados|data|bi|business intelligence|power ?bi|analytics)\b", l) and cargo_ok(l)), "")
            if not tit:
                continue
            chave = re.sub(r"\W+", "", tx[:140].lower())
            if chave in vistos:
                continue
            vistos.add(chave)
            remoto = bool(re.search(r"(?i)remot|home ?office|100% online", tx))
            bsb = bool(BSB.search(tx))
            desc = re.sub(r"\+?\d[\d ()-]{8,}\d", "(contato no post)", tx)
            desc = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "(contato no post)", desc)
            ref = m["urn"] or m["link"] or hashlib.md5(tx[:300].encode()).hexdigest()
            jid = "linkedin-post-" + hashlib.md5(ref.encode()).hexdigest()[:12]
            if jid in ja or jid in vistos or not aceita(tit, desc, remoto, bsb):
                continue
            vistos.add(jid)
            emp = linhas[0][:60] if linhas else "Post no LinkedIn"
            link = m["link"] or (m["ext"][0] if m["ext"] else "https://www.linkedin.com/feed/")
            out.append(registro(jid, "LinkedIn (post)", tit[:120], emp, HOJE.isoformat(), remoto, bsb, link, desc))
        page.wait_for_timeout(3000 + 1000 * len(vistos) % 3000)
    return out


COLETORES = [("catho", catho, "Catho"), ("infojobs", infojobs, "InfoJobs"), ("vagascom", vagascom, "Vagas.com.br"),
             ("linkedin", linkedin_local, "LinkedIn"), ("feed", linkedin_feed, "LinkedIn (posts)"), ("whatsapp", whatsapp, "WhatsApp")]
# O Indeed bloqueia navegador automatizado; as vagas dele chegam pelos alertas de e-mail (Apps Script -> busca_email.json).


def git(*a, ok=False):
    r = subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True)
    if r.returncode and not ok:
        raise RuntimeError("git %s: %s" % (" ".join(a), (r.stderr or r.stdout)[-400:]))
    return r


def publicar(busca):
    for tentativa in range(3):
        git("fetch", "-q", "origin"); git("reset", "-q", "--hard", "origin/main")
        r = subprocess.run([sys.executable, os.path.join(REPO, "automacao", "rodar.py"), busca], capture_output=True, text=True, cwd=REPO)
        log(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "", r.stderr[-300:] if r.returncode else "")
        if r.returncode:
            raise RuntimeError("rodar.py falhou")
        est = os.path.join(PASTA, "logs", "estado", "linkedin_estado.json")
        if os.path.exists(est):   # vagas do LinkedIn já avaliadas + quando cada busca terminou (usado também pelo GitHub)
            import shutil; shutil.copy(est, os.path.join(REPO, "automacao", "linkedin_estado.json"))
        git("add", "-A", "dados", "curriculos", "automacao/ultima_rodada.json")
        git("add", "automacao/linkedin_estado.json", ok=True)
        if not git("diff", "--cached", "--quiet", ok=True).returncode:
            log("nada novo para publicar"); return
        n = len(json.load(open(os.path.join(REPO, "automacao", "ultima_rodada.json"), encoding="utf-8"))["novas"])
        git("commit", "-q", "-m", "Busca automática (computador: Catho, InfoJobs, Vagas.com, Indeed, WhatsApp): %d vaga(s) nova(s)" % n)
        if not git("push", "-q", "origin", "HEAD:main", ok=True).returncode:
            log("publicado:", n, "vaga(s) nova(s)"); return
        time.sleep(20)
    raise RuntimeError("não consegui publicar depois de 3 tentativas")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--primeira-vez", action="store_true"); ap.add_argument("--so", default=""); ap.add_argument("--sem-publicar", action="store_true")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(PERFIL, channel="chrome", headless=False, locale="pt-BR",
                                                   args=["--window-position=-2400,0", "--disable-blink-features=AutomationControlled"] if not a.primeira_vez else [],
                                                   viewport={"width": 1280, "height": 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if a.primeira_vez:
            page.goto("https://web.whatsapp.com/")
            p3 = ctx.new_page(); p3.goto("https://www.linkedin.com/login")
            p2 = ctx.new_page(); p2.goto("https://br.indeed.com/jobs?q=analista+de+dados&l=Brasil")
            input("Entre no WhatsApp (QR code), entre no LinkedIn (aba nova) e resolva a checagem do Indeed, se aparecer. Depois aperte Enter aqui...")
            ctx.close(); return
        # a pasta do repositório é só da automação: começa sempre igual ao GitHub (desfaz rebase/merge pela metade)
        git("rebase", "--abort", ok=True); git("merge", "--abort", ok=True)
        git("fetch", "-q", "origin"); git("reset", "-q", "--hard", "origin/main")
        t = open(os.path.join(REPO, "dados", "vagas.js"), encoding="utf-8").read()
        ja = {v["id"] for v in json.loads(t[t.index("{"):t.rindex("}") + 1])["vagas"]}
        todas = []
        for chave, f, nome in COLETORES:
            if a.so and chave not in a.so.split(","):
                continue
            try:
                r = f(page, ja); todas += r; RES[nome] = "ok (%d)" % len(r)
            except Exception as e:
                RES[nome] = "falhou: " + str(e)[:150]; log(nome, "FALHOU", traceback.format_exc()[-600:])
        ctx.close()
    busca = os.path.join(PASTA, "logs", "busca_local.json")
    json.dump(todas, open(busca, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("coleta:", json.dumps(RES, ensure_ascii=False), "| aprovadas:", len(todas))
    for v in todas:
        log("  -", v["src"][0], "|", v["tit"], "|", v["emp"], "|", v["loc"], v["mod"])
    completa = bool(RES) and all(str(x).startswith("ok") for x in RES.values()) and not a.so
    try:
        antes = json.load(open(_ULT, encoding="utf-8")).get("ultima_ok", "")
    except Exception:
        antes = ""
    json.dump({"quando": datetime.now(BRT).isoformat(timespec="seconds"), "plataformas": RES, "aprovadas": len(todas),
               "ultima_ok": HOJE.isoformat() if completa else antes},
              open(_ULT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not a.sem_publicar:
        publicar(busca)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("ERRO", traceback.format_exc()[-1500:]); sys.exit(1)
