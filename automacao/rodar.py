"""Rodada completa sem o Claude: junta as buscas, roda o rodada.py, copia os currículos e grava dados/vagas.js.

Uso (na raiz do repositório):
  python automacao/rodar.py busca1.json [busca2.json ...]
Cada busca*.json vem de um coletor (coletar_publicas.py no GitHub, coletar_local.py no computador).
Imprime o resumo e grava automacao/ultima_rodada.json (o que entrou, de onde, falhas).
"""
import json, os, shutil, subprocess, sys, glob
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTO = os.path.join(RAIZ, "automacao")
VAGAS = os.path.join(RAIZ, "dados", "vagas.js")
SAIDA = os.path.join(AUTO, "_saida")
NOME = "Currículo Alexsander Ornelas.pdf"
EMPRESAS_BLOQUEADAS = r"baires\s*dev"


def main(buscas):
    # vagas que a revisão do Claude descartou não voltam (mesmo id ou mesma empresa + cargo)
    desc = os.path.join(AUTO, "descartadas.json")
    bloq = json.load(open(desc, encoding="utf-8")) if os.path.exists(desc) else []
    ids_bloq = {x["id"] for x in bloq}
    import re, unicodedata
    nn = lambda s: re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()
    chaves_bloq = {x.get("chave") for x in bloq}
    juntas, vistos = [], set()
    for b in buscas:
        if not os.path.exists(b):
            continue
        for v in json.load(open(b, encoding="utf-8")):
            if v["id"] in ids_bloq or nn(v.get("emp")) + "|" + nn(v.get("tit")) in chaves_bloq:
                continue
            # empresas que o Alexsander não quer mais ver (nenhuma vaga delas entra no site)
            if re.search(EMPRESAS_BLOQUEADAS, (v.get("emp") or "") + " " + (v.get("tit") or ""), re.I):
                continue
            if v["id"] not in vistos:
                vistos.add(v["id"]); juntas.append(v)
    shutil.rmtree(SAIDA, ignore_errors=True); os.makedirs(SAIDA)
    bj = os.path.join(SAIDA, "busca.json")
    json.dump(juntas, open(bj, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.join(AUTO, "rodada.py"), "--vagas", VAGAS, "--busca", bj, "--saida", SAIDA],
                       capture_output=True, text=True)
    print(r.stdout); print(r.stderr, file=sys.stderr)
    if r.returncode != 0:
        sys.exit(r.returncode)
    novas = json.load(open(os.path.join(SAIDA, "novas.json")))
    for i in novas:
        src = os.path.join(SAIDA, "curriculos", i, NOME)
        if os.path.exists(src):
            shutil.copy(src, os.path.join(RAIZ, "curriculos", i + ".pdf"))
    shutil.copy(os.path.join(SAIDA, "vagas_publicar.js"), VAGAS)
    info = {"quando": datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="seconds"),
            "novas": [{"id": v["id"], "titulo": v["tit"], "empresa": v["emp"], "plataforma": v["src"][0]} for v in juntas if v["id"] in novas],
            "buscas": [os.path.basename(b) for b in buscas]}
    json.dump(info, open(os.path.join(AUTO, "ultima_rodada.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    shutil.rmtree(SAIDA, ignore_errors=True)
    print(len(novas), "vagas novas")


if __name__ == "__main__":
    main(sys.argv[1:] or glob.glob(os.path.join(AUTO, "busca_*.json")))
