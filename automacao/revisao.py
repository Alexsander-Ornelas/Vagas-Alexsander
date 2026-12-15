"""Ferramenta da revisão diária do Claude (gasta pouco: mostra só o essencial e edita os dados sem abrir arquivos grandes).

  python automacao/revisao.py listar [--desde AAAA-MM-DD]          vagas novas (padrão: ontem e hoje), resumidas
  python automacao/revisao.py ver <id>                             descrição inteira de uma vaga
  python automacao/revisao.py descartar <id> --motivo "texto"       tira do site e não deixa voltar (descartadas.json)
  python automacao/revisao.py corrigir <id> [--titulo X] [--empresa X] [--local X] [--modalidade X] [--contrato X]
  python automacao/revisao.py salario <id> --valor "R$ 6.000 – R$ 8.000/mês" --fonte "Glassdoor: ..." [--url URL]
  python automacao/revisao.py status --empresa X --titulo "trecho" --status "Não avançou" --etapa "..." [--obs "..."]
  python automacao/revisao.py nova-candidatura --empresa X --titulo X --plataforma X --data AAAA-MM-DD --status "Aguardando retorno" [--etapa ..] [--obs ..] [--link ..]
  python automacao/revisao.py status-hoje                          o que mudou hoje na aba Status (pelo histórico do git)
Depois: git add -A && git commit && git push (pull --rebase antes).
"""
import argparse, json, os, re, subprocess, sys, unicodedata
from datetime import datetime, timedelta, timezone
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAGAS, STATUS = os.path.join(RAIZ, "dados", "vagas.js"), os.path.join(RAIZ, "dados", "status.js")
DESC = os.path.join(RAIZ, "automacao", "descartadas.json")
BRT = timezone(timedelta(hours=-3))
n = lambda s: re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def ler(arq):
    t = open(arq, encoding="utf-8").read()
    return t, json.loads(t[t.index("{"):t.rindex("}") + 1])


def gravar(arq, t, D):
    open(arq, "w", encoding="utf-8").write(t[:t.index("{")] + json.dumps(D, ensure_ascii=False, indent=1) + ";\n")


def acha(D, i):
    v = next((v for v in D["vagas"] if v["id"] == i), None)
    if not v:
        sys.exit("vaga não encontrada: " + i)
    return v


ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
p = sp.add_parser("listar"); p.add_argument("--desde", default="")
p = sp.add_parser("ver"); p.add_argument("id")
p = sp.add_parser("descartar"); p.add_argument("id"); p.add_argument("--motivo", required=True)
p = sp.add_parser("corrigir"); p.add_argument("id")
for c in ("titulo", "empresa", "local", "modalidade", "contrato"):
    p.add_argument("--" + c)
p = sp.add_parser("salario"); p.add_argument("id"); p.add_argument("--valor", required=True); p.add_argument("--fonte", required=True); p.add_argument("--url", default="")
p = sp.add_parser("status")
for c in ("empresa", "titulo", "status", "etapa", "obs", "link"):
    p.add_argument("--" + c, required=c in ("empresa", "titulo"))
sp.add_parser("status-hoje")
p = sp.add_parser("nova-candidatura")
for c in ("empresa", "titulo", "plataforma", "data", "status", "etapa", "obs", "link"):
    p.add_argument("--" + c, required=c in ("empresa", "titulo", "plataforma", "data", "status"))
a = ap.parse_args()

if a.cmd == "listar":
    t, D = ler(VAGAS)
    desde = a.desde or (datetime.now(BRT).date() - timedelta(days=1)).isoformat()
    novas = [v for v in D["vagas"] if v.get("dia", "") >= desde and not (v.get("candidatura") or {}).get("status") == "enviada"]
    for v in novas:
        s = v.get("salario") or {}
        print(json.dumps({"id": v["id"], "titulo": v["titulo"], "empresa": v["empresa"], "plat": v.get("plataformas"), "local": v.get("local"),
                          "mod": v.get("modalidade"), "ct": v.get("contrato"), "intl": v.get("internacional"),
                          "sal": (s.get("valor"), s.get("origem"), (s.get("fonte_nome") or "")[:40]),
                          "desc": re.sub(r"\s+", " ", v.get("descricao", ""))[:500]}, ensure_ascii=False))
    print(len(novas), "vagas desde", desde)
