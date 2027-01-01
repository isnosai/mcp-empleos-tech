"""Clasificación de textos de vacantes: Colombia, modalidad, área, nivel, idioma y habilidades."""

from __future__ import annotations

import html
import re
import unicodedata


class _SinMarcas(dict):
    """Tabla para str.translate que quita las marcas combinantes; se llena con cada carácter nuevo que aparece."""

    def __missing__(self, cp: int) -> int | None:
        r = None if unicodedata.combining(chr(cp)) else cp
        self[cp] = r
        return r


_SIN_MARCAS = _SinMarcas()


def sin_tildes(t: str) -> str:
    # Corre en cada búsqueda sobre títulos y descripciones: el camino ASCII y translate son ~10x más rápidos que un join por carácter.
    t = t or ""
    if t.isascii():
        return t.lower()
    return unicodedata.normalize("NFKD", t).translate(_SIN_MARCAS).lower()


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
_ALIAS_CIUDAD = {"bogota d.c": "bogota", "bogota dc": "bogota", "bogota d c": "bogota", "santafe de bogota": "bogota", "medallo": "medellin"}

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
        if clave == "cartagena" and re.search(r"spain|espana|murcia", t) and "colombia" not in t:
            continue
        vistas.append((m.start(), nombre))
    return [n for _, n in sorted(vistas)]


def normalizar_ciudad(c: str) -> str | None:
    t = sin_tildes(c).strip()
    t = _ALIAS_CIUDAD.get(t, t)
    if t not in CIUDADES:  # 'Bogotá, D.C.', 'Medellín.', 'Bogotá DC'
        t = " ".join(re.sub(r"[^a-z ]+", " ", t.replace(".", "")).split())
        t = _ALIAS_CIUDAD.get(t, t)
    if t in CIUDADES:
        return CIUDADES[t]
    if t in ("remoto", "remote", "remota"):
        return "remoto"
    return None


_OTROS_PAISES = (r"argentina|brasil|brazil|chile|mexico|peru|uruguay|paraguay|ecuador|bolivia|venezuela|costa rica|panama|guatemala"
                 r"|el salvador|honduras|nicaragua|dominican|puerto rico|turkey|turkiye|india|philippines|filipinas|spain|espana"
                 r"|portugal|poland|polonia|romania|ukraine|germany|alemania|united states|usa|us(?=\s*(?:\)|\]|$))|canada|uk|united kingdom")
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
    ciudades = ciudades_en(texto + " ; " + (titulo or ""))
    t = sin_tildes(texto)
    codigos = {(c or "").upper() for c in (pais_codigos or [])}
    if ciudades or _RE_COLOMBIA.search(t) or "CO" in codigos or "COL" in codigos:
        return "colombia", ciudades
    if _RE_LATAM.search(t):
        return "latam_remoto", []
    ubic_vaga = not t.strip() or re.fullmatch(r"[\s;,()/-]*(remote|remoto|anywhere|global|worldwide)?[\s;,()/-]*", t) is not None
    if ubic_vaga and _RE_LATAM.search(sin_tildes(titulo)):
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
NO_TECH = r"ingenieria industrial|industrial engineer|ingenieria civil|civil engineer|mecanic|quimic|customer support|sales|ventas|account executive|\bsdr\b|\bbdr\b|marketing|growth marketer|finance|financ|contad|accountant|legal|abogad|lawyer|recruit|talent|people partner|human resources|recursos humanos|\bhr\b|customer success|customer support|soporte al cliente|servicio al cliente|call center|agente|collections|cobranza|cobros|operations associate|office manager|administrativ|compras|procurement|paralegal|tesorer|treasury|auditor|payroll|nomina|brand|community manager|content|copywriter|chef|cocin|driver|conductor|warehouse associate|bodega|logistic"
_RE_AREAS = {k: re.compile(v) for k, v in AREAS.items()}
_RE_NO_TECH = re.compile(NO_TECH)
AREA_NOMBRES = {
    "ia_ml": "IA y machine learning", "datos": "Datos y analítica", "movil": "Móvil", "frontend": "Frontend",
    "backend": "Backend", "fullstack": "Full stack", "devops_sre": "DevOps, SRE y nube", "qa": "QA y pruebas",
    "seguridad": "Seguridad", "producto": "Producto", "diseno": "Diseño y UX", "gestion_tech": "Liderazgo técnico",
    "ingenieria": "Ingeniería (general)", "no_tech": "No tech",
}

