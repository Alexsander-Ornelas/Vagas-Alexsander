# Rodada incremental da automação de vagas.
# Uso: python3 rodada.py --vagas dados/vagas.js --busca busca.json --agora 2026-11-24T12:30:00-03:00 --saida saida/
# - mantém as vagas que já estão no site (e os currículos delas) como estão;
# - acrescenta só as vagas novas da busca (dedup por empresa + cargo; se já existir, só soma a plataforma/link);
# - gera o currículo (PT ou EN) de cada vaga nova em saida/curriculos/<id>/Currículo Alexsander Ornelas.pdf;
# - escreve saida/vagas.js (site local) e saida/vagas_publicar.js (GitHub Pages, currículos em curriculos/<id>.pdf).
import json, re, unicodedata, sys, os, argparse
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
from gerar_curriculo import gerar
NOMES = {"PBI":"Power BI","DAX":"DAX","PQ":"Power Query","SQL":"SQL","SQLS":"SQL Server","PY":"Python","SPK":"PySpark","FAB":"Microsoft Fabric","DBX":"Databricks","ADF":"Data Factory","AZ":"Azure","LH":"Lakehouse","ETL":"ETL/ELT","XL":"Excel","GIT":"Git","DIM":"Modelagem Dimensional","API":"APIs","GOV":"Qualidade de Dados","DASH":"Dashboards"}
PRIO_A = ["PBI","DAX","SQL","PQ","PY","DIM","GOV","XL","ETL","DASH","FAB","AZ","SQLS","SPK","GIT","API","ADF","LH"]
PRIO_E = ["SPK","DBX","PY","SQL","ETL","FAB","ADF","LH","AZ","SQLS","DIM","GOV","GIT","API","PBI","DAX","PQ","XL","DASH"]

def kws(codes, tipo):
    s = set(c for c in codes.split(",") if c)
    pr = PRIO_E if tipo == "engenheiro" else PRIO_A
    top = [c for c in pr if c in s and c != "DASH"]
    padrao = ["PY","SQL","PBI"] if tipo == "engenheiro" else ["PBI","SQL","DAX"]
    for c in padrao:
        if len(top) >= 3: break
        if c not in top: top.append(c)
    return top[:3], s

NOMES_EN = dict(NOMES, DIM="Dimensional Modeling", GOV="Data Quality", API="APIs", ETL="ETL/ELT")
def cv_dba(v, s):
    """Vagas de DBA / administrador de banco de dados: na Maxs Tecnologia o cargo vira DBA Pleno (pedido do Alexsander, 15/12/2026)."""
    if v.get("internacional"):
        p1 = "I administer SQL Server databases: installation, configuration, T-SQL scripting (triggers, views, procedures and functions), query tuning, backup and restore, and user and permission management."
        p2 = "I model and normalize data, build and maintain ETL solutions, automate tasks with scripts (Shell, PL/SQL, Python), document procedures and use Git for versioning" + (", with experience on AWS and Azure." if ("AZ" in s) else ".")
        return {"titulo": "SQL Server DBA | T-SQL, Query Tuning and Backup/Restore", "ordem": "dba", "idioma": "en", "resumo": [p1, p2]}
    p1 = "Administro bancos de dados SQL Server: instalação, configuração, scripts T-SQL (triggers, views, procedures e functions), tuning de queries, rotinas de backup e restore e gestão de usuários e permissões."
    p2 = "Faço modelagem e normalização de dados, desenvolvo e mantenho soluções de ETL, automatizo tarefas com scripts (Shell, PL/SQL, Python), documento procedimentos e versiono com Git" + (", com experiência em AWS e Azure." if ("AZ" in s) else ".")
    return {"titulo": "DBA Pleno | SQL Server, T-SQL e Tuning de Queries", "ordem": "dba", "resumo": [p1, p2]}

