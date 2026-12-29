"""Clasificación de textos de vacantes: Colombia, modalidad, área, nivel, idioma y habilidades."""

from __future__ import annotations

import html
import re
import unicodedata


def sin_tildes(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "")
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def html_a_texto(h: str | None) -> str:
    """Convierte HTML (también el HTML escapado de Greenhouse) en texto plano con saltos de línea."""
    if not h:
        return ""
    t = html.unescape(h)
    if "&lt;" in t or "&gt;" in t:
        t = html.unescape(t)
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/tr)\s*/?>", "\n", t)
    t = re.sub(r"(?i)<\s*li[^>]*>", "\n- ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ")
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\s*\n\s*", "\n", t)
    t = re.sub(r"\n{2,}", "\n", t)
    return t.strip()


# --- Colombia -------------------------------------------------------------

CIUDADES = {
    "bogota": "Bogotá", "medellin": "Medellín", "cali": "Cali", "barranquilla": "Barranquilla",
    "cartagena": "Cartagena", "bucaramanga": "Bucaramanga", "pereira": "Pereira", "manizales": "Manizales",
    "cucuta": "Cúcuta", "santa marta": "Santa Marta", "ibague": "Ibagué", "neiva": "Neiva", "armenia": "Armenia",
    "villavicencio": "Villavicencio", "pasto": "Pasto", "monteria": "Montería", "envigado": "Envigado",
    "rionegro": "Rionegro", "chia": "Chía", "sabaneta": "Sabaneta", "popayan": "Popayán", "tunja": "Tunja",
}
_ALIAS_CIUDAD = {"bogota d.c": "bogota", "bogota dc": "bogota", "santafe de bogota": "bogota", "medallo": "medellin"}

_RE_COLOMBIA = re.compile(r"\bcolombia\b|\bcol\b(?!lab)|,\s*co\s*$|\(co\)")
_RE_LATAM = re.compile(
    r"\blatam\b|\blatin ?america\b|\blatinoamerica\b|\bamerica latina\b|\bsouth america\b|\bsudamerica\b"
    r"|\bsuramerica\b|\bamericas\b|\bnearshore\b|\blac\b|\bandean\b|\bregion andina\b"
)


def ciudades_en(texto: str) -> list[str]:
    """Ciudades colombianas que aparecen en el texto, en el orden en que aparecen."""
    t = sin_tildes(texto)
    for a, b in _ALIAS_CIUDAD.items():
        t = t.replace(a, b)
    vistas: list[tuple[int, str]] = []
    for clave, nombre in CIUDADES.items():
        m = re.search(r"\b" + re.escape(clave) + r"\b", t)
        if not m:
            continue
        if clave == "armenia" and "colombia" not in t and "quindio" not in t:
            continue  # Armenia también es un país
        if clave == "cali" and re.search(r"\bcalifornia\b", t) and "colombia" not in t:
            continue
        vistas.append((m.start(), nombre))
    return [n for _, n in sorted(vistas)]


def normalizar_ciudad(c: str) -> str | None:
    t = sin_tildes(c).strip()
    t = _ALIAS_CIUDAD.get(t, t)
    if t in CIUDADES:
        return CIUDADES[t]
    if t in ("remoto", "remote", "remota"):
        return "remoto"
    return None


_OTROS_PAISES = (r"argentina|brasil|brazil|chile|mexico|peru|uruguay|paraguay|ecuador|bolivia|venezuela|costa rica|panama|guatemala"
                 r"|el salvador|honduras|nicaragua|dominican|puerto rico|turkey|turkiye|india|philippines|filipinas|spain|espana"
                 r"|portugal|poland|polonia|romania|ukraine|germany|alemania|united states|usa|us|canada|uk|united kingdom")
_RE_PAIS_EN_TITULO = re.compile(r"[(\[\-–—|,]\s*(" + _OTROS_PAISES + r")\b")


def titulo_es_de_otro_pais(titulo: str) -> bool:
    """'Software Engineer II (Chile)' es para Chile aunque la empresa liste su oficina de Bogotá."""
    t = sin_tildes(titulo)
    return bool(_RE_PAIS_EN_TITULO.search(t)) and not re.search(r"colombia|bogota|medellin|latam|latin|americas", t)