_PRIORIDAD = ["seguridad", "devops_sre", "qa", "ia_ml", "datos", "movil", "fullstack", "frontend", "backend", "gestion_tech", "diseno", "producto", "ingenieria"]
_RE_ROL_TECH = re.compile(r"engineer|ingenier|developer|desarrollador|programador|scientist|cientific|architect|arquitect|devops|\bsre\b|\bqa\b|\bqe\b|sdet|researcher|product manager|product owner|designer|disenador|analyst|analista|\bux\b")
_RE_NO_TECH_FUERTE = re.compile(NO_TECH + r"|\bpeople\b|instructional|learning design|quality assurance \(support|support quality|qa \(support|product marketing|creative director|sales development|controller|accounting|contabil|account manager|customer success|success manager|risk analyst|credit risk")
_RE_ROL_TECH_DURO = re.compile(r"engineer|ingenier|developer|desarrollador|programador|scientist|cientific|architect|arquitect|devops|\bsre\b|sdet|designer|disenador|\bux\b|product manager|product owner|data analyst|analista de datos|bi analyst|product analyst")
_RE_MODA_IA = re.compile(r"\(?\bai[- ](native|augmented|first|powered|enabled|focused)\b\)?")
_RE_IA_FUERTE = re.compile(r"machine learning|\bml\b|mlops|\bllm|\bnlp\b|deep learning|computer vision|inteligencia artificial|artificial intelligence")
AREAS_EXTRA = {
    "datos": r"|\bdata\w*|databricks|snowflake|analytics engineer|product analyst",
    "qa": r"|quality engineer|\bqe\b",
    "devops_sre": r"|reliability engineer|infrastructure|systems administrator|\bit operations\b|\bit support\b|soporte (de )?ti\b",
}
for _k, _v in AREAS_EXTRA.items():
    _RE_AREAS[_k] = re.compile(AREAS[_k] + _v)

_RE_LIMPIA_TITULO = re.compile(r"career opportunities at [^-–|]*[-–|]?\s*\d*\s*|\[job ?-? ?\d+\]\s*|^\d+\.\s*|\s+-\s+op\d+.*$", re.IGNORECASE)


def limpiar_titulo(t: str) -> str:
    """Quita ruido de algunos portales: '204. ', '[Job - 32939]', 'Career Opportunities at Dev.Pro - 01'."""
    limpio = _RE_LIMPIA_TITULO.sub("", t or "").strip(" -–|")
    return " ".join(limpio.split()) or (t or "").strip()


def area_de(titulo: str, departamento: str = "") -> str:
    t = _RE_MODA_IA.sub(" ", sin_tildes(limpiar_titulo(titulo)))
    d = sin_tildes(departamento)
    otra_ingenieria = re.search(r"industrial|civil|mecanic|mechanical|quimic|chemical|ambiental|electrica|electrical", t) and not re.search(r"software|data|datos|sistemas|systems|cloud|devops", t)
    if (_RE_NO_TECH_FUERTE.search(t) and not _RE_ROL_TECH_DURO.search(t)) or otra_ingenieria or re.search(r"sales engineer|pre-?sales|gtm engineer|instructional|learning design(er)?\b|\btrainer\b", t):
        return "no_tech"
    if re.search(r"project manager|program manager|delivery manager|scrum master|gerente de proyect", t):
        return "gestion_tech"
    for clave in _PRIORIDAD:
        if _RE_AREAS[clave].search(t):
            if clave == "ia_ml" and not _RE_IA_FUERTE.search(t) and not re.search(r"engineer|ingenier|developer|desarrollador|scientist|cientific|researcher|architect|arquitect", t):
                continue
            if clave in ("ingenieria", "diseno", "producto", "gestion_tech") and _RE_NO_TECH_FUERTE.search(t) and not _RE_ROL_TECH.search(t):
                return "no_tech"
            return clave
    if re.search(r"designer|disenador", t):
        return "diseno"
    if _RE_NO_TECH_FUERTE.search(t):
        return "no_tech"
    for clave in _PRIORIDAD:
        if clave != "ingenieria" and _RE_AREAS[clave].search(d) and not _RE_NO_TECH_FUERTE.search(d):
            return clave
    return "no_tech"


_RE_ABIERTA = re.compile(r"open application|talent pool|\breferrals\b|other profiles|general application|aplicacion general|banco de talento|postulacion espontanea")


def es_convocatoria_abierta(titulo: str) -> bool:
    return bool(_RE_ABIERTA.search(sin_tildes(titulo)))


