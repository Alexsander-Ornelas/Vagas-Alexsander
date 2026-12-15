"""Coleta das plataformas que não precisam de login (roda no GitHub Actions, sem o Claude).

Gupy, Sólides, Trampos e a busca pública do LinkedIn (jobs-guest). Janela: ontem + hoje (Brasília).
Saída: busca.json no formato que o rodada.py espera, mais um log curto em saida/log_publicas.json.
Uso: python automacao/coletar_publicas.py --vagas dados/vagas.js --saida busca.json
"""
import argparse, json, os, random, re, sys, time
from datetime import datetime, timedelta, timezone
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from filtros import titulo_fora_de_bsb, cargo_ok, exige_outra_cidade, eh_pcd, tipo, limpa_html, BSB

BRT = timezone(timedelta(hours=-3))
HOJE = datetime.now(BRT).date()
def _desde_padrao():
    """Ontem, ou o dia anterior à última coleta bem-sucedida se ela ficou para trás (máx. 14 dias)."""
    d = HOJE - timedelta(days=1)
    try:
        ult = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "log_publicas.json"), encoding="utf-8")).get("ultima_ok")
        if ult:
            d = min(d, datetime.fromisoformat(ult).date() - timedelta(days=1))
    except Exception:
        pass
    return max(d, HOJE - timedelta(days=14)).isoformat()


APENAS_DBA = os.environ.get("APENAS_DBA") == "1"   # busca só vagas de DBA / administrador de banco de dados
def T(lista):
    return [t for t in lista if re.search(r"dba|administrador|banco de dados|database|sql", t)] if APENAS_DBA else lista


DESDE = os.environ.get("DESDE") or _desde_padrao()   # DESDE=AAAA-MM-DD para recuperar dias parados
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}
S = requests.Session(); S.headers.update(UA)
LOG = {"desde": DESDE, "plataformas": {}}
MOTIVOS = {}


