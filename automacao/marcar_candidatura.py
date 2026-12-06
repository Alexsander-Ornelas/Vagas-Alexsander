# Marca a situação da candidatura de uma ou mais vagas no site (campo "candidatura" de cada vaga).
# Uso: python3 marcar_candidatura.py --status solicitada|enviada|erro [--obs "texto curto"] [--status-js dados/status.js ...] --ids id1 id2 ... -- arquivo1.js [arquivo2.js ...]
# Ex.: python3 marcar_candidatura.py --status enviada --status-js dados/status.js publicar/dados/status.js --ids linkedin-4494170286 -- dados/vagas.js publicar/dados/vagas.js
# - "enviada": a vaga some da página de Vagas e, com --status-js, entra na página de Status como "Aguardando retorno"
#   (se ainda não estiver lá: mesma empresa + mesmo título).
# Candidatura feita por fora (achada no e-mail): em vez de --ids, use --nome "Empresa|trecho do título" (pode repetir) e
#   --etapa "Candidatura feita por você (confirmação por e-mail em DD/MM)"; o script mostra quais vagas casaram.
# Candidatura pedida pelo botão Candidatar (sem --nome) entra em Status com "automatica": true — conta para o alerta de
#   20 resultados negativos do site; também grava "aplicada_em" (data e hora de Brasília), usado no e-mail diário das 23h (recusa, ou sem resposta há mais de 40 dias).
# A data gravada é a de hoje no horário de Brasília. Mantém o resto dos arquivos como está.
import json, re, unicodedata, argparse
from datetime import datetime, timezone, timedelta
ap = argparse.ArgumentParser()
ap.add_argument("--status", required=True, choices=["solicitada", "enviada", "erro"])
ap.add_argument("--obs", default="")
ap.add_argument("--status-js", nargs="*", default=[])
ap.add_argument("--ids", nargs="+", default=[])
ap.add_argument("--nome", action="append", default=[], help='"Empresa|trecho do título" (busca sem acento/maiúscula)')
ap.add_argument("--etapa", default="Candidatura enviada pela automação (pedido pelo site)")
ap.add_argument("--data", default="", help="AAAA-MM-DD da candidatura (padrão: hoje); use a data do e-mail de confirmação")
ap.add_argument("arquivos", nargs="+")
A = ap.parse_args()
hoje = A.data or datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")
agora = datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="seconds")  # data e hora (Brasília) do envio pela automação
n = lambda s: re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()
def ler(arq):
    txt = open(arq, encoding="utf-8").read()
    return txt, json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
def gravar(arq, txt, D):
    open(arq, "w", encoding="utf-8").write(txt[:txt.index("{")] + json.dumps(D, ensure_ascii=False, indent=1) + ";\n")

if A.nome:
    txt0, D0 = ler(A.arquivos[0])
    for par in A.nome:
        e, t = (par.split("|", 1) + [""])[:2]
        casou = [v["id"] for v in D0["vagas"] if n(e) and n(e) in n(v["empresa"]) and n(t) in n(v["titulo"])]
        print("nome", repr(par), "->", casou or "nenhuma vaga no site")
        A.ids += casou
if not A.ids: raise SystemExit("nenhuma vaga para marcar")
enviadas = {}
for arq in A.arquivos:
    txt, D = ler(arq); achou = []
    for v in D["vagas"]:
        if v["id"] in A.ids:
            v["candidatura"] = {"status": A.status, "data": hoje, **({"obs": A.obs} if A.obs else {}),
                               **({"aplicada_em": agora} if A.status == "enviada" and not A.nome else {})}
            achou.append(v["id"]); enviadas.setdefault(v["id"], v)
    gravar(arq, txt, D)
    print(arq, "| marcadas:", achou, "| não encontradas:", [i for i in A.ids if i not in achou])

if A.status == "enviada":
    for arq in A.status_js:
        txt, D = ler(arq); C = D["candidaturas"]; novas = 0
        for v in enviadas.values():
            if any(n(c["empresa"]) == n(v["empresa"]) and n(c["titulo"]) == n(v["titulo"]) for c in C): continue
            local = " · ".join(x for x in [v.get("local", ""), v.get("modalidade", "")] if x)
            C.append({"titulo": v["titulo"], "empresa": v["empresa"], "local": local, "plataforma": (v.get("plataformas") or [""])[0],
                      "candidatura": datetime.strptime(hoje, "%Y-%m-%d").strftime("%d/%m/%Y"), "data_aprox": hoje,
                      "status": "Aguardando retorno", "etapa": A.etapa,
                      "etapa_atual": None, "etapas_total": None, "observacao": A.obs, "link": v.get("link", ""),
                      **({} if A.nome else {"automatica": True, "aplicada_em": agora})})
            novas += 1
        D["atualizado_em"] = datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="seconds")
        gravar(arq, txt, D)
        print(arq, "| candidaturas acrescentadas:", novas, "| total:", len(C))
