"""Confere se as vagas da aba Vagas ainda aceitam candidatura; as encerradas saem do site (e não voltam).

Roda no GitHub Actions todo domingo às 05:00 de Brasília (verificar_abertas.yml), sem o Claude.
Para cada vaga visível (em dados/vagas.js e com candidatura não enviada), olha cada link:
  LinkedIn  página pública da vaga: "closed-job" / "não aceita candidaturas" = encerrada
  Gupy      página da vaga: sem "Inscrições abertas" / "Candidatar-se" = encerrada
  Sólides   API do portal: a vaga precisa continuar listada e "em_andamento"
  Catho     página da vaga: se redireciona para a lista de vagas = encerrada
  Indeed    página da vaga: "Essa vaga expirou" = encerrada (se o Indeed bloquear, fica como "não deu para conferir")
  outros    página carrega com o título = aberta
Vaga só sai quando nenhum link dela está aberto e pelo menos um confirma o encerramento.
Vagas sem link conferível (WhatsApp, alerta por e-mail) saem quando passam de DIAS_SEM_LINK dias.
Uso: python automacao/verificar_abertas.py [--simular]
"""
import json, os, re, subprocess, sys, time
from datetime import date, datetime
import requests

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAGAS = os.path.join(RAIZ, "dados", "vagas.js")
DIAS_SEM_LINK = 30
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
                  "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"})
FECHADA = re.compile(r"closed-job|N[ãa]o aceita (mais )?candidaturas|No longer accepting applications|not accepting applications|"
                     r"Essa vaga expirou|This job has expired|vaga (foi )?encerrada|Vaga n[ãa]o encontrada|inscri[çc][õo]es encerradas", re.I)


PAUSA = {"s": 4}
BLOQ = {"n": 0}   # 429 seguidos do LinkedIn: depois de 6, para de insistir (fica "não deu para conferir")


def get(url, tent=2, **kw):
    for i in range(tent):
        try:
            r = S.get(url, timeout=30, **kw)
        except Exception:
            time.sleep(5); continue
        if r.status_code == 429:
            time.sleep(15); continue
        return r
    return None


def linkedin(url):
    m = re.search(r"view/(\d+)", url)
    if not m or BLOQ["n"] >= 6:
        return "?"
    r = get("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/" + m.group(1)); time.sleep(PAUSA["s"])
    BLOQ["n"] = BLOQ["n"] + 1 if (r is None or r.status_code == 429) else 0
    if r is None or r.status_code != 200:
        return "fechada" if r is not None and r.status_code in (404, 410) else "?"
    if FECHADA.search(r.text):
        return "fechada"
    return "aberta" if re.search(r"top-card-layout__title|topcard__title", r.text) else "?"


def gupy(url):
    r = get(url); time.sleep(1)
    if r is None:
        return "?"
    if r.status_code in (404, 410):
        return "fechada"
    if re.search(r"Inscri[çc][õo]es abertas|Candidatar-se|applyButton|isPublished\"?:\s*true", r.text):
        return "aberta"
    return "fechada" if FECHADA.search(r.text) else "?"


def solides(v):
    sid = v["id"].split("solides-", 1)[-1]
    r = get("https://vagas.solides.com.br/api/vacancies", params={"page": 1, "take": 50, "title": v["titulo"], "locations": ""})
    if r is None or r.status_code != 200:
        return "?"
    try:
        d = r.json(); L = d.get("data", {}).get("data") if isinstance(d.get("data"), dict) else d.get("data")
    except Exception:
        return "?"
    j = next((j for j in (L or []) if str(j.get("id")) == sid), None)
    return "aberta" if j and j.get("currentState", "em_andamento") == "em_andamento" else "fechada"


def catho(url):
    r = get(url); time.sleep(1)
    if r is None or r.status_code >= 500 or r.status_code == 403:
        return "?"
    if r.status_code in (404, 410):
        return "fechada"
    num = re.search(r"/(\d{6,})/?$", url)
    if num and num.group(1) not in r.url:
        return "fechada"   # redirecionou para a lista de vagas
    return "fechada" if FECHADA.search(r.text) else "aberta"


def generico(url):
    r = get(url); time.sleep(1)
    if r is None or r.status_code in (401, 403, 429) or r.status_code >= 500:
        return "?"
    if r.status_code in (404, 410) or FECHADA.search(r.text):
        return "fechada"
    return "aberta"


def checar(v):
    res = {}
    for plat, url in (v.get("links") or {(v.get("plataformas") or ["?"])[0]: v.get("link", "")}).items():
        if not url or "mail.google.com" in url or "web.whatsapp.com" in url:
            continue
        if "linkedin.com" in url:
            res[plat] = linkedin(url)
        elif ".gupy.io" in url:
            res[plat] = gupy(url)
        elif "solides" in url or v["id"].startswith("solides-"):
            res[plat] = solides(v)
        elif "catho.com.br" in url:
            res[plat] = catho(url)
        else:
            res[plat] = generico(url)
    return res


def main():
    simular = "--simular" in sys.argv
    t = open(VAGAS, encoding="utf-8").read()
    vagas = json.loads(t[t.index("{"):t.rindex("}") + 1])["vagas"]
    vis = [v for v in vagas if (v.get("candidatura") or {}).get("status") != "enviada"]
    sair, sem_conferir, resumo = [], [], {"aberta": 0, "fechada": 0, "?": 0}
    PAUSA["s"] = 4
    resultados = {v["id"]: checar(v) for v in vis}
    # 2ª e 3ª passadas, mais devagar, para os links que o LinkedIn bloqueou (429) na primeira
    for rodada in (1, 2):
        pend = [v for v in vis if "?" in resultados[v["id"]].values() and "aberta" not in resultados[v["id"]].values()]
        if not pend:
            break
        time.sleep(120); BLOQ["n"] = 0; PAUSA["s"] = 10
        for v in pend:
            resultados[v["id"]] = checar(v)
    for v in vis:
        res = resultados[v["id"]]
        for s in res.values():
            resumo[s] += 1
        if not res:
            dias = (date.today() - datetime.strptime(v.get("dia", "2000-01-01")[:10], "%Y-%m-%d").date()).days
            if dias > DIAS_SEM_LINK:
                sair.append((v, "Sem link para conferir e publicada há %d dias" % dias))
            continue
        if "aberta" in res.values():
            continue
        if "fechada" in res.values():
            sair.append((v, "Vaga encerrada (" + ", ".join(p for p, s in res.items() if s == "fechada") + ")"))
        else:
            sem_conferir.append(v["id"])
    print("links conferidos:", resumo, "| vagas que saem:", len(sair), "| não deu para conferir:", sem_conferir)
    for v, motivo in sair:
        print(" -", v["id"], "|", v["titulo"], "|", v["empresa"], "|", motivo)
        if not simular:
            subprocess.run([sys.executable, os.path.join(RAIZ, "automacao", "revisao.py"), "descartar", v["id"], "--motivo", motivo], check=True)


if __name__ == "__main__":
    main()
