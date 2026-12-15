"""Regras da busca de vagas do Alexsander (as mesmas que o Claude aplicava à mão).

- Cargo: Analista de Dados, Engenheiro de Dados, BI, DBA / Administrador de Banco de Dados e nomes parecidos.
- Local: Brasil só remoto; Brasília/DF qualquer modelo. Remota que exige morar em outra cidade não entra.
- Nível: Júnior, Pleno ou sem nível no título; sem nível + mais de 5 anos exigidos = fora.
- Vagas exclusivas/afirmativas PcD não entram (o rodada.py também descarta).
"""
import re, unicodedata

CARGO = re.compile(r"(analista|analyst|engenheir[oa]|engineer|desenvolvedor[a]?|developer|consultor[a]?|especialista|administrador[a]?|\bdba\b|database)", re.I)
AREA = re.compile(r"(dados|\bdata\b|\bdba\b|banco de dados|database|sql server|\bsql\b|t-sql|\bbi\b|business intelligence|analytics|power ?bi|intelig[êe]ncia (de )?(neg[óo]cios|mercado|comercial|anal[íi]tica)|informa[çc][õo]es gerenciais|indicadores|insights?|reporting|\betl\b)", re.I)
FORA = re.compile(r"(cientista|scientist|est[áa]gi|intern\b|trainee|aprendiz|machine learning|\bml\b|professor|instrutor|student|custos|backend|\bredes\b|comunica[çc][ãa]o de dados)", re.I)
SENIOR = re.compile(r"(s[eê]nior|\bsr\.?\b|\biii\b|\biv\b|\blead\b|l[ií]der|coordenador|gerente|manager|principal|staff|\bhead\b|expert)", re.I)
ESPEC = re.compile(r"(especialista|specialist)", re.I)
TEM_NIVEL = re.compile(r"(j[uú]nior|\bjr\.?\b|pleno|\bpl\b|\bi\b|\bii\b|mid[- ]?level|\bmid\b|associate)", re.I)
ANOS = re.compile(r"(?:(mais de|m[íi]nimo(?: de)?|pelo menos|at least|minimum(?: of)?|over)\s*)?(\d{1,2})\s*\+?\s*(?:anos?|years?)(?:\s*(?:de|of))?\s*(?:experi[êe]ncia|experience|atua[çc][ãa]o|in |como|as |trabalhando|working)", re.I)
# "residir em São Paulo", "morar na região de Campinas", "presencial em SP" etc. (Brasília/DF não conta)
MORAR = re.compile(r"(residir|morar|resid[eê]ncia|residente|reside|moradia|presencial|h[íi]brido|hybrid|on-?site|based in|located in|deslocamento)[^.\n]{0,60}?\b(em|na|no|in|at|regi[ãa]o de|grande)\b\s+([A-ZÀ-Ú][\wÀ-ú]+(?:[ /-][A-ZÀ-Ú][\wÀ-ú]+)*)")
BSB = re.compile(r"bras[ií]lia|distrito federal|\bDF\b|taguatinga|guar[áa]|[áa]guas claras|asa (norte|sul)|lago (norte|sul)|sudoeste|ceil[âa]ndia|samambaia", re.I)
PCD = re.compile(r"exclusiv\w*[^.\n]{0,30}(pc ?d|defici)|(pc ?d|defici)\w*[^.\n]{0,30}exclusiv|afirmativ\w*[^.\n]{0,30}(pc ?d|defici)", re.I)


def anos(texto):
    t = re.sub(r"\s+", " ", texto or "")
    mx = 0
    for m in ANOS.finditer(t):
        n = int(m.group(2)) + (1 if m.group(1) and re.match(r"mais de|over", m.group(1), re.I) else 0)
        if n < 30:
            mx = max(mx, n)
    return mx


def cargo_ok(titulo, desc=""):
    """Título de dados/BI, sem senioridade alta; sem nível no título => no máximo 5 anos exigidos."""
    t = titulo or ""
    if not (CARGO.search(t) and AREA.search(t)) or FORA.search(t) or SENIOR.search(t):
        return False
    if ESPEC.search(t) and not re.search(r"(j[uú]nior|\bjr\.?\b|pleno|\bpl\b|mid[- ]?level|\bmid\b)", t, re.I):
        return False   # "Especialista" sem nível pleno/júnior no título = sênior
    if not TEM_NIVEL.search(t) and anos(desc) > 5:
        return False
    return True


UF = r"\b(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)\b"


def titulo_fora_de_bsb(titulo):
    """Título que já diz presencial/híbrido ou cidade/UF fora do DF (ex.: 'Presencial em Taboão da Serra-SP', 'Maracanaú/CE')."""
    t = titulo or ""
    ufs = [u for u in re.findall(r"[/\-–(]\s*" + UF, t)]
    if ufs and not all(u == "DF" for u in ufs):
        return True
    if re.search(r"presencial|h[íi]brido|hybrid|on-?site", t, re.I) and not BSB.search(t):
        return True
    return False


def exige_outra_cidade(desc):
    """Para vaga remota no Brasil: descarta se a descrição pede morar/ir presencialmente a outra cidade."""
    for m in MORAR.finditer(desc or ""):
        lugar = m.group(3)
        if not BSB.search(lugar) and not re.match(r"(Brasil|Brazil|qualquer|todo|LATAM|Am[ée]rica)", lugar, re.I):
            return lugar
    return None


def eh_pcd(texto):
    return bool(PCD.search(texto or ""))


DBA = re.compile(r"\bdba\b|administrador[a]? (de )?(banco|base)s? de dados|administrador[a]? de dados|banco de dados|database|sql server|(desenvolvedor[a]?|developer|analista|especialista)\s+(de\s+|em\s+)?(t-?)?sql\b", re.I)


def tipo(titulo):
    t = titulo or ""
    if DBA.search(t):
        return "dba"
    return "engenheiro" if re.search(r"engenh|engineer", t, re.I) else "analista"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def limpa_html(h):
    h = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", h or "", flags=re.I)
    h = re.sub(r"<li[^>]*>", "- ", h, flags=re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    for a, b in (("&amp;", "&"), ("&#39;", "'"), ("&quot;", '"'), ("&nbsp;", " "), ("&lt;", "<"), ("&gt;", ">")):
        h = h.replace(a, b)
    h = re.sub(r"[ \t]+", " ", h)
    return re.sub(r"\n\s*\n+", "\n", h).strip()