def dia_brt(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(BRT).date().isoformat()
    except Exception:
        return (iso or "")[:10]


def registra(nome, **k):
    LOG["plataformas"].setdefault(nome, {}).update(k)


def aceita(titulo, desc, remoto, bsb):
    """Aplica as regras; devolve (ok, motivo)."""
    ok, mot = _aceita(titulo, desc, remoto, bsb)
    if not ok:
        MOTIVOS.setdefault(mot.split(" em ")[0], []).append(titulo[:60])
    return ok, mot


def _aceita(titulo, desc, remoto, bsb):
    if eh_pcd(titulo + " " + desc):
        return False, "pcd"
    if not cargo_ok(titulo, desc):
        return False, "cargo/nível"
    if not (remoto or bsb):
        return False, "local"
    if not bsb and titulo_fora_de_bsb(titulo):
        return False, "local no título"
    if remoto and not bsb:
        lugar = exige_outra_cidade(desc)
        if lugar:
            return False, "exige morar em " + lugar
    return True, ""


from linkedin_simplificada import classificar_html, PLAT as PLAT_SIMPL


def vaga(id_, src, tit, emp, dia, mod, loc, ct, link, desc, sal=""):
    v = {"id": id_, "src": [src], "tit": tit.strip(), "emp": (emp or "").strip(), "dia": dia, "mod": mod, "loc": loc,
         "ct": ct or "Não informado", "tipo": tipo(tit), "link": link, "desc": desc[:2500]}
    if sal:
        v["sal"] = sal
    return v


# ---------------- Gupy ----------------
def gupy():
    termos = T(["analista de dados", "engenheiro de dados", "business intelligence", "analista de bi", "data engineer",
              "data analyst", "analytics engineer", "power bi", "engenharia de dados", "inteligência de negócios", "analista de informações gerenciais", "analista de indicadores", "especialista em dados", "especialista em bi", "analista de insights", "analista de reporting", "dba", "administrador de banco de dados", "dba sql server", "dba pleno", "dba junior", "analista de banco de dados", "engenheiro de banco de dados", "especialista em banco de dados", "administrador de dados", "database administrator", "database engineer", "sql server", "desenvolvedor sql", "sql developer", "analista sql", "administrador de banco de dados sql server"])
    out, vistos, req = [], set(), 0
    for termo in termos:
        for off in range(0, 1000, 100):
            r = S.get("https://portal.api.gupy.io/api/v1/jobs", params={"jobName": termo, "limit": 100, "offset": off}, timeout=30); req += 1
            if r.status_code != 200:
                r = S.get("https://portal.gupy.io/api/job-search/jobs", params={"jobName": termo, "limit": 100, "offset": off}, timeout=30); req += 1
            r.raise_for_status(); d = r.json()
            for j in d.get("data", []):
                if j["id"] in vistos:
                    continue
                vistos.add(j["id"])
                dia = dia_brt(j.get("publishedDate", ""))
                LOG.setdefault("brutas", {}).setdefault("Gupy", []).append(dia)
                if dia < DESDE:
                    continue
                bsb = bool(re.search(r"distrito federal", j.get("state") or "", re.I) or re.search(r"bras[ií]lia", j.get("city") or "", re.I))
                remoto = j.get("workplaceType") == "remote"
                desc = limpa_html(j.get("description", ""))
                ok, _ = aceita(j["name"], desc, remoto, bsb)
                if not ok:
                    continue
                tp = j.get("type") or ""
                out.append(vaga("gupy-%s" % j["id"], "Gupy", j["name"], j.get("careerPageName"), dia,
                                "Remoto" if remoto else "Híbrido" if j.get("workplaceType") == "hybrid" else "Presencial",
                                "Brasília, DF" if bsb else "Brasil",
                                "CLT" if "effective" in tp else "PJ" if re.search(r"legal_entity|pj", tp, re.I) else "",
                                j["jobUrl"].split("?")[0], desc))
            if off + 100 >= d.get("pagination", {}).get("total", 0):
                break
    registra("Gupy", ok=True, requisicoes=req, aprovadas=len(out))
    return out


# ---------------- Sólides ----------------
def solides():
    termos = T(["analista de dados", "engenheiro de dados", "analista de bi", "business intelligence", "data engineer", "power bi", "inteligência de negócios", "analista de informações gerenciais", "analista de indicadores", "especialista em dados", "especialista em bi", "analista de insights", "analista de reporting", "dba", "administrador de banco de dados", "dba sql server", "dba pleno", "dba junior", "analista de banco de dados", "engenheiro de banco de dados", "especialista em banco de dados", "administrador de dados", "database administrator", "database engineer", "sql server", "desenvolvedor sql", "sql developer", "analista sql", "administrador de banco de dados sql server"])
    out, vistos, req = [], set(), 0
    for termo in termos:
        for page in range(1, 8):
            r = S.get("https://vagas.solides.com.br/api/vacancies", params={"page": page, "take": 14, "title": termo, "locations": ""}, timeout=30); req += 1
            r.raise_for_status(); d = r.json()
            itens = d.get("data", d) if isinstance(d, dict) else d
            if isinstance(itens, dict):
                itens = itens.get("data") or itens.get("items") or []
            if not itens:
                break
            antigas = 0
            for j in itens:
                dia = dia_brt(j.get("createdAt", ""))
                if dia < DESDE:
                    antigas += 1; continue
                if j.get("id") in vistos:
                    continue
                vistos.add(j.get("id"))
                jt = (j.get("jobType") or "").lower()
                remoto = bool(j.get("homeOffice")) or "remot" in jt or "home" in jt
                cidade = " ".join(str((j.get(k) or {}).get("name", j.get(k)) if isinstance(j.get(k), dict) else j.get(k) or "") for k in ("city", "state"))
                bsb = bool(BSB.search(cidade))
                desc = limpa_html(j.get("description", ""))
                ok, _ = aceita(j.get("title", ""), desc, remoto, bsb)
                if not ok:
                    continue
                sal = j.get("salary") or ""
                if isinstance(sal, dict):
                    sal = " – ".join(str(sal[k]) for k in ("initialRange", "finalRange") if sal.get(k)) if any(sal.values()) else ""
                ct = j.get("recruitmentContractType") or ""
                ct = ", ".join(x.get("name", "") for x in ct) if isinstance(ct, list) else str(ct)
                link = j.get("redirectLink") or ""
                if not re.match(r"https?://[a-z0-9-]+(\.[a-z0-9-]+)+/", link, re.I):
                    if j.get("slug") and j.get("referenceId"):
                        link = "https://%s.vagas.solides.com.br/vaga/%s" % (j["slug"], j["referenceId"])
                    else:
                        continue   # link de candidatura quebrado na Sólides: sem como se candidatar
                out.append(vaga("solides-%s" % j["id"], "Sólides", j.get("title", ""), j.get("companyName"), dia,
                                "Remoto" if remoto else "Híbrido" if "h" in jt[:2] else "Presencial",
                                "Brasília, DF" if bsb else "Brasil",
                                "CLT" if "clt" in ct.lower() else "PJ" if "pj" in ct.lower() else "",
                                link, desc,
                                ("R$ " + str(sal)) if sal and str(sal)[:1].isdigit() else ""))
            if antigas == len(itens):
                break
    registra("Sólides", ok=True, requisicoes=req, aprovadas=len(out))
    return out


# ---------------- Trampos ----------------
def trampos():
    termos = T(["analista de dados", "engenheiro de dados", "analista de bi", "business intelligence", "data engineer", "power bi", "inteligência de negócios", "analista de informações gerenciais", "analista de indicadores", "especialista em dados", "especialista em bi", "analista de insights", "analista de reporting", "dba", "administrador de banco de dados", "dba sql server", "dba pleno", "dba junior", "analista de banco de dados", "engenheiro de banco de dados", "especialista em banco de dados", "administrador de dados", "database administrator", "database engineer", "sql server", "desenvolvedor sql", "sql developer", "analista sql", "administrador de banco de dados sql server"])
    out, vistos, req = [], set(), 0
    for termo in termos:
        r = S.get("https://trampos.co/api/v2/opportunities", params={"tr": termo}, timeout=30); req += 1
        r.raise_for_status()
        for j in r.json().get("opportunities", []):
            if j.get("id") in vistos:
                continue
            vistos.add(j.get("id"))
            dia = dia_brt(j.get("published_at", ""))
            if dia < DESDE:
                continue
            remoto = bool(j.get("home_office"))
            cidade = str(j.get("city") or "") + " " + str(j.get("state") or "")
            bsb = bool(BSB.search(cidade))
            desc = limpa_html(j.get("description", "") or "")
            ok, _ = aceita(j.get("name", ""), desc, remoto, bsb)
            if not ok:
                continue
            out.append(vaga("trampos-%s" % j["id"], "Trampos", j.get("name", ""), (j.get("company") or {}).get("name", ""), dia,
                            "Remoto" if remoto else "Presencial", "Brasília, DF" if bsb else "Brasil", "",
                            "https://trampos.co/oportunidades/%s" % j["id"], desc))
    registra("Trampos", ok=True, requisicoes=req, aprovadas=len(out))
    return out


# ---------------- LinkedIn (busca pública) ----------------
def txt(s):
    return re.sub(r"\s+", " ", limpa_html(s or "")).strip()


REGRAS_VERSAO = 3          # sobe quando os filtros mudam: vagas recusadas antes são reavaliadas
ORCAMENTO_BUSCAS = int(os.environ.get("LI_ORCAMENTO", "70"))   # máx. de requisições de busca por execução
MAX_DETALHES = int(os.environ.get("LI_DETALHES", "60"))        # máx. de páginas de vaga abertas por execução
AUTO_DIR = os.path.dirname(os.path.abspath(__file__))
ESTADO_DIR = os.environ.get("LI_ESTADO_DIR") or AUTO_DIR
ESTADO_NOME = "linkedin_estado.json"


def pausa(a, b):
    time.sleep(random.uniform(a, b))


def carregar_estado():
    """Vagas do LinkedIn já avaliadas (não abrir de novo) e quando cada busca foi concluída pela última vez."""
    est = {"vistos": {}, "pares": {}}
    for d in {AUTO_DIR, ESTADO_DIR}:
        try:
            e = json.load(open(os.path.join(d, ESTADO_NOME), encoding="utf-8"))
        except Exception:
            continue
        for i, x in e.get("vistos", {}).items():
            if i not in est["vistos"] or x.get("d", "") >= est["vistos"][i].get("d", ""):
                est["vistos"][i] = x
        for k, dd in e.get("pares", {}).items():
            est["pares"][k] = max(est["pares"].get(k, ""), dd)
    return est


def salvar_estado(est):
    limite = (HOJE - timedelta(days=30)).isoformat()
    est["vistos"] = {i: x for i, x in est["vistos"].items() if x.get("d", "") >= limite}
    os.makedirs(ESTADO_DIR, exist_ok=True)
    json.dump(est, open(os.path.join(ESTADO_DIR, ESTADO_NOME), "w", encoding="utf-8"), ensure_ascii=False, indent=0)


def get_li(url, params=None, tentativas=3):
    """GET no LinkedIn; no 429 espera (60s, 120s, 180s) e tenta de novo antes de desistir."""
    r = None
    for i in range(tentativas):
        try:
            r = S.get(url, params=params, timeout=30)
        except Exception:
            r = None
        if r is not None and r.status_code == 200:
            return r
        if r is not None and r.status_code not in (429, 500, 502, 503, 999):
            return r
        time.sleep(60 * (i + 1) + random.uniform(0, 20))
    return r


def alertas_email():
    """Vagas dos alertas do LinkedIn que chegaram no e-mail (Apps Script grava automacao/busca_linkedin_email.json)."""
    try:
        return json.load(open(os.path.join(AUTO_DIR, "busca_linkedin_email.json"), encoding="utf-8"))
    except Exception:
        return []


def linkedin(ja_no_site):
    kws = T(["analista de dados", "engenheiro de dados", "analista de bi", "business intelligence", "data engineer",
           "data analyst", "analytics engineer", "power bi", "engenharia de dados", "inteligência de negócios",
           "especialista em dados", "analista de indicadores", "dba", "administrador de banco de dados", "dba sql server", "dba pleno", "dba junior", "analista de banco de dados", "engenheiro de banco de dados", "especialista em banco de dados", "administrador de dados", "database administrator", "database engineer", "sql server", "desenvolvedor sql", "sql developer", "analista sql", "administrador de banco de dados sql server"])
    # geoId fixa o país/cidade (o texto de "location" é ignorado quando a busca vem de servidor fora do Brasil)
    locs = [("Brasil", {"f_WT": "2", "geoId": "106057199"}, False), ("Brasília, Distrito Federal, Brasil", {"geoId": "104413988"}, True)]
    est = carregar_estado()
    hoje_d = HOJE
    desde_d = datetime.fromisoformat(DESDE).date()
    mapa, req, erros, interrompidas, nao_feitas, n_busca = {}, 0, [], [], [], 0
    pares = [(k, loc, extra, bsb) for k in kws for loc, extra, bsb in locs]
    pares.sort(key=lambda x: est["pares"].get(x[0] + "|" + x[1], ""))   # as que nunca terminaram (ou as mais antigas) primeiro
    desde_efetivo = desde_d
    for k, loc, extra, bsb in pares:
        chave = k + "|" + loc
        if len(interrompidas) >= 4 or n_busca >= ORCAMENTO_BUSCAS:   # bloqueou de vez ou acabou o orçamento: o resto fica para a próxima
            nao_feitas.append(chave); continue
        ult = est["pares"].get(chave)
        d_par = desde_d
        if ult:
            d_par = min(desde_d, datetime.fromisoformat(ult).date() - timedelta(days=1))
        d_par = max(d_par, hoje_d - timedelta(days=14))
        desde_efetivo = min(desde_efetivo, d_par)
        completa = True
        for start in range(0, 120, 10):
            p = {"keywords": k, "location": loc, "f_TPR": "r%d" % (max(2, (hoje_d - d_par).days + 1) * 86400), "start": start, **extra}
            r = get_li("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search", p); req += 1; n_busca += 1
            if r is None or r.status_code != 200:
                erros.append(r.status_code if r is not None else "falha"); interrompidas.append((k, loc, start)); completa = False; break
            partes = r.text.split("<li>")[1:]
            n = 0
            for pt in partes:
                m = re.search(r"jobPosting:(\d+)", pt)
                if not m:
                    continue
                n += 1
                jid = m.group(1)
                if jid in mapa:
                    mapa[jid]["bsb"] = mapa[jid]["bsb"] or bsb
                    continue
                g = lambda rx: (re.search(rx, pt, re.S) or [None, ""])[1]
                mapa[jid] = {"id": jid, "t": txt(g(r"base-search-card__title[^>]*>(.*?)</h3>")),
                             "c": txt(g(r"base-search-card__subtitle[^>]*>(.*?)</h4>")),
                             "l": txt(g(r"job-search-card__location[^>]*>(.*?)</span>")),
                             "dt": g(r'datetime="([^"]+)"'), "bsb": bsb}
            pausa(2.5, 6.0)
            if n < 10 or n_busca >= ORCAMENTO_BUSCAS:
                if n >= 10:
                    completa = False
                break
        if completa:
            est["pares"][chave] = hoje_d.isoformat()
    # vagas dos alertas do LinkedIn no e-mail entram no mesmo funil
    n_email = 0
    for e in alertas_email():
        jid = str(e.get("id", ""))
        # e-mails de "alerta criado"/resumo têm outro formato: o título vem errado, então não servem
        if re.match(r"\s*(Seu alerta|Olá|\d+ vagas? nova|Novas? vagas?)", e.get("t", ""), re.I):
            continue
        if jid and jid not in mapa:
            mapa[jid] = {"id": jid, "t": e.get("t", ""), "c": e.get("c", ""), "l": e.get("l", ""), "dt": e.get("dia", ""),
                         "bsb": bool(BSB.search(e.get("l", "")))}
            n_email += 1
    # só vagas cuja localização é no Brasil (proteção extra contra resultados de outros países)
    no_br = lambda l: bool(re.search(r"Brasil|Brazil|\bDF\b|Distrito Federal|Bras[ií]lia|\b(SP|RJ|MG|PR|SC|RS|BA|PE|CE|GO|ES|PA|AM)\b", l or ""))
    ja_visto = lambda i: est["vistos"].get(i, {}).get("v") == REGRAS_VERSAO
    cand = [j for j in mapa.values() if (j["dt"] or "") >= desde_efetivo.isoformat() and "linkedin-" + j["id"] not in ja_no_site
            and not ja_visto(j["id"]) and cargo_ok(j["t"]) and no_br(j["l"])]
    pendentes = max(0, len(cand) - MAX_DETALHES)
    out, falhas_seguidas, falhas_det = [], 0, 0
    for j in cand[:MAX_DETALHES]:
        if falhas_seguidas >= 3:     # LinkedIn bloqueando: o resto fica para a próxima execução (sem marcar como visto)
            pendentes += 1; continue
        r = get_li("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/" + j["id"], tentativas=2); req += 1
        if r is None or r.status_code != 200:
            erros.append("det"); falhas_seguidas += 1; falhas_det += 1; pendentes += 1; continue
        falhas_seguidas = 0
        h = r.text
        pausa(1.5, 3.5)
        est["vistos"][j["id"]] = {"d": hoje_d.isoformat(), "v": REGRAS_VERSAO}
        desc = limpa_html((re.search(r"show-more-less-html__markup[^>]*>(.*?)</div>", h, re.S) or [None, ""])[1])
        bloco = re.sub(r"<[^>]+>", " ", h)
        wp = (re.search(r"\b(Remoto|Híbrido|Presencial|Remote|Hybrid|On-site)\b", bloco) or [None, ""])[1]
        bsb = j["bsb"] or bool(BSB.search(j["l"]))
        remoto = (not j["bsb"]) if not wp else wp in ("Remoto", "Remote")
        if bsb and not wp:
            mod = "Não informado"
        elif not wp and not re.fullmatch(r"\s*(Brasil|Brazil)\s*", j["l"] or ""):
            # a página pública não mostra a modalidade e a vaga é de uma cidade fora do DF:
            # regra: fora de Brasília só entra vaga remota confirmada -> fica fora do site
            MOTIVOS.setdefault("modalidade não confirmada (fora de BSB)", []).append(j["t"][:60])
            continue
        else:
            mod = {"Remote": "Remoto", "Hybrid": "Híbrido", "On-site": "Presencial"}.get(wp, wp or "Remoto")
        ok, _ = aceita(j["t"], desc, remoto, bsb)
        if not ok:
            continue
        # Candidatura simplificada (Easy Apply) aparece no site como plataforma própria
        ap = classificar_html(h)
        v = vaga("linkedin-" + j["id"], PLAT_SIMPL if ap == "simplificada" else "LinkedIn", j["t"], j["c"], (j["dt"] or "")[:10] or HOJE.isoformat(), mod,
                 "Brasília, DF" if bsb else "Brasil", "", "https://www.linkedin.com/jobs/view/%s/" % j["id"], desc)
        if ap:
            v["li_ap"] = ap
        out.append(v)
    salvar_estado(est)
    completo = not interrompidas and not nao_feitas and not pendentes and not falhas_det
    registra("LinkedIn", ok=completo, completo=completo, requisicoes=req, encontradas=len(mapa), do_email=n_email,
             candidatas=len(cand), aprovadas=len(out), buscas_interrompidas=len(interrompidas),
             buscas_para_proxima=len(nao_feitas), detalhes_para_proxima=pendentes,
             interrompidas=["%s | %s | pág %d" % (a, b.split(",")[0], c // 10 + 1) for a, b, c in interrompidas[:20]], erros=erros[:10])
    return out


SEM_LINKEDIN = os.environ.get("LI_NO_GITHUB", "") == "1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vagas", required=True); ap.add_argument("--saida", required=True); ap.add_argument("--log", default="")
    ap.add_argument("--so", default="", help="lista de plataformas (gupy,solides,trampos,linkedin)")
    a = ap.parse_args()
    t = open(a.vagas, encoding="utf-8").read()
    ja = {v["id"] for v in json.loads(t[t.index("{"):t.rindex("}") + 1])["vagas"]}
    todas = []
    for nome, f in (("gupy", gupy), ("solides", solides), ("trampos", trampos), ("linkedin", lambda: linkedin(ja))):
        if a.so and nome not in a.so.split(","):
            continue
        if nome == "linkedin" and SEM_LINKEDIN and "linkedin" not in a.so.split(","):
            continue   # o LinkedIn roda no computador (o IP do GitHub leva 429)
        try:
            todas += f()
        except Exception as e:
            registra(nome, ok=False, erro=repr(e)[:300])
            print("FALHA", nome, repr(e)[:300])
    novas = [v for v in todas if v["id"] not in ja and (not APENAS_DBA or v.get("tipo") == "dba")]
    json.dump(novas, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    LOG["total_aprovadas"] = len(novas)
    ok_pub = all(LOG["plataformas"].get(n, {}).get("ok") for n in ("Gupy", "Sólides", "Trampos"))
    li_ok = SEM_LINKEDIN or LOG["plataformas"].get("LinkedIn", {}).get("completo")
    if ok_pub and li_ok and not a.so:
        LOG["ultima_ok"] = HOJE.isoformat()
    else:   # mantém a data da última coleta completa
        try:
            LOG["ultima_ok"] = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "log_publicas.json"), encoding="utf-8")).get("ultima_ok", "")
        except Exception:
            LOG["ultima_ok"] = ""
    LOG["descartes"] = {k: {"n": len(v), "ex": v[:5]} for k, v in MOTIVOS.items()}
    if "brutas" in LOG:
        LOG["brutas"] = {k: {"n": len(v), "mais_recente": max(v) if v else ""} for k, v in LOG["brutas"].items()}
    if a.log:
        json.dump(LOG, open(a.log, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(LOG, ensure_ascii=False))


if __name__ == "__main__":
    main()