def relevancia_colombia(ubicaciones: list[str], pais_codigos: list[str] | None = None, titulo: str = "") -> tuple[str | None, list[str]]:
    """Devuelve ('colombia' | 'latam_remoto' | None, ciudades). Colombia gana sobre LATAM."""
    if titulo and titulo_es_de_otro_pais(titulo):
        return None, []
    texto = " ; ".join(u for u in ubicaciones if u)
    ciudades = ciudades_en(texto)
    t = sin_tildes(texto)
    codigos = {(c or "").upper() for c in (pais_codigos or [])}
    if ciudades or _RE_COLOMBIA.search(t) or "CO" in codigos or "COL" in codigos:
        return "colombia", ciudades
    if _RE_LATAM.search(t) or _RE_LATAM.search(sin_tildes(titulo)):
        return "latam_remoto", []
    return None, []


# --- Modalidad --------------------------------------------------------------

def modalidad_de(campo: str | None, textos: list[str]) -> str:
    c = sin_tildes(campo or "")
    if c in ("remote", "remoto"):
        return "remoto"
    if c in ("hybrid", "hibrido"):
        return "hibrido"
    if c in ("onsite", "on-site", "in office", "inoffice", "presencial", "on site"):
        return "presencial"
    t = sin_tildes(" ".join(x for x in textos if x))
    if re.search(r"\bhybrid\b|\bhibrid[oa]\b", t):
        return "hibrido"
    if re.search(r"\bremote\b|\bremot[oa]\b|\bteletrabajo\b|\bwork from home\b|\banywhere\b", t):
        return "remoto"
    if re.search(r"\bon-?site\b|\bpresencial\b|\bin-office\b", t):
        return "presencial"
    return "sin_dato"


# --- Área y nivel -------------------------------------------------------------

AREAS = {
    "ia_ml": r"machine learning|\bml\b|\bai\b|\bia\b|artificial intelligence|inteligencia artificial|\bllm|\bnlp\b|computer vision|deep learning|\bmlops\b|applied scientist|research scientist|prompt engineer",
    "datos": r"\bdata\b|\bdatos\b|analytics|analitica|\bbi\b|business intelligence|scientist|cientific|\betl\b|\bdbt\b|warehouse|estadistic|statistic",
    "movil": r"\bios\b|android|mobile|movil|flutter|react native|swift|kotlin",
    "frontend": r"front-?end|\bfront\b|\bui engineer|\breact\b(?! native)|angular|\bvue\b|web developer|desarrollador web",
    "backend": r"back-?end|\bback\b|\bapi\b|\bjava\b|\bgolang\b|\bgo\b developer|\.net|\bc#|\bnode\b|python developer|ruby|\bphp\b|\bscala\b|\belixir\b",
    "fullstack": r"full-?stack|fullstack",
    "devops_sre": r"devops|\bsre\b|site reliability|platform engineer|plataforma|\bcloud\b|infra|kubernetes|\bnetwork engineer|sysadmin|administrador de sistemas",
    "qa": r"\bqa\b|quality assurance|\btest(ing|er)?\b|automation engineer|\bsdet\b|calidad de software|pruebas",
    "seguridad": r"security|seguridad|ciberseguridad|cybersecurity|\bsoc\b|pentest|\bgrc\b|appsec",
    "producto": r"product manager|product owner|\bpm\b|producto|product lead|head of product|product operations|\bgpm\b|\bapm\b",
    "diseno": r"design|disen|\bux\b|\bui\b|researcher|ux research",
    "gestion_tech": r"engineering manager|gerente de ingenieria|head of engineering|vp of engineering|\bcto\b|director of engineering|tech lead|lider tecnico|technical lead|delivery manager|scrum master|agile coach|technical program|architect|arquitect",
    "ingenieria": r"engineer|ingenier|developer|desarrollador|programador|software|\bdev\b|\bsde\b|tech\b|tecnolog",
}
NO_TECH = r"sales|ventas|account executive|\bsdr\b|\bbdr\b|marketing|growth marketer|finance|financ|contad|accountant|legal|abogad|lawyer|recruit|talent|people partner|human resources|recursos humanos|\bhr\b|customer success|customer support|soporte al cliente|servicio al cliente|call center|agente|collections|cobranza|cobros|operations associate|office manager|administrativ|compras|procurement|paralegal|tesorer|treasury|auditor|payroll|nomina|brand|community manager|content|copywriter|chef|cocin|driver|conductor|warehouse associate|bodega|logistic"
_RE_AREAS = {k: re.compile(v) for k, v in AREAS.items()}
_RE_NO_TECH = re.compile(NO_TECH)
AREA_NOMBRES = {
    "ia_ml": "IA y machine learning", "datos": "Datos y analítica", "movil": "Móvil", "frontend": "Frontend",
    "backend": "Backend", "fullstack": "Full stack", "devops_sre": "DevOps, SRE y nube", "qa": "QA y pruebas",
    "seguridad": "Seguridad", "producto": "Producto", "diseno": "Diseño y UX", "gestion_tech": "Liderazgo técnico",
    "ingenieria": "Ingeniería (general)", "no_tech": "No tech",
}

