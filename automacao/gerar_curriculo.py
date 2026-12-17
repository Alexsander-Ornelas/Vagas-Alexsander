"""Gera o currículo em PDF no mesmo padrão dos currículos base (ReportLab, Helvetica, A4).

Uso: python3 gerar_curriculo.py dados_vaga.json saida.pdf
O JSON traz só o que muda por vaga: titulo, resumo (lista de parágrafos),
ordem ("analista", "engenheiro" ou "dba"), idioma ("pt" ou "en") e, opcionalmente,
bullets ajustados por experiência. Nada além do que está aqui pode entrar no currículo.
"""
import json, sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import Color
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether

AZUL = Color(0.094118, 0.2, 0.294118)
nome = ParagraphStyle("nome", fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=AZUL)
titulo = ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=4)
contato = ParagraphStyle("contato", fontName="Helvetica", fontSize=9, leading=12)
secao = ParagraphStyle("secao", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=AZUL, spaceBefore=12, spaceAfter=5)
corpo = ParagraphStyle("corpo", fontName="Helvetica", fontSize=10, leading=13.5, spaceAfter=4)
linha = ParagraphStyle("linha", parent=corpo, spaceAfter=0)
cab = ParagraphStyle("cab", fontName="Helvetica-Bold", fontSize=10, leading=13.5)
bullet = ParagraphStyle("bullet", parent=corpo, leftIndent=12, firstLineIndent=-8, spaceAfter=3)

LINK = '<a href="{u}" color="#18334B"><u>{t}</u></a>'
LI = LINK.format(u="https://www.linkedin.com/in/alexsander-ornelas", t="linkedin.com/in/alexsander-ornelas")
PF = LINK.format(u="https://alexsander-ornelas.github.io/portfolio-alexsander", t="alexsander-ornelas.github.io/portfolio-alexsander")