elif a.cmd == "ver":
    t, D = ler(VAGAS); v = acha(D, a.id); print(v["titulo"], "|", v["empresa"], "|", v.get("link")); print(v.get("descricao", ""))
elif a.cmd == "descartar":
    t, D = ler(VAGAS); v = acha(D, a.id)
    D["vagas"] = [x for x in D["vagas"] if x["id"] != a.id]; gravar(VAGAS, t, D)
    L = json.load(open(DESC, encoding="utf-8")) if os.path.exists(DESC) else []
    L.append({"id": a.id, "chave": n(v["empresa"]) + "|" + n(v["titulo"]), "motivo": a.motivo, "em": datetime.now(BRT).date().isoformat()})
    json.dump(L, open(DESC, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cv = os.path.join(RAIZ, "curriculos", a.id + ".pdf")
    if os.path.exists(cv):
        os.remove(cv)
    print("descartada:", v["titulo"], "|", v["empresa"])
elif a.cmd == "corrigir":
    t, D = ler(VAGAS); v = acha(D, a.id)
    for c in ("titulo", "empresa", "local", "modalidade", "contrato"):
        if getattr(a, c):
            v[c] = getattr(a, c)
    gravar(VAGAS, t, D); print("corrigida:", v["titulo"], "|", v["empresa"], "|", v.get("local"), v.get("modalidade"), v.get("contrato"))
elif a.cmd == "salario":
    t, D = ler(VAGAS); v = acha(D, a.id)
    v["salario"] = {"valor": a.valor, "origem": "pesquisado", "fonte_nome": a.fonte, "fonte_url": a.url}
    gravar(VAGAS, t, D); print("salário:", v["titulo"], "->", a.valor)
elif a.cmd == "status":
    t, D = ler(STATUS)
    alvo = [c for c in D["candidaturas"] if n(a.empresa) in n(c["empresa"]) and n(a.titulo) in n(c["titulo"])]
    if len(alvo) != 1:
        sys.exit("precisa casar exatamente 1 candidatura; casou %d: %s" % (len(alvo), [c["empresa"] + " | " + c["titulo"] for c in alvo]))
    c = alvo[0]
    for k, campo in (("status", "status"), ("etapa", "etapa"), ("obs", "observacao"), ("link", "link")):
        if getattr(a, k):
            c[campo] = getattr(a, k)
    c["fonte_email"] = True; gravar(STATUS, t, D); print("status:", c["empresa"], "|", c["titulo"], "->", c["status"], "|", c["etapa"])
elif a.cmd == "nova-candidatura":
    t, D = ler(STATUS); C = D["candidaturas"]
    if any(n(c["empresa"]) == n(a.empresa) and n(c["titulo"]) == n(a.titulo) for c in C):
        sys.exit("já existe em Status")
    from urllib.parse import quote
    C.append({"titulo": a.titulo, "empresa": a.empresa, "local": "", "plataforma": a.plataforma, "candidatura": "", "data_aprox": a.data,
              "status": a.status, "etapa": a.etapa or "", "etapa_atual": None, "etapas_total": None, "observacao": a.obs or "",
              "link": a.link or "https://mail.google.com/mail/u/0/#search/" + quote(a.empresa), "fonte_email": True})
    gravar(STATUS, t, D); print("nova em Status:", a.empresa, "|", a.titulo, "->", a.status)
elif a.cmd == "status-hoje":
    hoje = datetime.now(BRT).date().isoformat()
    r = subprocess.run(["git", "-C", RAIZ, "log", "--since", hoje + "T00:00:00-03:00", "--format=%h %ad %s", "--date=format:%H:%M", "--", "dados/status.js"], capture_output=True, text=True)
    print(r.stdout or "nenhuma mudança hoje")
