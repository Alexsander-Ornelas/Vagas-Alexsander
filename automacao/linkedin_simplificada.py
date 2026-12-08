"""Separa as vagas do LinkedIn com "Candidatura simplificada" (Easy Apply) numa plataforma própria do site.

Para cada vaga de dados/vagas.js que tem a plataforma "LinkedIn" e ainda não foi checada (campo li_ap),
abre a página pública da vaga (sem login) e vê o botão:
  - botão que leva para fora do LinkedIn  -> li_ap = "externa" (continua "LinkedIn")
  - botão de candidatura dentro do LinkedIn -> li_ap = "simplificada" e a plataforma vira PLAT
Roda no GitHub Actions depois do rodar.py. Uso: python automacao/linkedin_simplificada.py dados/vagas.js [--max 60]
"""
import json, re, sys, time
import requests

PLAT = "LinkedIn (Simplificada)"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
      "Accept-Language": "pt-BR,pt;q=0.9"}


def classificar_html(h):
    """'simplificada', 'externa' ou '' (não deu para saber)."""
    if not h or len(h) < 2000:
        return ""
    if re.search(r"offsite", h, re.I):
        return "externa"
    if "apply-button--default" in h:
        return "simplificada"
    return ""


def aplicar(v, tipo):
    """Grava o resultado na vaga; se simplificada, troca 'LinkedIn' por PLAT em plataformas e links."""
    v["li_ap"] = tipo
    if tipo != "simplificada":
        return False
    v["plataformas"] = [PLAT if p == "LinkedIn" else p for p in v.get("plataformas", [])]
    links = v.get("links") or {}
    if "LinkedIn" in links:
        links = {(PLAT if k == "LinkedIn" else k): u for k, u in links.items()}
        v["links"] = links
    return True


def main(caminho, maximo=60):
    txt = open(caminho, encoding="utf-8").read()
    ini, fim = txt.index("{"), txt.rindex("}") + 1
    dados = json.loads(txt[ini:fim])
    S = requests.Session(); S.headers.update(UA)
    feitas = mudou = 0
    for v in dados["vagas"]:
        if feitas >= maximo:
            break
        if "LinkedIn" not in v.get("plataformas", []) or v.get("li_ap"):
            continue
        jid = (re.search(r"linkedin\.com/jobs/view/(\d+)", (v.get("links") or {}).get("LinkedIn", "") or v.get("link", "")) or [None, None])[1]
        if not jid:
            continue
        try:
            r = S.get("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/" + jid, timeout=30)
        except Exception:
            break
        feitas += 1
        if r.status_code == 429:
            break
        tipo = classificar_html(r.text) if r.status_code == 200 else ""
        if not tipo and r.status_code == 200 and len(r.text) >= 2000:
            tipo = "indefinida"   # página abriu mas sem botão reconhecível: fica como LinkedIn e não é checada de novo
        if tipo:
            mudou += aplicar(v, tipo)
        time.sleep(1.5)
    open(caminho, "w", encoding="utf-8").write(txt[:ini] + json.dumps(dados, ensure_ascii=False, indent=1) + txt[fim:])
    print(f"LinkedIn: {feitas} checadas, {mudou} com candidatura simplificada")


if __name__ == "__main__":
    a = sys.argv[1:]
    mx = int(a[a.index("--max") + 1]) if "--max" in a else 60
    main(a[0], mx)