_PRIORIDAD = ["ia_ml", "datos", "seguridad", "devops_sre", "qa", "movil", "fullstack", "frontend", "backend", "gestion_tech", "producto", "diseno", "ingenieria"]


def area_de(titulo: str, departamento: str = "") -> str:
    t = sin_tildes(titulo)
    d = sin_tildes(departamento)
    # "data" en analistas de ventas/finanzas sigue siendo datos; pero "sales engineer" no es tech de producto
    for clave in _PRIORIDAD:
        if _RE_AREAS[clave].search(t):
            if clave in ("ingenieria", "diseno", "producto", "gestion_tech") and _RE_NO_TECH.search(t):
                return "no_tech"
            return clave
    if _RE_NO_TECH.search(t):
        return "no_tech"
    for clave in _PRIORIDAD:
        if _RE_AREAS[clave].search(d) and not _RE_NO_TECH.search(d):
            return clave
    return "no_tech"


NIVELES = ["practicante", "junior", "semi_senior", "senior", "lider", "gerencia"]
_RE_NIVEL = [
    ("practicante", r"\bintern(ship)?\b|practicante|pasant|aprendiz|trainee|\bpracticas?\b"),
    ("gerencia", r"\bdirector\b|\bdirectora\b|\bhead of\b|\bvp\b|vice ?president|\bchief\b|\bcto\b|\bgerente\b|\bmanager\b(?!.*(account|success))|\bjefe\b"),
    ("lider", r"\bstaff\b|\bprincipal\b|\blead\b|\blider\b|\barchitect\b|\barquitect"),
    ("senior", r"\bsenior\b|\bsr\.?\b|\bssr\b(?!.)|\biii\b|\biv\b"),
    ("semi_senior", r"semi ?-?senior|\bssr\b|\bmid\b|mid-level|\bii\b|\bintermedi"),
    ("junior", r"\bjunior\b|\bjr\.?\b|entry|\bi\b$|recien egresad|graduate"),
]


def nivel_de(titulo: str) -> str | None:
    t = sin_tildes(titulo)
    for n, patron in _RE_NIVEL:
        if re.search(patron, t):
            if n == "senior" and re.search(r"semi ?-?senior", t):
                return "semi_senior"
            return n
    return None


# --- Idioma e inglés ------------------------------------------------------

_PALABRAS_ES = set("de la el que en los las para con una por del experiencia conocimientos requisitos buscamos ofrecemos".split())
_PALABRAS_EN = set("the and to of in for with you we our experience requirements about will are".split())


def idioma_de(texto: str) -> str:
    palabras = re.findall(r"[a-záéíóúñ]+", (texto or "").lower()[:4000])
    es = sum(p in _PALABRAS_ES for p in palabras)
    en = sum(p in _PALABRAS_EN for p in palabras)
    if not palabras or es == en:
        return "sin_dato"
    return "es" if es > en else "en"


_RE_INGLES = re.compile(r"\benglish\b|\bingles\b|\bb2\b|\bc1\b|\bc2\b|\bbilingual\b|\bbilingue\b|\bfluent\b")