def cv_para(v):
    tipo = v["tipo"]; top, s = kws(v.get("kw",""), tipo)
    if tipo == "dba": return cv_dba(v, s)
    if v.get("internacional"):
        n = [NOMES_EN[c] for c in top]; lista = f"{n[0]}, {n[1]} and {n[2]}"
        if tipo == "engenheiro":
            p1 = "I build and maintain data ingestion and transformation pipelines with Microsoft Fabric, PySpark notebooks, Python and SQL Server, using relational and dimensional modeling in a Lakehouse."
            if "ADF" in s or "AZ" in s: p1 = "I build and maintain data ingestion and transformation pipelines in the Microsoft ecosystem (Fabric, Data Factory and Azure), with PySpark notebooks, Python and SQL Server and relational and dimensional modeling in a Lakehouse."
            p2 = "I tune SQL queries to reduce load times, apply data quality controls with reconciliation, monitoring, logs and alerts, and document solutions" + (", using Git for version control." if "GIT" in s else ".")
            if "PBI" in s: p2 += " I also deliver analysis-ready data for Power BI."
            return {"titulo": f"Data Engineer | {lista}", "ordem": tipo, "idioma": "en", "resumo": [p1, p2]}
        bi = re.search(r"\bBI\b|business intelligence|power ?bi", v["titulo"], re.I)
        p1 = "I build Power BI dashboards and reports with DAX and Power Query, turning finance, sales, marketing and HR data into KPIs that leadership tracks."
        if "PY" in s and "PBI" not in s: p1 = "I analyze data with SQL and Python and turn the results into KPIs and Power BI dashboards for finance, sales, marketing and HR teams."
        p2 = "I prepare and model data with SQL Server and relational and dimensional modeling, automate refreshes with pipelines and PySpark notebooks, and use reconciliation, logs and alerts to ensure data quality."
        if "XL" in s or "PQ" in s: p2 = "I prepare and clean data with SQL Server, advanced Excel and Power Query, automate refreshes with pipelines and PySpark notebooks, and use reconciliation, logs and alerts to ensure data quality."
        return {"titulo": f"{'BI Analyst' if bi else 'Data Analyst'} | {lista}", "ordem": tipo, "idioma": "en", "resumo": [p1, p2]}
    n = [NOMES[c] for c in top]
    lista = f"{n[0]}, {n[1]} e {n[2]}"
    if tipo == "engenheiro":
        titulo = f"Engenheiro de Dados | {lista}"
        p1 = "Desenvolvo e mantenho pipelines de ingestão e transformação de dados com Microsoft Fabric, notebooks PySpark, Python e SQL Server, com modelagem relacional e dimensional em Lakehouse."
        if "ADF" in s or "AZ" in s: p1 = "Desenvolvo e mantenho pipelines de ingestão e transformação de dados no ecossistema Microsoft (Fabric, Data Factory e Azure), com notebooks PySpark, Python e SQL Server e modelagem relacional e dimensional em Lakehouse."
        p2 = "Otimizo consultas SQL para reduzir o tempo de carga, aplico controles de qualidade de dados com reconciliação, monitoramento, logs e alertas e documento as soluções"
        p2 += (", versionando com Git." if "GIT" in s else ".")
        if "PBI" in s: p2 += " Também entrego dados prontos para consumo em Power BI."
    else:
        bi = re.search(r"\bBI\b|business intelligence|power ?bi", v["titulo"], re.I)
        titulo = f"{'Analista de BI Pleno' if bi else 'Analista de Dados Pleno'} | {lista}"
        p1 = "Desenvolvo dashboards e relatórios em Power BI, com DAX e Power Query, transformando dados de finanças, comercial, marketing e RH em indicadores que a liderança acompanha."
        if "PY" in s and "PBI" not in s: p1 = "Analiso dados com SQL e Python e transformo os resultados em indicadores e dashboards em Power BI para áreas de finanças, comercial, marketing e RH."
        p2 = "Preparo e modelo dados com SQL Server e modelagem relacional e dimensional, automatizo atualizações com pipelines e notebooks PySpark e uso reconciliação, logs e alertas para garantir a qualidade dos dados."
        if "XL" in s or "PQ" in s: p2 = "Preparo e trato bases com SQL Server, Excel avançado e Power Query, automatizo atualizações com pipelines e notebooks PySpark e uso reconciliação, logs e alertas para garantir a qualidade dos dados."
    return {"titulo": titulo, "ordem": tipo, "resumo": [p1, p2]}

