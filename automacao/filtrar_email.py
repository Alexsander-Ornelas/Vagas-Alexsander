"""Aplica as regras da busca às vagas que chegaram pelos alertas do Indeed no e-mail (automacao/busca_email.json,
gravado pelo Google Apps Script) e grava só as aprovadas, no formato do rodada.py.
Uso: python automacao/filtrar_email.py --vagas dados/vagas.js --entrada automacao/busca_email.json --saida /tmp/busca_email_ok.json
"""
import argparse, json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from filtros import titulo_fora_de_bsb, cargo_ok, exige_outra_cidade, eh_pcd, tipo, BSB

ap = argparse.ArgumentParser(); ap.add_argument("--vagas", required=True); ap.add_argument("--entrada", required=True); ap.add_argument("--saida", required=True)
a = ap.parse_args()
desde = os.environ.get("DESDE") or (datetime.now(timezone(timedelta(hours=-3))).date() - timedelta(days=1)).isoformat()
t = open(a.vagas, encoding="utf-8").read()
ja = {v["id"] for v in json.loads(t[t.index("{"):t.rindex("}") + 1])["vagas"]}
entrada = json.load(open(a.entrada, encoding="utf-8")) if os.path.exists(a.entrada) else []
out = []
for r in entrada:
    if r["id"] in ja or r.get("dia", "") < desde:
        continue
    bsb, remoto, desc = bool(BSB.search(r.get("loc_txt", ""))), bool(r.get("remoto")), r.get("desc", "")
    if eh_pcd(r["tit"] + " " + desc) or not cargo_ok(r["tit"], desc) or not (remoto or bsb):
        continue
    if (not bsb and titulo_fora_de_bsb(r["tit"])) or (remoto and not bsb and exige_outra_cidade(desc)):
        continue
    v = {"id": r["id"], "src": ["Indeed"], "tit": r["tit"], "emp": r["emp"], "dia": r["dia"], "mod": "Remoto" if remoto else "Não informado",
         "loc": "Brasília, DF" if bsb else "Brasil", "ct": "Não informado", "tipo": tipo(r["tit"]), "link": r["link"],
         "desc": (desc + "\n\nDescrição completa no link da vaga (Indeed).").strip()}
    if r.get("sal"):
        v["sal"] = r["sal"]
    out.append(v)
json.dump(out, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(entrada), "vagas nos alertas;", len(out), "aprovadas:", [v["tit"] + " | " + v["emp"] for v in out])
