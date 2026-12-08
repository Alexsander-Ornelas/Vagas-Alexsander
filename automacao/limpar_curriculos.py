"""Mantém só os currículos (PDF) das vagas que aparecem na aba Vagas do site.

Vaga visível = está em dados/vagas.js e a candidatura não foi enviada (as enviadas vão para Status).
Vagas descartadas já saem do vagas.js, então os currículos delas também são apagados.

Uso: python automacao/limpar_curriculos.py
Roda no GitHub Actions todo dia às 02:55 (limpeza.yml). No computador, a tarefa agendada
"Automacao Vagas - limpar curriculos" (scripts/limpar_curriculos.ps1, 03:00) faz o mesmo nas pastas locais.
"""
import json, os, re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def visiveis(vagas_js):
    t = open(vagas_js, encoding="utf-8").read()
    vagas = json.loads(t[t.index("{"):t.rindex("}") + 1])["vagas"]
    return {v["id"] for v in vagas if not (v.get("candidatura") or {}).get("status") == "enviada"}


def id_do_arquivo(caminho, raiz_pasta):
    """curriculos/<id>.pdf ou curriculos/<id>/Currículo....pdf -> <id>"""
    rel = os.path.relpath(caminho, raiz_pasta).replace("\\", "/")
    primeiro = rel.split("/")[0]
    return re.sub(r"\.pdf$", "", primeiro, flags=re.I)


def limpar(pasta, manter):
    """Apaga os PDFs de `pasta` cujo id não está em `manter`. Devolve quantos apagou."""
    if not os.path.isdir(pasta):
        return 0
    n = 0
    for dp, _, fs in os.walk(pasta, topdown=False):
        for f in fs:
            if f.lower().endswith(".pdf"):
                c = os.path.join(dp, f)
                if id_do_arquivo(c, pasta) not in manter:
                    os.remove(c); n += 1
        if dp != pasta and not os.listdir(dp):
            os.rmdir(dp)
    return n


def main():
    manter = visiveis(os.path.join(RAIZ, "dados", "vagas.js"))
    n = limpar(os.path.join(RAIZ, "curriculos"), manter)
    print("vagas na aba Vagas:", len(manter), "| PDFs apagados:", n)


if __name__ == "__main__":
    main()