def salario(v):
    if v.get("sal"): return {"valor": v["sal"], "origem": "divulgado", "fonte_nome": "Descrição da vaga", "fonte_url": ""}
    intl = v.get("internacional")
    jr = re.search(r"j[uú]nior|\bjr\b|junior|\bI\b|associate", v["titulo"], re.I)
    if intl:
        return {"valor": "US$ 2.500 – US$ 4.500/mês (vaga internacional, faixa não divulgada)", "origem": "pesquisado", "fonte_nome": "Referência: vaga remota de Data Engineer da Sezzle no Brasil divulga US$ 2.800–4.500/mês", "fonte_url": "https://www.linkedin.com/jobs/view/4487945636/"}
    if v["tipo"] == "dba":
        val = "R$ 4.500 – R$ 6.500/mês" if jr else "R$ 7.000 – R$ 10.000/mês"
    elif v["tipo"] == "engenheiro":
        val = "R$ 5.000 – R$ 7.000/mês" if jr else "R$ 9.000 – R$ 13.000/mês"
    else:
        val = "R$ 4.000 – R$ 6.000/mês" if jr else "R$ 6.000 – R$ 9.000/mês"
    return {"valor": val, "origem": "pesquisado", "fonte_nome": "Estimativa de mercado por cargo e nível (JobRise 2026 / Jooble); a empresa não divulga faixa", "fonte_url": "https://jobrise.io/pt/blog/tabela-de-salarios-tech-brasil-2026/"}

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


KRE = {"PBI":r"power ?bi","DAX":r"\bDAX\b","PQ":r"power ?query","SQL":r"\bSQL\b","SQLS":r"sql server|t-sql","PY":r"python","SPK":r"pyspark|spark","FAB":r"fabric","DBX":r"databricks","ADF":r"data factory","AZ":r"azure","LH":r"lakehouse","ETL":r"\bETL|ELT\b","XL":r"excel","GIT":r"\bgit\b","DIM":r"dimensional|modelagem","API":r"\bAPIs?\b","GOV":r"governan|qualidade","EN":r"ingl[eê]s"}

def chave(v):
    e = norm(v["empresa"]).replace("brasil","").replace("group","").split()[0] if norm(v["empresa"]) else ""
    return e + "|" + norm(re.sub(r"^.*?\|\s*", "", v["titulo"]) if v["titulo"].lower().startswith(("hitss |","bemol")) else v["titulo"])

PT = r"\b(de|da|do|dados|engenheiro|analista|desenvolvedor|pleno|j[uú]nior|remoto|trabalho|consultor)\b"
INTL_EMP = r"BairesDev|Jobgether|INDI Staffing|AgileEngine|Flatiron|Pathfinder|Formulated|Capgemini|Velozient|Wellhub|FullStack|Block Labs|HCLTech|Crossing Hurdles|Sezzle|Syneos|Sigma Software|StratifyIQ|BEES|VTEX|Tata Consultancy|Joblet|Chainlink"
def eh_intl(v):
    if re.search(INTL_EMP, v["empresa"]) and not re.search(PT, v["titulo"], re.I): return True
    d = v.get("descricao","").replace("Descrição completa no link da vaga (LinkedIn).","").replace("Vaga em inglês.",""); t = v["titulo"]
    if re.search(r"Descri[cç][aã]o em ingl[eê]s|Em ingl[eê]s\.|CV em ingl[eê]s", d): return True
    en = len(re.findall(r"\b(the|and|with|you|years|of|to|for|in)\b", d)); pt = len(re.findall(r"\b(de|para|com|em|dados|e|do|da|no|na|que)\b", d))
    if en >= 3 and en > pt: return True
    if pt >= 4: return False
    if re.search(PT, t, re.I): return False
    return bool(re.search(r"\b(remote|engineer|analyst|developer|modeler|data)\b", t, re.I))

ap = argparse.ArgumentParser(); ap.add_argument("--vagas", required=True); ap.add_argument("--busca", required=True)
ap.add_argument("--agora", default=""); ap.add_argument("--saida", required=True); ap.add_argument("--custom_en", default=os.path.join(AQUI, "custom_en.json"))
A = ap.parse_args()
if not A.agora:  # sem --agora: usa o momento em que a busca terminou = agora, no horário de Brasília
    from datetime import datetime, timezone, timedelta
    A.agora = datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="seconds")