def pide_ingles(texto: str, idioma: str) -> bool:
    return idioma == "en" or bool(_RE_INGLES.search(sin_tildes(texto)))


# --- Habilidades -------------------------------------------------------------

HABILIDADES: dict[str, list[str]] = {
    "Python": ["python"], "SQL": ["sql"], "Java": ["java(?!script)"], "JavaScript": ["javascript", r"\bjs\b"],
    "TypeScript": ["typescript", r"\bts\b"], "Go": ["golang", r"\bgo\b(?= ?(developer|engineer|lang|,|/|\)))"],
    "Kotlin": ["kotlin"], "Swift": ["swift"], "C#": [r"c#", r"\.net"], "PHP": [r"\bphp\b"], "Ruby": [r"\bruby\b", "rails"],
    "Scala": [r"\bscala\b"], "Rust": [r"\brust\b"], "C++": [r"c\+\+"], "Elixir": ["elixir"],
    "React": [r"\breact\b(?! native)", "react.js", "reactjs"], "React Native": ["react native"], "Angular": ["angular"],
    "Vue": [r"\bvue"], "Next.js": [r"next\.?js"], "Node.js": [r"node\.?js", r"\bnode\b"], "Flutter": ["flutter"],
    "Django": ["django"], "FastAPI": ["fastapi"], "Spring": [r"\bspring\b"],
    "AWS": [r"\baws\b", "amazon web services"], "GCP": [r"\bgcp\b", "google cloud"], "Azure": ["azure"],
    "Docker": ["docker"], "Kubernetes": ["kubernetes", r"\bk8s\b"], "Terraform": ["terraform"], "CI/CD": [r"ci/cd", r"\bci\b", "github actions", "jenkins"],
    "Linux": ["linux"], "Git": [r"\bgit\b", "github", "gitlab"],
    "PostgreSQL": ["postgres"], "MySQL": ["mysql"], "MongoDB": ["mongo"], "Redis": ["redis"], "Kafka": ["kafka"],
    "GraphQL": ["graphql"], "Microservicios": ["microservic"],
    "Spark": ["spark", "pyspark"], "Airflow": ["airflow"], "dbt": [r"\bdbt\b"], "Snowflake": ["snowflake"],
    "Databricks": ["databricks"], "BigQuery": ["bigquery"], "Redshift": ["redshift"], "Tableau": ["tableau"],
    "Power BI": ["power ?bi"], "Looker": ["looker"], "Excel": [r"\bexcel\b"], "Pandas": ["pandas"],
    "PyTorch": ["pytorch"], "TensorFlow": ["tensorflow"], "scikit-learn": ["scikit", "sklearn"],
    "LLMs": [r"\bllms?\b", "large language model", "genai", "generative ai", "ia generativa", "openai", "anthropic", "claude", r"\bgpt"],
    "RAG": [r"\brag\b", "retrieval"], "LangChain": ["langchain", "langgraph"], "MLOps": ["mlops", "mlflow", "sagemaker", "vertex"],
    "Estadística": ["statistic", "estadistic"], "A/B testing": [r"a/b", "experimentation", "experimentacion"],
    "Figma": ["figma"], "Scrum/Agile": ["scrum", "agile", "agil"], "Selenium/Cypress": ["selenium", "cypress", "playwright"],
    "Inglés": [r"\benglish\b", r"\bingles\b"],
}
_RE_HAB = {k: re.compile("|".join(v)) for k, v in HABILIDADES.items()}
_ALIAS_HAB = {sin_tildes(k): k for k in HABILIDADES}
_ALIAS_HAB.update({
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "js": "JavaScript", "ts": "TypeScript", "node": "Node.js", "nodejs": "Node.js",
    "golang": "Go", "k8s": "Kubernetes", "gcp": "GCP", "google cloud": "GCP", "powerbi": "Power BI", "sklearn": "scikit-learn",
    "llm": "LLMs", "genai": "LLMs", "ia generativa": "LLMs", "gpt": "LLMs", "openai": "LLMs", "langgraph": "LangChain",
    ".net": "C#", "dotnet": "C#", "english": "Inglés", "ingles": "Inglés", "react.js": "React", "reactjs": "React", "nextjs": "Next.js",
    "scrum": "Scrum/Agile", "agile": "Scrum/Agile", "machine learning": "scikit-learn", "pyspark": "Spark", "statistics": "Estadística",
    "estadistica": "Estadística", "cypress": "Selenium/Cypress", "selenium": "Selenium/Cypress", "playwright": "Selenium/Cypress",
    "mongo": "MongoDB", "github actions": "CI/CD", "ci/cd": "CI/CD", "docker compose": "Docker", "mlflow": "MLOps",
})