NIVELES = ["practicante", "junior", "semi_senior", "senior", "lider", "gerencia"]
_RE_NIVEL = [
    ("practicante", r"\bintern(ship)?\b|practicante|pasant|aprendiz|trainee|\bpracticas?\b"),
    ("gerencia", r"\bdirector\b|\bdirectora\b|\bhead of\b|\bvp\b|vice ?president|\bchief\b|\bcto\b|\bgerente\b|(?<!product )(?<!project )(?<!program )(?<!account )(?<!success )(?<!media )(?<!partner )\bmanager\b|\bjefe\b"),
    ("lider", r"\bstaff\b|\bprincipal\b|\blead\b(?! generation)|\blider\b|\barchitect\b|\barquitect"),
    ("senior", r"\bsenior\b|\bsr\.?(?=\s|$)|\biii\b|\biv\b|\bic[34]\b"),
    ("semi_senior", r"semi ?-?senior|\bssr\b|\bmid\b|mid-level|\bmiddle\b|\bii\b|\bic2\b|\bintermedi"),
    ("junior", r"\bjunior\b|\bjr\.?(?=\s|$)|entry|\bi\b(?=\s*($|[(\[|,–-]))|\bic1\b|recien egresad|graduate"),
]


def nivel_por_anos(anos: int | None) -> str | None:
    if anos is None:
        return None
    return "junior" if anos <= 1 else "semi_senior" if anos <= 4 else "senior"


def niveles_en_titulo(titulo: str) -> set[str]:
    """Todos los niveles que nombra el título: 'Junior/Semi-Senior Back-End' → {junior, semi_senior}."""
    t = sin_tildes(limpiar_titulo(titulo))
    salida = {n for n, patron in _RE_NIVEL if re.search(patron, t)}
    if "senior" in salida and re.search(r"semi ?-?senior", t) and not re.search(r"(?<!semi)(?<!semi-)(?<!semi )\bsenior\b", t):
        salida.discard("senior")
    return salida