BASE = {
 "pt": {
  "contato": ["Brasília, DF | (61) 99569-4388 | ornelasalexsander@gmail.com", "LinkedIn: " + LI, "Portfólio: " + PF],
  "secoes": ["RESUMO PROFISSIONAL", "COMPETÊNCIAS TÉCNICAS", "EXPERIÊNCIA PROFISSIONAL", "FORMAÇÃO ACADÊMICA", "CURSOS E CERTIFICAÇÕES"],
  "competencias": [
    ("Engenharia de dados", "SQL Server, T-SQL, Python, PySpark, ETL/ELT, pipelines e notebooks."),
    ("Banco de dados (DBA)", "administração de SQL Server, scripts T-SQL (triggers, views, procedures, functions), tuning de queries, backup e restore, usuários e permissões."),
    ("Plataforma e modelagem", "Microsoft Fabric, Databricks, Data Factory, Lakehouse, AWS, Azure, modelagem relacional e dimensional (modelo estrela)."),
    ("Business Intelligence", "Power BI, DAX, Power Query (M), KPIs, visualização de dados e Excel avançado."),
    ("Qualidade e operação", "reconciliação, monitoramento, logs, alertas, governança, segurança de dados e documentação técnica."),
    ("Ferramentas e métodos", "Git, Power Apps, Scrum e metodologias ágeis; automação de tarefas com scripts (Shell, PL/SQL, Python)."),
  ],
  "extras": [("Integrações", "consumo de APIs, inclusive extração de dados do ERP TOTVS via API."), ("Idioma", "inglês intermediário.")],
  "maxs": {"cab": ("Maxs Tecnologia | São Paulo, SP", "Analista de Dados Pleno | 03/2023 - Atual"), "bullets": [
    "Condução de projetos de dados para clientes, da solicitação à entrega, com metodologia ágil e Scrum.",
    "Extração, transformação e carga de dados em SQL Server, com cuidados de qualidade e governança na preparação de informações para relatórios e análises.",
    "Automação de relatórios de clientes com pipelines e notebooks PySpark, apoiando a atualização das informações de negócio.",
    "Atuação com Databricks em projetos de dados de clientes.",
    "Modelagem relacional e dimensional (modelo estrela) em projetos com AWS e Azure.",
    "Reconciliação de dados e monitoramento de processos com logs e alertas para identificar divergências e falhas.",
    "Documentação técnica e atuação com segurança de dados nas soluções analíticas.",
    "Desenvolvimento de dashboards em Power BI para clientes, abrangendo finanças, comercial, marketing, RH e DRE.",
    "Análises estatísticas em Excel e criação de aplicações em Power Apps para melhoria de processos internos."]},
  "maxs_dba": {"cab": ("Maxs Tecnologia | São Paulo, SP", "DBA Pleno | 03/2023 - Atual"), "bullets": [
    "Instalação, configuração e administração de bancos de dados SQL Server para clientes da empresa.",
    "Desenvolvimento de scripts T-SQL (triggers, views, procedures e functions) e tuning de queries para melhorar o desempenho.",
    "Modelagem de dados, normalização e otimização de bancos de dados.",
    "Rotinas de movimentação de dados, como backup e restore, e criação de usuários e permissões conforme solicitado.",
    "Desenvolvimento, implementação e manutenção de soluções de ETL e automação de tarefas com scripts (Shell, PL/SQL, Python); atuação também com Databricks.",
    "Documentação de processos, procedimentos e especificações técnicas; versionamento de scripts com Git.",
    "Desenvolvimento de dashboards em Power BI para clientes, conforme as requisições solicitadas."]},
  "ctj": {"cab": ("Casa Thomas Jefferson | Brasília, DF", "Engenheiro de Dados | 04/2024 - Atual"), "bullets": [
    "Automação da geração e atualização de relatórios com Microsoft Fabric e notebooks PySpark, eliminando o levantamento manual de dados durante reuniões executivas.",
    "Extração de dados do ERP TOTVS por meio de scripts e consumo de API para alimentar os projetos de dados no Microsoft Fabric.",
    "Ajuste de consultas SQL para reduzir o tempo de carregamento dos dados no Microsoft Fabric e apoiar a disponibilização de informações para análise.",
    "Desenvolvimento de dashboards em Power BI para a liderança, com indicadores de DRE, fluxo de alunos, vendas, faturamento, inadimplência e NPS de cancelamento.",
    "Criação de indicadores de participação dos vendedores nas vendas e no lucro, apoiando a análise de desempenho comercial."]},
  "suporte": {"cab": ("Casa Thomas Jefferson | Brasília, DF", "Suporte Técnico de TI N2 | 02/2022 - 04/2024"), "bullets": [
    "Suporte técnico N2: monitoramento e manutenção da rede local, Wi-Fi e cabeamento estruturado; configuração de e-mail, web, FTP e VPN; telefonia IP, VOIP e videoconferência.",
    "Criação, alteração e exclusão de acessos de usuários em ambientes Cloud e Active Directory; instalação e configuração de software e hardware, com orientação aos usuários.",
    "Documentação técnica da rede, gestão de chamados e suporte ao ERP TOTVS."]},
  "estagio": {"cab": ("Casa Thomas Jefferson | Brasília, DF", "Estagiário de TI | 07/2021 - 02/2022"), "bullets": [
    "Atendimento ao cliente, abertura e acompanhamento de chamados com fornecedores de TI e manutenção de hardware."]},
  "formacao": ("Bacharelado em Ciência da Computação", "Centro Universitário Estácio de Brasília | 2018 - 2022"),
  "cursos": [("Power Tuning", "Performance SQL Server Part 1; Dia a Dia de DBA."),
    ("Xperiun", "Power BI Specialist; DAX Master; Data Expert; Storytelling e Visualização de Dados 2.0."),
    ("GRAN", "Análise de Dados e Inteligência de Negócios."),
    ("Outros cursos", "Linguagem DAX Essencial; Power BI Fundamentals; Banco de Dados e SQL.")],
 },
 "en": {
  "contato": ["Brasília, DF, Brazil | +55 (61) 99569-4388 | ornelasalexsander@gmail.com", "LinkedIn: " + LI, "Portfolio: " + PF],
  "secoes": ["PROFESSIONAL SUMMARY", "TECHNICAL SKILLS", "PROFESSIONAL EXPERIENCE", "EDUCATION", "COURSES AND CERTIFICATIONS"],
  "competencias": [
    ("Data engineering", "SQL Server, T-SQL, Python, PySpark, ETL/ELT, pipelines and notebooks."),
    ("Databases (DBA)", "SQL Server administration, T-SQL scripts (triggers, views, procedures, functions), query tuning, backup and restore, users and permissions."),
    ("Platform and modeling", "Microsoft Fabric, Databricks, Data Factory, Lakehouse, AWS, Azure, relational and dimensional modeling (star schema)."),
    ("Business Intelligence", "Power BI, DAX, Power Query (M), KPIs, data visualization and advanced Excel."),
    ("Quality and operations", "reconciliation, monitoring, logs, alerts, governance, data security and technical documentation."),
    ("Tools and methods", "Git, Power Apps, Scrum and agile methods; task automation with scripts (Shell, PL/SQL, Python)."),
  ],
  "extras": [("Integrations", "API consumption, including data extraction from the TOTVS ERP via API."), ("Language", "intermediate English; native Portuguese.")],
  "maxs": {"cab": ("Maxs Tecnologia | São Paulo, Brazil", "Mid-level Data Analyst | 03/2023 - Present"), "bullets": [
    "Led client data projects from request to delivery, using agile methods and Scrum.",
    "Extraction, transformation and loading of data in SQL Server, with attention to data quality and governance when preparing information for reports and analyses.",
    "Automation of client reports with pipelines and PySpark notebooks, supporting the refresh of business information.",
    "Worked with Databricks on client data projects.",
    "Relational and dimensional modeling (star schema) in projects on AWS and Azure.",
    "Data reconciliation and process monitoring with logs and alerts to identify discrepancies and failures.",
    "Technical documentation and data security practices in analytics solutions.",
    "Development of Power BI dashboards for clients covering finance, sales, marketing, HR and income statement (P&L).",
    "Statistical analyses in Excel and Power Apps applications to improve internal processes."]},
  "maxs_dba": {"cab": ("Maxs Tecnologia | São Paulo, Brazil", "Mid-level DBA | 03/2023 - Present"), "bullets": [
    "Installation, configuration and administration of SQL Server databases for the company's clients.",
    "Development of T-SQL scripts (triggers, views, procedures and functions) and query tuning to improve performance.",
    "Data modeling, normalization and database optimization.",
    "Data movement routines such as backup and restore, and creation of users and permissions as requested.",
    "Development, implementation and maintenance of ETL solutions and task automation with scripts (Shell, PL/SQL, Python); also worked with Databricks.",
    "Documentation of processes, procedures and technical specifications; script versioning with Git.",
    "Development of Power BI dashboards for clients according to their requests."]},
  "ctj": {"cab": ("Casa Thomas Jefferson | Brasília, Brazil", "Data Engineer | 04/2024 - Present"), "bullets": [
    "Automated report generation and refresh with Microsoft Fabric and PySpark notebooks, eliminating manual data gathering during executive meetings.",
    "Extracted data from the TOTVS ERP through scripts and API calls to feed data projects in Microsoft Fabric.",
    "Tuned SQL queries to reduce data load time in Microsoft Fabric and speed up data availability for analysis.",
    "Developed Power BI dashboards for leadership with P&L, student flow, sales, revenue, delinquency and cancellation NPS indicators.",
    "Built indicators of each salesperson's share of sales and profit, supporting sales performance analysis."]},
  "suporte": {"cab": ("Casa Thomas Jefferson | Brasília, Brazil", "IT Support Technician (Tier 2) | 02/2022 - 04/2024"), "bullets": [
    "Tier 2 support: monitoring and maintenance of the local network, Wi-Fi and structured cabling; email, web, FTP and VPN setup; IP telephony, VoIP and videoconferencing.",
    "Creation, change and removal of user access in Cloud and Active Directory environments; software and hardware installation and configuration, guiding users.",
    "Network technical documentation, ticket management and TOTVS ERP support."]},
  "estagio": {"cab": ("Casa Thomas Jefferson | Brasília, Brazil", "IT Intern | 07/2021 - 02/2022"), "bullets": [
    "Customer service, opening and following up tickets with IT vendors, and hardware maintenance."]},
  "formacao": ("Bachelor's Degree in Computer Science", "Centro Universitário Estácio de Brasília | 2018 - 2022"),
  "cursos": [("Power Tuning", "SQL Server Performance Part 1; DBA Day to Day."),
    ("Xperiun", "Power BI Specialist; DAX Master; Data Expert; Data Storytelling and Visualization 2.0."),
    ("GRAN", "Data Analysis and Business Intelligence."),
    ("Other courses", "Essential DAX Language; Power BI Fundamentals; Databases and SQL.")],
 },
}