old = open(A.vagas, encoding="utf-8").read()
existentes = json.loads(old[old.index("{"):old.rindex("}")+1])["vagas"]
for v in existentes: v.setdefault("links", {v["plataformas"][0]: v["link"]}); v.setdefault("tipo", "dba" if re.search(r"\bdba\b|administrador[a]? (de )?(banco|base)s? de dados|banco de dados|database|sql server", v["titulo"], re.I) else "engenheiro" if re.search(r"engenh|engineer", v["titulo"], re.I) else "analista")
novas = []
for r in json.load(open(A.busca, encoding="utf-8")):
    novas.append({"id":r["id"],"dia":r["dia"],"titulo":r["tit"],"empresa":r["emp"],"contrato":r.get("ct") or "Não informado","local":r["loc"],"modalidade":r["mod"],
      "plataformas":list(r["src"]),"link":r["link"],"links":{r["src"][0]: r["link"]},"descricao":r["desc"],"tipo":r["tipo"],"sal":r.get("sal",""),"sal_obj":r.get("salario")})
    if r.get("li_ap"): novas[-1]["li_ap"] = r["li_ap"]
# Vagas exclusivas/afirmativas PcD não entram (pedido do Alexsander, que não é PcD).
PCD = r"exclusiv\w*[^.\n]{0,30}(pc ?d|defici)|(pc ?d|defici)\w*[^.\n]{0,30}exclusiv|afirmativ\w*[^.\n]{0,30}(pc ?d|defici)"
fora_pcd = [v for v in novas if re.search(PCD, v["titulo"] + " " + v["descricao"], re.I)]
novas = [v for v in novas if v not in fora_pcd]
if fora_pcd: print("descartadas (PcD):", [v["id"] for v in fora_pcd])
ids = {v["id"] for v in existentes}
todas = {chave(v): v for v in existentes}
adicionadas = []
for v in novas:
    k = chave(v)
    a = todas.get(k) or next((x for x in existentes if x["id"] == v["id"]), None)
    if a:
        for p in v["plataformas"]:
            if p not in a["plataformas"]: a["plataformas"].append(p)
            a["links"].setdefault(p, v["link"])
        continue
    todas[k] = v; adicionadas.append(v)
NOME = "Currículo Alexsander Ornelas.pdf"
custom_en = json.load(open(A.custom_en, encoding="utf-8")) if os.path.exists(A.custom_en) else {}
for v in adicionadas:
    v["kw"] = ",".join(k for k,p in KRE.items() if re.search(p, v["titulo"]+" "+v["descricao"], re.I))
    v["internacional"] = eh_intl(v)
    v["salario"] = v.pop("sal_obj", None) or salario(v)
    cv = custom_en[v["id"]] if (v["id"] in custom_en and v["internacional"]) else cv_para(v)
    os.makedirs(os.path.join(A.saida, "curriculos", v["id"]), exist_ok=True)
    gerar(cv, os.path.join(A.saida, "curriculos", v["id"], NOME))
    v["curriculo"] = "curriculos/"+v["id"]+"/"+NOME
    v.pop("kw", None); v.pop("sal", None)
vagas = list(todas.values())
vagas.sort(key=lambda v:(v["dia"], v["empresa"]), reverse=True)
dados = {"atualizado_em": A.agora, "vagas": vagas}
CAB = "// Arquivo reescrito pela automação a cada rodada. Não editar à mão.\nwindow.VAGAS_DADOS = "
os.makedirs(A.saida, exist_ok=True)
open(os.path.join(A.saida, "vagas.js"), "w", encoding="utf-8").write(CAB + json.dumps(dados, ensure_ascii=False, indent=1) + ";\n")
pub = json.loads(json.dumps(dados))
for v in pub["vagas"]:
    if v.get("curriculo"): v["curriculo"] = re.sub(r"curriculos/([^/]+)/.*$", r"curriculos/\1.pdf", v["curriculo"])  # vagas já enviadas ficam sem currículo
open(os.path.join(A.saida, "vagas_publicar.js"), "w", encoding="utf-8").write(CAB + json.dumps(pub, ensure_ascii=False, indent=1) + ";\n")
json.dump([v["id"] for v in adicionadas], open(os.path.join(A.saida, "novas.json"), "w"))
print(len(vagas), "vagas no total;", len(adicionadas), "novas:")
for v in adicionadas: print(" -", v["dia"], v["titulo"], "|", v["empresa"], "|", "EN" if v["internacional"] else "PT")
