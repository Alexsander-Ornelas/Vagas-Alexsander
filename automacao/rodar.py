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


# ---- Filtros extras (27/12/2026): repetidas, já candidatadas/descartadas, sênior escondido em post ----
import re as _re, unicodedata as _ud
_NN = lambda s: _re.sub(r"[^a-z0-9]+", " ", _ud.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()
_RUIDO = set("de da do dos das e em para a o remoto remote home office brasil brazil pl pleno jr junior mid level vaga 100 hibrido presencial clt pj ou com na no i ii iii analista analyst engenheiro engenheira engineer pessoa dados data".split())
_EMP_RUIDO = set("brasil brazil group grupo ltda sa s a tecnologia technology tecnologias solucoes oficial via".split())

def _emp_tokens(e):
    t = [w for w in _NN(e).split() if w not in _EMP_RUIDO]
    return t[0] if t else ""

def _tit_tokens(t):
    t = _re.sub(r"\(.*?\)", " ", t or "")
    return frozenset(w for w in _NN(t).split() if w not in _RUIDO and len(w) > 1)

def _parecidas(a, b):
    """Mesmo cargo na mesma empresa: tokens do título quase iguais (Jaccard >= 0.6) ou um contido no outro."""
    if a == b:
        return True
    if not a or not b:
        return False
    inter = len(a & b)
    return inter >= 2 and (inter / len(a | b) >= 0.6 or inter == min(len(a), len(b)))

def _ja_conhecidas():
    """(empresa, tokens do cargo) das candidaturas já feitas (status.js) e das descartadas."""
    out = []
    st = os.path.join(RAIZ, "dados", "status.js")
    if os.path.exists(st):
        t = open(st, encoding="utf-8").read()
        try:
            for c in json.loads(t[t.index("{"):t.rindex("}") + 1]).get("candidaturas", []):
                out.append((_emp_tokens(c.get("empresa")), _tit_tokens(c.get("titulo")), "candidatura"))
        except Exception as e:
            print("aviso: status.js ilegível:", e)
    dj = os.path.join(AUTO, "descartadas.json")
    if os.path.exists(dj):
        for x in json.load(open(dj, encoding="utf-8")):
            emp, _, tit = (x.get("chave") or "").partition("|")
            out.append((emp.split()[0] if emp.split() else "", _tit_tokens(tit), "descartada"))
    return out

_SENIOR = _re.compile(r"(s[eê]nior|\bsr\.?\b|\blead\b|especialista|specialist|n[ií]vel especialista|principal|\bstaff\b)", _re.I)
_NIVEL_OK = _re.compile(r"(j[uú]nior|\bjr\.?\b|pleno|\bpl\b|mid[- ]?level|\bmid\b)", _re.I)
_ENG = _re.compile(r"(forma[çc][ãa]o|gradua[çc][ãa]o|ensino) superior( completa| completo)? em engenharia(?! de software| da computa| de dados)", _re.I)

def motivo_bloqueio(v, conhecidas):
    tit, emp, desc = v.get("tit") or "", v.get("emp") or "", v.get("desc") or ""
    et, tt = _emp_tokens(emp), _tit_tokens(tit)
    for ce, ct, tipo in conhecidas:
        if et and et == ce and _parecidas(tt, ct):
            return "repetida (" + tipo + ")"
    # post de feed: o título costuma vir sem nível; o nível real está no texto do post
    topo = desc[:900]
    if _SENIOR.search(tit) or (("post" in " ".join(v.get("src", [])).lower() or not _NIVEL_OK.search(tit)) and _SENIOR.search(topo) and not _NIVEL_OK.search(topo)):
        return "sênior/especialista"
    if _ENG.search(desc) and not _re.search(r"computa|\bTI\b|tecnologia da informa|sistemas de informa", desc, _re.I):
        return "exige formação em Engenharia"
    return None


def main(buscas):
    # vagas que a revisão do Claude descartou não voltam (mesmo id ou mesma empresa + cargo)
    desc = os.path.join(AUTO, "descartadas.json")
    bloq = json.load(open(desc, encoding="utf-8")) if os.path.exists(desc) else []
    ids_bloq = {x["id"] for x in bloq}
    import re, unicodedata
    nn = lambda s: re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()
    chaves_bloq = {x.get("chave") for x in bloq}
    conhecidas = _ja_conhecidas()
    juntas, vistos, barradas = [], set(), []
    for b in buscas:
        if not os.path.exists(b):
            continue
        for v in json.load(open(b, encoding="utf-8")):
            if v["id"] in ids_bloq or nn(v.get("emp")) + "|" + nn(v.get("tit")) in chaves_bloq:
                continue
            # empresas que o Alexsander não quer mais ver (nenhuma vaga delas entra no site)
            if re.search(EMPRESAS_BLOQUEADAS, (v.get("emp") or "") + " " + (v.get("tit") or ""), re.I):
                continue
            m = motivo_bloqueio(v, conhecidas)
            if m:
                barradas.append((v["id"], m)); continue
            if v["id"] not in vistos:
                vistos.add(v["id"]); juntas.append(v)
                conhecidas.append((_emp_tokens(v.get("emp")), _tit_tokens(v.get("tit")), "desta rodada"))
    if barradas:
        print("barradas antes de entrar no site:", barradas)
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