def gerar(v, saida):
    B = BASE[v.get("idioma", "pt")]
    e = lambda x: x.replace("&", "&amp;")
    story = [Paragraph("Alexsander Ornelas", nome), Paragraph(e(v["titulo"].upper()), titulo), Spacer(1, 6)]
    story += [Paragraph(c, contato) for c in B["contato"]]
    story.append(Paragraph(B["secoes"][0], secao))
    story += [Paragraph(e(p), corpo) for p in v["resumo"]]
    story.append(Paragraph(B["secoes"][1], secao))
    story += [Paragraph(f"<b>{k}:</b> {t}", linha) for k, t in (v.get("competencias") or B["competencias"])]
    story.append(Spacer(1, 6))
    story += [Paragraph(f"<b>{k}:</b> {t}", linha) for k, t in B["extras"]]
    story.append(Paragraph(B["secoes"][2], secao))
    ordem = {"engenheiro": ["ctj", "maxs"], "dba": ["maxs_dba", "ctj"]}.get(v["ordem"], ["maxs", "ctj"])
    for chave in ordem + ["suporte", "estagio"]:
        exp = B[chave]
        bullets = v.get("bullets", {}).get(chave) or exp["bullets"]
        bloco = [Paragraph(exp["cab"][0], cab), Paragraph(exp["cab"][1], cab), Spacer(1, 3)]
        bloco += [Paragraph(e(f"- {b}"), bullet) for b in bullets]
        story.append(KeepTogether(bloco[:4]))
        story += bloco[4:]
        story.append(Spacer(1, 4))
    story.append(Paragraph(B["secoes"][3], secao))
    story.append(Paragraph(f"<b>{B['formacao'][0]}</b>", linha))
    story.append(Paragraph(B["formacao"][1], linha))
    story.append(Paragraph(B["secoes"][4], secao))
    story += [Paragraph(f"<b>{k}:</b> {t}", linha) for k, t in B["cursos"]]
    doc = SimpleDocTemplate(saida, pagesize=A4, leftMargin=48, rightMargin=48, topMargin=36, bottomMargin=40,
                            title="Currículo Alexsander Ornelas", author="Alexsander Ornelas")
    doc.build(story)
    limpar_metadados(saida)


def limpar_metadados(arq):
    """Tira do PDF o nome da biblioteca geradora (Producer/Creator); fica só título e autor."""
    try:
        from pypdf import PdfReader, PdfWriter
        w = PdfWriter(clone_from=PdfReader(arq))
        w.add_metadata({"/Title": "Currículo Alexsander Ornelas", "/Author": "Alexsander Ornelas",
                        "/Producer": "", "/Creator": "", "/Subject": "", "/Keywords": ""})
        with open(arq, "wb") as f:
            w.write(f)
    except Exception as ex:
        print("aviso: metadados não limpos:", ex)


if __name__ == "__main__":
    gerar(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2])