def nivel_de(titulo: str) -> str | None:
    t = sin_tildes(limpiar_titulo(titulo))
    varios = niveles_en_titulo(titulo)
    if {"junior", "semi_senior"} <= varios and not varios & {"senior", "lider", "gerencia"}:
        return "junior"  # 'Junior/Semi-Senior' abre la puerta a juniors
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
    "TypeScript": ["typescript", r"\bts\b"], "Go": ["golang", r"\bgo\b(?= ?(developer|engineer|lang|\)))"],
    "Kotlin": ["kotlin"], "Swift": [r"(?<!ach, )(?<!ach )(?<!wire )(?<!sepa, )(?<!sepa )\bswift(ui)?\b(?!\s*(transfers?|wires?|network|payments?|codes?|messag|/|,\s*(ach|sepa)|and\s*(ach|sepa)|or\s*(ach|sepa)))"], "C#": [r"c#", r"\.net"], "PHP": [r"\bphp\b"], "Ruby": [r"\bruby\b", "ruby on rails"],
    "Scala": [r"\bscala\b"], "Rust": [r"\brust\b"], "C++": [r"c\+\+"], "Elixir": ["elixir"],
    "React": [r"\breact\b(?! native| to\b| quickly)", "react.js", "reactjs"], "React Native": ["react native"], "Angular": ["angular"],
    "Vue": [r"\bvue"], "Next.js": [r"next\.?js"], "Node.js": [r"node\.?js", r"\bnode\b"], "Flutter": ["flutter"],
    "Django": ["django"], "FastAPI": ["fastapi"], "Spring": [r"\bspring\b"],
    "AWS": [r"\baws\b", "amazon web services"], "GCP": [r"\bgcp\b", "google cloud"], "Azure": ["azure"],
    "Docker": ["docker"], "Kubernetes": ["kubernetes", r"\bk8s\b"], "Terraform": ["terraform"], "CI/CD": [r"ci/cd", r"ci ?/ ?cd", "github actions", "jenkins", "gitlab ci", "circleci", "continuous integration", "integracion continua"],
    "Linux": ["linux"], "Git": [r"\bgit\b", "github", "gitlab"],
    "PostgreSQL": ["postgres"], "MySQL": ["mysql"], "MongoDB": ["mongo"], "Redis": ["redis"], "Kafka": ["kafka"],
    "GraphQL": ["graphql"], "Microservicios": ["microservic"],
    "Spark": ["spark", "pyspark"], "Airflow": ["airflow"], "dbt": [r"\bdbt\b"], "Snowflake": ["snowflake"],
    "Databricks": ["databricks"], "BigQuery": ["bigquery"], "Redshift": ["redshift"], "Tableau": ["tableau"],
    "Power BI": ["power ?bi"], "Looker": ["looker"], "Excel": [r"\bexcel\b(?! in\b| at\b)"], "Pandas": ["pandas"],
    "PyTorch": ["pytorch"], "TensorFlow": ["tensorflow"], "scikit-learn": ["scikit", "sklearn"],
    "LLMs": [r"\bllms?\b", "large language model", "genai", "generative ai", "ia generativa", "openai", r"\banthropic\b", r"\bclaude\b", r"\bgpt"],
    "RAG": [r"\brag\b", r"retrieval[- ]augmented"], "LangChain": ["langchain", "langgraph"], "MLOps": ["mlops", "mlflow", "sagemaker", "vertex"],
    "Machine learning": ["machine learning", "aprendizaje automatico", r"\bml\b"], "Estadística": ["statistic", "estadistic"], "A/B testing": [r"a/b", "experimentation", "experimentacion"],
    "Figma": ["figma"], "Scrum/Agile": ["scrum", r"\bagile\b", r"\bagil(?:e|idad|es)?\b"], "Selenium/Cypress": ["selenium", "cypress", "playwright"],
    "Inglés": [r"\benglish\b", r"\bingles\b"],
}
_RE_HAB = {k: re.compile("|".join(v)) for k, v in HABILIDADES.items()}
_ALIAS_HAB = {sin_tildes(k): k for k in HABILIDADES}
_ALIAS_HAB.update({
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "js": "JavaScript", "ts": "TypeScript", "node": "Node.js", "nodejs": "Node.js",
    "golang": "Go", "k8s": "Kubernetes", "gcp": "GCP", "google cloud": "GCP", "powerbi": "Power BI", "sklearn": "scikit-learn",
    "llm": "LLMs", "genai": "LLMs", "ia generativa": "LLMs", "gpt": "LLMs", "openai": "LLMs", "langgraph": "LangChain",
    ".net": "C#", "dotnet": "C#", "english": "Inglés", "ingles": "Inglés", "react.js": "React", "reactjs": "React", "nextjs": "Next.js",
    "scrum": "Scrum/Agile", "agile": "Scrum/Agile", "pyspark": "Spark", "statistics": "Estadística",
    "estadistica": "Estadística", "ml": "Machine learning", "cypress": "Selenium/Cypress", "selenium": "Selenium/Cypress", "playwright": "Selenium/Cypress",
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
        if re.search(r"\$|usd|\bcop\b|salary|salario|compensation", s):
            continue
        if 15 <= len(l) <= 300 and (en_seccion or _RE_REQ.search(s)):
            salida.append(l)
        if len(salida) >= maximo:
            break
    return salida


_RE_ANOS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|anos|años)")


def anos_experiencia(texto: str) -> int | None:
    """Años pedidos: el mayor de los que van junto a 'experiencia' ('5+ years of experience'); si ninguno va así, el menor."""
    t = sin_tildes(texto)
    todos, con_exp = [], []
    for m in _RE_ANOS.finditer(t):
        n = int(m.group(1))
        if not 0 < n <= 20:
            continue
        antes, despues = t[max(0, m.start() - 30): m.start()], t[m.end(): m.end() + 50]
        if re.search(r"ideal|prefer|deseable|nice to have|bonus|plus", antes):
            continue  # lo deseable no es el mínimo
        todos.append(n)
        if re.search(r"^\W*(of|de|in|en|with|con)?\W*(\w+\W+){0,4}?(experien|exp\b)", despues) or re.search(r"experien\w*\W+(\w+\W+){0,3}$", antes):
            con_exp.append(n)
    if con_exp:
        return max(con_exp)
    return min(todos) if todos else None


_RE_CONTRATISTA = re.compile(
    r"(as|como) (an? )?(independent )?(contractor|contratista)|contractor (role|position|arrangement|basis|agreement)|"
    r"independent contractor (role|position|agreement)|this is a contract(or)? (role|position)|contrato de prestacion|"
    r"prestacion de servicios|\b1099\b|\bb2b contract")


def es_contratista(texto: str) -> bool:
    return bool(_RE_CONTRATISTA.search(sin_tildes(texto)))


# --- Salario en el texto --------------------------------------------------------

_NUM = r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?|\d+(?:[.,]\d+)?\s?[kKmM]\b|\d{4,}"
_MON = r"(?:US\$|USD|COP|\$)"
_RE_SALARIO = re.compile(r"(?P<a>" + _MON + r"\s?(?:" + _NUM + r"))\s*(?:-|–|—|to|a|hasta)\s*(?P<b>" + _MON + r"?\s?(?:" + _NUM + r"))", re.IGNORECASE)
_RE_SALARIO_SUFIJO = re.compile(r"(?P<a>(?:" + _NUM + r"))\s*(?:-|–|—|to|a|hasta)\s*(?P<b>(?:" + _NUM + r"))\s?(?:USD|COP)\b", re.IGNORECASE)
_RE_SALARIO_UNO = re.compile(r"(?:" + _MON + r"\s?(?:" + _NUM + r")(?:\s?(?:COP|USD))?|(?:" + _NUM + r")\s?(?:COP|USD))", re.IGNORECASE)
_RE_NO_ES_SALARIO = re.compile(r"revenue|funding|raised|bookings|budget|valuation|\barr\b|ventas|facturacion|ingresos|invest|inversion|loan|credito|prestamo|transaction|transacc|gmv|tpv|volume|valor de|users|usuarios|clients|clientes")
_RE_PERIODO = re.compile(r"per month|a month|monthly|/ ?month|al mes|mensual|per year|a year|annual|anual|/ ?year|al ano|per hour|/ ?hour|por hora|hourly")
_RE_PALABRA_SALARIO = re.compile(r"salary|salario|compensation|compensacion|pay range|rango salarial|sueldo|remuneracion|base pay|ofrecemos|we offer|range for this role|gross")


def _periodo(t: str) -> str:
    t = re.sub(r"(annual|anual|yearly|monthly|mensual) bonus|bono (anual|mensual)|bonus (anual|annual)", " ", t)
    m = _RE_PERIODO.search(t[:70])
    if not m:
        return ""
    p = m.group(0)
    if re.search(r"month|mes|mensual", p):
        return "al mes"
    if re.search(r"hour|hora", p):
        return "por hora"
    return "al año"


def _moneda(t: str) -> str:
    if re.search(r"\bcop\b|pesos", t):
        return "COP"
    if re.search(r"usd|us\$|dolar|dollar", t):
        return "USD"
    return ""


def salario_en_texto(texto: str) -> str | None:
    """Busca un salario explícito en la descripción: un rango con moneda, o un monto con COP/USD y la palabra salario cerca.

    Descarta cifras de ingresos, rondas de inversión o préstamos. Devuelve un texto corto como '5,000 - 9,500 USD al mes'.
    """
    texto = texto or ""
    for patron, es_rango in ((_RE_SALARIO, True), (_RE_SALARIO_SUFIJO, True), (_RE_SALARIO_UNO, False)):
        for m in patron.finditer(texto):
            antes = sin_tildes(texto[max(0, m.start() - 120): m.start()])
            despues = sin_tildes(texto[m.end(): m.end() + 120])
            entorno = antes + " " + despues
            if _RE_NO_ES_SALARIO.search(sin_tildes(texto[max(0, m.start() - 60): m.end() + 40])):
                continue
            bruto = " ".join(m.group(0).split())
            if not es_rango and not _RE_PALABRA_SALARIO.search(antes[-90:] + " " + despues[:40]):
                continue
            if es_rango and not (_RE_PALABRA_SALARIO.search(entorno) or _RE_PERIODO.search(despues[:60]) or re.search(r"usd|cop", sin_tildes(bruto) + despues[:12])):
                continue
            if re.search(r"\d\s?[mM]\b", bruto) and "COP" not in (bruto.upper() + despues[:12].upper()) and "cop" not in antes[-30:]:
                continue  # 'M' solo como millones de pesos
            moneda = "" if re.search(r"cop|usd", sin_tildes(bruto)) else _moneda(sin_tildes(bruto) + " " + despues[:40] + " " + antes[-40:])
            periodo = _periodo(despues[:120])
            if not periodo and "COP" in (bruto.upper() + " " + moneda):
                cifras = [float(re.sub(r"[.,]", "", x)) for x in re.findall(r"\d[\d.,]*", bruto) if len(re.sub(r"[.,]", "", x)) >= 6]
                if cifras and max(cifras) <= 60_000_000:
                    periodo = "al mes"  # en Colombia los salarios en pesos se dicen por mes
            return " ".join(x for x in [bruto.replace("US$", "$"), moneda, periodo] if x)
    return None