def habilidades_en(texto: str) -> list[str]:
    t = sin_tildes(texto)
    return [k for k, r in _RE_HAB.items() if r.search(t)]


def normalizar_habilidad(h: str) -> str:
    t = sin_tildes(h).strip()
    if t in _ALIAS_HAB:
        return _ALIAS_HAB[t]
    for k, r in _RE_HAB.items():
        if r.fullmatch(t) or r.search(t) and len(t) <= len(k) + 6:
            return k
    return h.strip()


# --- Requisitos ------------------------------------------------------------

_RE_REQ = re.compile(
    r"\d\+? ?(years?|anos|años)|experience|experiencia|required|requerid|must|indispensable|deber[aá]s|"
    r"requirements|requisitos|qualifications|you have|tienes|looking for|buscamos|degree|titulo|profesional en|knowledge of|conocimiento"
)


def requisitos_de(texto: str, maximo: int = 14) -> list[str]:
    """Saca las viñetas que parecen requisitos (años de experiencia, 'required', 'requisitos'…)."""
    lineas = [l.strip(" -•*·\t") for l in (texto or "").split("\n")]
    salida: list[str] = []
    en_seccion = False
    for l in lineas:
        if not l:
            continue
        s = sin_tildes(l)
        if len(l) < 70 and re.search(r"requirement|requisito|qualif|what you.?ll need|what we.?re looking|lo que buscamos|perfil|you have|must have|nice to have|deseable|bonus", s):
            en_seccion = True
            continue
        if len(l) < 60 and l.endswith(":") and en_seccion:
            en_seccion = bool(re.search(r"nice|deseable|bonus|plus", s))
            continue
        if 15 <= len(l) <= 300 and (en_seccion or _RE_REQ.search(s)):
            salida.append(l)
        if len(salida) >= maximo:
            break
    return salida


_RE_ANOS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|anos|años)")


def anos_experiencia(texto: str) -> int | None:
    t = sin_tildes(texto)
    vals = [int(m.group(1)) for m in _RE_ANOS.finditer(t) if 0 < int(m.group(1)) <= 20]
    return min(vals) if vals else None


_RE_CONTRATISTA = re.compile(r"contractor|independent contract|contratista|prestacion de servicios|\b1099\b|freelance")


def es_contratista(texto: str) -> bool:
    return bool(_RE_CONTRATISTA.search(sin_tildes(texto)))


# --- Salario en el texto --------------------------------------------------------

_NUM = r"\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?\s?[kKmM]\b|\d{4,}"
_RE_SALARIO = re.compile(
    r"(?P<a>(?:US\$|USD|COP|\$)\s?(?:" + _NUM + r"))\s*(?:-|–|—|to|a|hasta)\s*(?P<b>(?:US\$|USD|COP|\$)?\s?(?:" + _NUM + r"))"
    r"(?P<resto>[^\n.;]{0,40})", re.IGNORECASE)


def salario_en_texto(texto: str) -> str | None:
    """Busca un rango salarial explícito ('$5,000 - $9,500 USD per month'). Exige moneda y, si es '$', un periodo o moneda cerca."""
    for m in _RE_SALARIO.finditer(texto or ""):
        bruto = m.group(0)
        resto = sin_tildes(m.group("resto"))
        cerca = sin_tildes(texto[max(0, m.start() - 80): m.start()])
        if not re.search(r"usd|cop|month|mes|year|ano|anual|annual|hour|hora|salary|salario|compensation|compensacion|pay|sueldo|rango|range", resto + " " + cerca):
            continue
        return " ".join(bruto.split()).rstrip(" ,(")[:90]
    return None
