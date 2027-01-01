"""Índice en memoria de las vacantes: carga los tableros, filtra, ordena y resume."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from importlib import resources
from pathlib import Path
from typing import Any, Iterable

from .fuentes import ATS_DE_PREFIJO, PARSERS, ErrorFuente, Lector, Vacante, pagina_publica, parse_preguntas, ttl_horas_env
from .textos import _RE_MODA_IA, AREA_NOMBRES, NIVELES, habilidades_en, niveles_en_titulo, normalizar_ciudad, normalizar_habilidad, sin_tildes

HILOS = 6
DIAS_ANTIGUA = 90


def cargar_empresas(extra: str | None = None) -> dict[str, Any]:
    propia = os.environ.get("EMPLEOS_TECH_EMPRESAS")
    datos, avisos = None, []
    if propia:  # reemplaza la lista incluida (pruebas, o una lista propia)
        try:
            datos = json.loads(Path(propia).read_text("utf-8"))
            if not isinstance(datos, dict) or not isinstance(datos.get("empresas"), list):
                raise ValueError("sin lista 'empresas'")
        except (OSError, ValueError) as err:
            avisos.append(f"No pude leer EMPLEOS_TECH_EMPRESAS ({type(err).__name__}); uso la lista incluida.")
            datos = None
    if datos is None:
        datos = json.loads(resources.files("empleos_tech.data").joinpath("empresas.json").read_text("utf-8"))
    validas = [e for e in datos["empresas"] if isinstance(e, dict) and e.get("ats") in PARSERS and isinstance(e.get("slug"), str) and e["slug"]]
    if len(validas) < len(datos["empresas"]):
        avisos.append(f"Ignoré {len(datos['empresas']) - len(validas)} empresas de la lista sin 'ats' o 'slug' válidos.")
    datos["empresas"] = [{**e, "nombre": e["slug"]} if not isinstance(e.get("nombre"), str) else e for e in validas]
    if avisos:
        datos["avisos_config"] = avisos
    ruta = extra or os.environ.get("EMPLEOS_TECH_EMPRESAS_EXTRA")
    if ruta:
        # Un archivo propio roto no debe tumbar el servidor: se ignora y se avisa.
        try:
            adicionales = json.loads(Path(ruta).read_text("utf-8"))
        except (OSError, ValueError) as err:
            datos.setdefault("avisos_config", []).append(
                f"No pude leer EMPLEOS_TECH_EMPRESAS_EXTRA ({type(err).__name__}); sigo solo con la lista incluida.")
            adicionales = []
        vistos = {(e["ats"], e["slug"].lower()) for e in datos["empresas"]}
        lista = adicionales if isinstance(adicionales, list) else (adicionales.get("empresas") if isinstance(adicionales, dict) else None)
        for e in lista if isinstance(lista, list) else []:
            if not isinstance(e, dict) or not isinstance(e.get("slug"), str) or not isinstance(e.get("nombre", ""), str):
                continue
            if e.get("ats") in PARSERS and e.get("slug") and (e["ats"], e["slug"].lower()) not in vistos:
                datos["empresas"].append({"nombre": e.get("nombre", e["slug"]), "ats": e["ats"], "slug": e["slug"],
                                          "ciudades": e.get("ciudades", []), "remoto_latam": bool(e.get("remoto_latam")), "verificada": "agregada por ti"})
                vistos.add((e["ats"], e["slug"].lower()))
    return datos


class FuenteLocal:
    """Lee tableros desde una carpeta (pruebas, demo sin internet). Archivos: <ats>-<slug>.json."""

    def __init__(self, carpeta: Path):
        self.carpeta = Path(carpeta)

    def tablero(self, empresa: dict, usar_cache: bool = True) -> tuple[list[Vacante], str]:
        ruta = self.carpeta / f"{empresa['ats']}-{empresa['slug']}.json"
        if not ruta.exists():
            raise ErrorFuente("no hay datos locales")
        datos = json.loads(ruta.read_text("utf-8"))
        meta = datos.pop("_leido_en", None) if isinstance(datos, dict) else None
        if isinstance(datos, dict) and "_lever" in datos:
            datos = datos["_lever"]
        return PARSERS[empresa["ats"]](empresa, datos), meta or "datos locales"

    def preguntas_greenhouse(self, slug: str, pid: str) -> list[dict]:
        ruta = self.carpeta / f"preguntas-{slug}-{pid}.json"
        if not ruta.exists():
            raise ErrorFuente("no hay preguntas locales")
        return parse_preguntas(json.loads(ruta.read_text("utf-8")))


class FuenteInstantanea:
    """Lee una instantánea ya normalizada (la que genera `empleos-tech-demo exportar`), local o por https.

    Sirve cuando la red no deja llegar a los portales, o para no consultarlos en cada búsqueda.
    """

    REPETIR_S = 60  # una lectura (o un fallo) sirve para todas las empresas de la misma ronda

    def __init__(self, origen: str, lector: Lector | None = None):
        self.origen = origen
        self._lector = lector
        self._datos: dict | None = None
        self._leida_en = 0.0
        self._error: str | None = None
        self._lock = threading.Lock()

    def _cargar(self, recargar: bool = False) -> dict:
        with self._lock:
            reciente = time.time() - self._leida_en < self.REPETIR_S
            if self._error and reciente:
                raise ErrorFuente(self._error)
            if self._datos is not None and (not recargar or reciente):
                return self._datos
            try:
                if self.origen.startswith("https://"):
                    d, _ = (self._lector or Lector()).leer_json(self.origen, usar_cache=not recargar)
                else:
                    d = json.loads(Path(self.origen).read_text("utf-8"))
                if not isinstance(d, dict) or not isinstance(d.get("empresas", {}), dict) or not isinstance(d.get("vacantes", []), list):
                    raise ValueError("no tiene el formato de una instantánea")
            except (ErrorFuente, OSError, ValueError) as err:
                self._leida_en = time.time()
                if self._datos is not None:  # mejor la copia que ya había que nada
                    return self._datos
                self._error = f"no pude leer la instantánea ({err if isinstance(err, ErrorFuente) else type(err).__name__})"
                raise ErrorFuente(self._error) from err
            self._datos, self._error, self._leida_en = d, None, time.time()
            return d

    def tablero(self, empresa: dict, usar_cache: bool = True) -> tuple[list[Vacante], str]:
        d = self._cargar(recargar=not usar_cache)
        st = d.get("empresas", {}).get(f"{empresa['ats']}:{empresa['slug']}")
        if not st:
            raise ErrorFuente("no está en la instantánea")
        if st.get("error"):
            raise ErrorFuente(st["error"])
        campos = set(Vacante.__dataclass_fields__)
        vs = [Vacante(**{k: v for k, v in x.items() if k in campos}) for x in d.get("vacantes", [])
              if x.get("ats") == empresa["ats"] and x.get("empresa_slug") == empresa["slug"]]
        return vs, st.get("leido_en") or d.get("generado", "instantánea")

    def preguntas_greenhouse(self, slug: str, pid: str) -> list[dict]:
        # En modo instantánea no se consulta ningún portal.
        raise ErrorFuente("modo instantánea, sin conexión a los portales")


def exportar(indice: "Indice", max_desc: int = 0) -> dict[str, Any]:
    """Instantánea normalizada. Por defecto sin descripciones: no republica textos de terceros ni nombres de personas."""
    from dataclasses import asdict
    from datetime import datetime, timezone
    vacantes = []
    for v in list(indice.vacantes.values()):
        if not v.relevancia:
            continue
        d = asdict(v)
        d["descripcion"] = v.descripcion[:max_desc] if max_desc else ""
        vacantes.append(d)
    empresas = {f"{e['ats']}:{e['slug']}": indice.estado.get(Indice._clave(e), {}) for e in indice.empresas.values()}
    return {"generado": datetime.now(timezone.utc).isoformat(), "fuente": "portales públicos de empleo de cada empresa",
            "empresas": empresas, "vacantes": sorted(vacantes, key=lambda x: x["id"])}


def exportar_web(indice: "Indice") -> dict[str, Any]:
    """Datos para la página: solo vacantes tech recientes, sin duplicados ni descripciones, más el resumen del mercado."""
    from datetime import datetime, timezone
    elegidas = {Indice._clave(e) for e in indice.empresas.values()}
    cand, _ = indice._candidatas(elegidas, True, True, None, False, None)
    vacantes = []
    for v in sorted(cand, key=lambda x: (x.dias if x.dias is not None else 9999, x.empresa)):
        if v.convocatoria_abierta:
            continue
        r = v.resumen()
        r["ciudades"] = v.ciudades
        r["remoto_latam"] = v.relevancia == "latam_remoto"
        r["fecha"] = (v.publicada or "")[:10] or None
        vacantes.append(r)
    m = indice.mercado()
    return {"generado": datetime.now(timezone.utc).isoformat(), "empresas": len(indice.empresas),
            "empresas_con_vacantes": len({v["empresa"] for v in vacantes}), "mercado": m, "vacantes": vacantes}


def fuente_por_defecto():
    local = os.environ.get("EMPLEOS_TECH_DATOS_LOCALES")
    if local:
        return FuenteLocal(Path(local))
    inst = os.environ.get("EMPLEOS_TECH_INSTANTANEA")
    if inst:
        return FuenteInstantanea(inst)
    return Lector()


def _coincide(texto: str, termino: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(termino) + r"(?![a-z0-9])", texto) is not None


# Palabras que no sirven para buscar y traducciones al inglés de los títulos (casi todos están en inglés).
STOPWORDS = set("de del la las el los en y o para con por un una a al que como trabajo trabajos empleo empleos vacante vacantes cargo "
                "puesto puestos oferta ofertas oportunidad oportunidades busco buscando quiero me mi mis soy tengo alguien sabe saber se "
                "sepa pague paguen paga pagan pago nivel anos ano experiencia empresa empresas bueno buena algo "
                "of the and or for with in at to job jobs role roles position positions opening openings colombia looking want "
                "someone who knows pays paying dollars informatica".split())
MONEDA_USD = {"dolares", "dolar", "usd", "dollars"}
PALABRAS_SALARIO = {"salario", "sueldo", "salary", "pay", "salarios"}
# Palabras de nivel: filtran por el nivel de la vacante en vez de buscarse en el título.
NIVEL_DE_PALABRA = {"senior": "senior", "sr": "senior", "semisenior": "semi_senior", "semi-senior": "semi_senior", "ssr": "semi_senior",
                    "mid": "semi_senior", "middle": "semi_senior", "junior": "junior", "jr": "junior", "entry": "junior",
                    "trainee": "practicante", "intern": "practicante", "internship": "practicante", "practicante": "practicante",
                    "practicas": "practicante", "pasante": "practicante", "pasantia": "practicante", "lead": "lider",
                    "lider": "lider", "staff": "lider", "principal": "lider"}
# Frases que se leen como un solo término antes de partir la consulta.
FRASES = [("sin experiencia", " junior "), ("machine learning", " ml "), ("aprendizaje automatico", " ml "),
          ("inteligencia artificial", " ia "), ("artificial intelligence", " ai "), ("ciencia de datos", " datascience "),
          ("data science", " datascience "), ("semi senior", " semisenior "), ("react native", " reactnative "),
          ("full stack", " fullstack "), ("node js", " node.js "),
          ("lider tecnico", " techlead "), ("tech lead", " techlead "), ("technical lead", " techlead "),
          ("seguridad informatica", " ciberseguridad "), ("seguridad de la informacion", " ciberseguridad "),
          ("analista qa", " qa "), ("analista de qa", " qa "), ("analista de pruebas", " qa "), ("pruebas de software", " qa "),
          ("ingeniero de pruebas", " qa "), ("quality assurance", " qa "), ("analista de datos", " dataanalyst "),
          ("data analyst", " dataanalyst "), ("product manager", " productmanager "), ("gerente de producto", " productmanager ")]
# Términos que cualquier vacante de ingeniería cumple ("ingeniero de software" = backend, frontend, móvil…).
GENERICOS = {"software": {"backend", "frontend", "fullstack", "movil", "ingenieria", "devops_sre", "qa", "gestion_tech"}}
# Términos que solo cuentan en el título, el departamento o el área (no en las habilidades, que las empresas copian en todas sus vacantes).
SOLO_TITULO = {"ia", "ai", "ux", "ui"}
PALABRAS_MODALIDAD = {"remoto": "remoto", "remota": "remoto", "remote": "remoto", "teletrabajo": "remoto",
                      "hibrido": "hibrido", "hibrida": "hibrido", "hybrid": "hibrido", "presencial": "presencial", "onsite": "presencial"}
SINONIMOS = {
    "ingeniero": ["engineer", "ingeniero", "ingeniera"], "ingeniera": ["engineer", "ingeniera", "ingeniero"],
    "desarrollador": ["developer", "engineer", "desarrollador", "desarrolladora"], "desarrolladora": ["developer", "engineer", "desarrolladora"],
    "programador": ["developer", "engineer", "programador"], "datos": ["data", "datos"], "cientifico": ["scientist", "cientifico"],
    "cientifica": ["scientist", "cientifica"], "analista": ["analyst", "analista"], "disenador": ["designer", "disenador"],
    "disenadora": ["designer", "disenadora"], "arquitecto": ["architect", "arquitecto"], "seguridad": ["security", "seguridad"],
    "producto": ["product", "producto"], "gerente": ["manager", "gerente", "head"], "lider": ["lead", "lider", "head"],
    "pruebas": ["qa", "test", "quality", "pruebas"], "calidad": ["qa", "quality", "calidad"], "nube": ["cloud", "nube"],
    "aprendizaje": ["learning"], "automatico": ["machine"], "inteligencia": ["ai", "intelligence"], "artificial": ["ai", "artificial"],
    "ia": ["ai", "ia", "ml", "llm", "machine learning", "genai"], "ai": ["ai", "ia", "ml", "llm", "machine learning", "genai"],
    "ml": ["ml", "machine learning", "ai", "mlops"], "datascience": ["data scientist", "data science", "cientifico de datos", "ciencia de datos"],
    "movil": ["mobile", "ios", "android", "movil", "flutter"], "mobile": ["mobile", "ios", "android", "movil", "flutter"],
    "reactnative": ["react native"], "ingenieria": ["engineering", "ingenieria", "engineer", "ingeniero"],
    "engineering": ["engineering", "engineer", "ingenieria"], "ciberseguridad": ["security", "cybersecurity", "ciberseguridad", "seguridad"],
    "cybersecurity": ["security", "cybersecurity", "ciberseguridad"], "developer": ["developer", "engineer", "desarrollador"],
    "dev": ["developer", "engineer", "dev"], "soluciones": ["solution", "solutions", "soluciones"],
    "tester": ["qa", "test", "tester", "quality"], "testing": ["qa", "test", "testing", "quality"],
    "techlead": ["tech lead", "technical lead", "lead engineer", "engineering lead", "lider tecnico", "team lead"],
    "dataanalyst": ["data analyst", "analytics", "analista de datos", "bi analyst", "product analyst"],
    "productmanager": ["product manager", "product owner", "gerente de producto"],
    "ux": ["ux", "ui", "product designer", "product design", "design systems", "user experience", "ux research"],
    "ui": ["ui", "ux", "product designer", "design systems", "interface"], "dotnet": [".net", "c#", "dotnet"], ".net": [".net", "c#", "dotnet"], "automatizacion": ["automation", "automatizacion"], "nodejs": ["node.js", "node"],
    "frontend": ["frontend", "front-end", "front"], "backend": ["backend", "back-end", "back"],
    "fullstack": ["fullstack", "full-stack", "full stack"],
}
_RE_SUFIJO_REGION = re.compile(r"\s*[(\[]?\s*[-–|,]?\s*\b(latam|colombia|latin america|remote|remoto|hybrid|hibrido|bogota|medellin)\b\s*[)\]]?\s*", re.I)


def _titulo_base(t: str) -> str:
    """'Software Engineer II (Colombia)' y 'Software Engineer II (LATAM)' son la misma vacante publicada dos veces."""
    base = _RE_SUFIJO_REGION.sub(" ", sin_tildes(t))
    return re.sub(r"[^a-z0-9+#]+", " ", base).strip()


AREA_DE_PALABRA = {
    "backend": "backend", "back": "backend", "frontend": "frontend", "front": "frontend", "fullstack": "fullstack",
    "android": "movil", "ios": "movil", "mobile": "movil", "movil": "movil", "diseno": "diseno",
    "design": "diseno", "devops": "devops_sre", "sre": "devops_sre", "cloud": "devops_sre", "qa": "qa", "seguridad": "seguridad",
    "security": "seguridad", "data": "datos", "datos": "datos", "ml": "ia_ml", "ia": "ia_ml", "ai": "ia_ml", "producto": "producto",
}


def _distancia_1(a: str, b: str) -> bool:
    """True si a y b difieren en una letra (cambiada, sobrante, faltante o dos vecinas cruzadas)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return a == b
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def _parecida(texto: str, termino: str) -> bool:
    """Tolera un error de tipeo ('pyton', 'desarollador') en términos de 5 letras o más."""
    if len(termino) < 5 or " " in termino:
        return False
    return any(_distancia_1(p, termino) for p in re.findall(r"[a-z0-9+#.]+", texto) if abs(len(p) - len(termino)) <= 1)


def _vocabulario_habilidades() -> list[str]:
    from .textos import _ALIAS_HAB
    return sorted({k for k in _ALIAS_HAB if " " not in k and "/" not in k})


VOCABULARIO_HABILIDADES = _vocabulario_habilidades()


def _corregir(t: str) -> str:
    """Corrige un error de tipeo contra las palabras que el buscador conoce ('ingeniro' → 'ingeniero', 'pyton' → 'python')."""
    if len(t) < 5 or t in SINONIMOS or t in NIVEL_DE_PALABRA or t in PALABRAS_MODALIDAD or t in VOCABULARIO_HABILIDADES:
        return t
    for conocida in list(SINONIMOS) + list(NIVEL_DE_PALABRA) + list(PALABRAS_MODALIDAD) + VOCABULARIO_HABILIDADES:
        if len(conocida) >= 5 and _distancia_1(t, conocida):
            return conocida
    return t


def _terminos(consulta: str) -> tuple[list[tuple[list[str], bool]], list[str], str | None, list[str]]:
    """Separa la consulta en términos (cada uno con sus traducciones y si solo cuenta en el título), modalidades,
    una ciudad y niveles dichos en palabras."""
    grupos, modalidades, ciudad, niveles = [], [], None, []
    texto = " " + re.sub(r"\s+", " ", sin_tildes(consulta)) + " "
    for frase, reemplazo in FRASES:
        texto = texto.replace(" " + frase + " ", reemplazo)
    for t in re.split(r"[\s,;/]+", texto):
        t = t.strip("()").strip()
        t = t if t in SINONIMOS else t.strip(".")
        if t in PALABRAS_SALARIO:
            modalidades.append("salario")  # "con salario": solo las que lo publican
            continue
        if t in MONEDA_USD:
            modalidades.append("usd")  # pago en dólares: se filtra por salario publicado en USD
            continue
        if not t or t in STOPWORDS:
            continue
        t = _corregir(t)
        if t in NIVEL_DE_PALABRA:
            if NIVEL_DE_PALABRA[t] not in niveles:
                niveles.append(NIVEL_DE_PALABRA[t])
            continue
        if t in PALABRAS_MODALIDAD:
            modalidades.append(PALABRAS_MODALIDAD[t])
            continue
        c = normalizar_ciudad(t)
        if c and c != "remoto":
            ciudad = c
            continue
        if len(t) < 2 and t not in ("c", "r"):
            continue
        grupos.append((SINONIMOS.get(t, [t]), t in SOLO_TITULO))
    return grupos, modalidades, ciudad, niveles


class Indice:
    def __init__(self, fuente=None, empresas: dict | None = None, ttl_horas: float | None = None):
        self.fuente = fuente or fuente_por_defecto()
        self.datos_empresas = empresas or cargar_empresas()
        self.empresas = {e["slug"].lower() + "@" + e["ats"]: e for e in self.datos_empresas["empresas"]}
        self.vacantes: dict[str, Vacante] = {}
        self.estado: dict[str, dict] = {}
        self.ttl_s = 3600 * float(ttl_horas if ttl_horas is not None else ttl_horas_env())
        self._lock = threading.Lock()

    # -- carga --
    def _elegir(self, empresas: Iterable[str] | None) -> tuple[list[dict], list[str]]:
        if not empresas:
            return list(self.empresas.values()), []
        elegidas, desconocidas = [], []
        for x in empresas:
            b = sin_tildes(x).strip()
            hallada = [e for e in self.empresas.values()
                       if b == e["slug"].lower() or b == sin_tildes(e["nombre"]) or re.search(r"(?<![a-z0-9])" + re.escape(b) + r"(?![a-z0-9])", sin_tildes(e["nombre"]))]
            if hallada and len(b) >= 2:
                elegidas += [e for e in hallada if e not in elegidas]
            else:
                desconocidas.append(x)
        return elegidas, desconocidas

    def _vencida(self, e: dict) -> bool:
        st = self.estado.get(self._clave(e))
        return st is None or time.time() - st.get("cargado_en", 0) > self.ttl_s

    def _leida_antes(self, e: dict, t: float) -> bool:
        st = self.estado.get(self._clave(e))
        return st is None or st.get("cargado_en", 0) < t

    def cargar(self, empresas: Iterable[str] | None = None, refrescar: bool = False) -> list[str]:
        """Lee los portales que falten o estén vencidos. Varias llamadas a la vez esperan la misma lectura."""
        avisos: list[str] = []
        pedidas = self._elegir(empresas)[0]
        t0 = time.time()
        if not refrescar:
            vencidas = [e for e in pedidas if self._vencida(e)]
            if not vencidas:
                return avisos  # al día: no espera a otra lectura en curso (p. ej. un actualizar_vacantes lento)
            if self._lock.locked() and all(self._clave(e) in self.estado for e in vencidas):
                # Otra llamada ya está leyendo: mejor responder con la copia anterior que dejar a todos esperando.
                return ["Estoy actualizando los portales; respondo con la lectura anterior."]
        with self._lock:
            # Al refrescar, lo que otra llamada ya leyó mientras esta esperaba cuenta como refrescado (no se relee 20 veces).
            elegidas = [e for e in pedidas if (self._leida_antes(e, t0) if refrescar else self._vencida(e))]
            if not elegidas:
                return avisos

            def uno(e: dict):
                try:
                    vs, leido = self.fuente.tablero(e, usar_cache=not refrescar)
                    return e, vs, leido, None
                except ErrorFuente as err:
                    return e, [], None, str(err)
                except Exception as err:  # una respuesta rara no debe tumbar la búsqueda entera
                    return e, [], None, f"formato inesperado ({type(err).__name__})"

            with ThreadPoolExecutor(max_workers=HILOS) as ex:
                resultados = list(ex.map(uno, elegidas))
            nuevas = dict(self.vacantes)
            for e, vs, leido, error in resultados:
                clave = self._clave(e)
                if error and clave in self.estado and self.estado[clave].get("vacantes"):  # también al refrescar: no borrar lo que había
                    avisos.append(f"{e['nombre']}: {error} (sigo con los datos anteriores)")
                    self.estado[clave]["cargado_en"] = time.time()
                    continue
                for k in [k for k, v in nuevas.items() if v.empresa_slug == e["slug"] and v.ats == e["ats"]]:
                    del nuevas[k]
                for v in vs:
                    nuevas[v.id] = v
                self.estado[clave] = {"leido_en": leido, "error": error, "vacantes": len(vs), "cargado_en": time.time()}
                if error:
                    avisos.append(f"{e['nombre']}: {error}")
                elif leido and leido.startswith("copia"):
                    avisos.append(f"{e['nombre']}: {leido}")
            self.vacantes = nuevas  # se reemplaza de una vez: otras búsquedas nunca ven el índice a medias
        return avisos

    @staticmethod
    def _clave(e: dict) -> str:
        return e["slug"].lower() + "@" + e["ats"]

    def fechas(self) -> dict[str, str | None]:
        leidas = sorted(s["leido_en"] for s in list(self.estado.values()) if s.get("leido_en") and s["leido_en"][:2] == "20")
        return {"mas_antigua": leidas[0] if leidas else None, "mas_reciente": leidas[-1] if leidas else None}

    # -- consulta --
    def obtener(self, vid: str) -> Vacante | None:
        vid = (vid or "").strip()
        if vid in self.vacantes:
            return self.vacantes[vid]
        partes = vid.split(":")
        if len(partes) == 3 and partes[0] in ATS_DE_PREFIJO:
            ats, slug = ATS_DE_PREFIJO[partes[0]], partes[1].lower()
            e = self.empresas.get(f"{slug}@{ats}")
            if e and self._clave(e) not in self.estado:
                self.cargar([e["slug"]])
        return self.vacantes.get(vid)

    def _candidatas(self, elegidas: set[str], incluir_latam_remoto: bool, solo_tech: bool, areas: list[str] | None,
                    incluir_antiguas: bool, dias: int | None) -> tuple[list[Vacante], list[Vacante]]:
        """Vacantes relevantes para Colombia, sin duplicados (la versión Colombia gana a la LATAM)."""
        ocultas: list[Vacante] = []
        grupos: dict[tuple, list[Vacante]] = {}
        for v in list(self.vacantes.values()):
            if f"{v.empresa_slug.lower()}@{v.ats}" not in elegidas:
                continue
            if v.relevancia is None or (v.relevancia == "latam_remoto" and not incluir_latam_remoto):
                continue
            if solo_tech and v.area == "no_tech" and not areas:
                continue
            if areas and v.area not in areas:
                continue
            if dias is not None and (v.dias is None or v.dias > dias):
                continue
            if dias is None and not incluir_antiguas and v.dias is not None and v.dias > DIAS_ANTIGUA:
                ocultas.append(v)
                continue
            grupos.setdefault((v.empresa_slug, v.ats, _titulo_base(v.titulo)), []).append(v)
        salida = []
        for vs in grupos.values():
            vs.sort(key=lambda x: (x.relevancia != "colombia", -(len(x.ciudades)), x.dias if x.dias is not None else 9999))
            principal, otros = vs[0], [x.id for x in vs[1:]]
            if principal.otros_ids != otros:  # copia: otras búsquedas a la vez usan el mismo objeto
                principal = replace(principal, otros_ids=otros)
            salida.append(principal)
        return salida, ocultas

    def buscar(self, consulta: str = "", ciudad: str | None = None, modalidad: list[str] | None = None, areas: list[str] | None = None,
               niveles: list[str] | None = None, empresas: list[str] | None = None, habilidades: list[str] | None = None,
               dias: int | None = None, incluir_latam_remoto: bool = True, solo_tech: bool = True, con_salario: bool = False,
               en_espanol: bool = False, limite: int = 10, desde: int = 0, refrescar: bool = False,
               incluir_antiguas: bool = False, incluir_convocatorias: bool = False) -> dict[str, Any]:
        avisos = list(self.datos_empresas.get("avisos_config", [])) + self.cargar(empresas, refrescar)
        lista, desconocidas = self._elegir(empresas)
        for x in desconocidas:
            avisos.append(f"'{x}' no está en la lista de empresas de este MCP (mira listar_empresas). No significa que no tenga vacantes.")
        elegidas = {self._clave(e) for e in lista}
        grupos, modalidades_texto, ciudad_texto, niveles_texto = _terminos(consulta)
        if ciudad_texto and not ciudad:
            ciudad = ciudad_texto
        if niveles_texto and not niveles:
            niveles = niveles_texto
        solo_usd = "usd" in modalidades_texto
        con_salario = con_salario or "salario" in modalidades_texto
        modalidades_texto = [m for m in modalidades_texto if m not in ("usd", "salario")]
        modalidad = list(modalidad or []) + [m for m in modalidades_texto if m not in (modalidad or [])]
        hab_buscadas = [normalizar_habilidad(h) for h in habilidades or []]
        ciudad_n = None
        if ciudad and sin_tildes(ciudad).strip() not in ("colombia", "todo colombia", "toda colombia", "cualquiera", ""):
            ciudad_n = normalizar_ciudad(ciudad)
            if not ciudad_n:
                avisos.append(f"No reconocí la ciudad '{ciudad}'; busqué en toda Colombia.")
        candidatas, ocultas = self._candidatas(elegidas, incluir_latam_remoto, solo_tech, areas, incluir_antiguas, dias)

        def filtra(v: Vacante) -> str | None:
            """Devuelve por qué coincide la ubicación ('' si no hay filtro) o None si no pasa."""
            if niveles and (v.nivel or "sin_dato") not in niveles and not niveles_en_titulo(v.titulo) & set(niveles):
                return None
            if modalidad and v.modalidad not in modalidad and not ("remoto" in modalidad and v.relevancia == "latam_remoto" and v.modalidad == "sin_dato"):
                return None
            if con_salario and not v.salario:
                return None
            if solo_usd and not (v.salario and "USD" in v.salario):
                return None
            if en_espanol and v.idioma != "es":
                return None
            if v.convocatoria_abierta and not incluir_convocatorias:
                return None
            if hab_buscadas and not set(hab_buscadas) & set(v.habilidades):
                return None
            if ciudad_n == "remoto":
                return "" if v.modalidad == "remoto" or (v.relevancia == "latam_remoto" and v.modalidad == "sin_dato") else None
            if ciudad_n:
                if ciudad_n in v.ciudades:
                    return ""
                if v.modalidad == "remoto":
                    return "remoto desde cualquier ciudad"
                if not v.ciudades and v.relevancia == "colombia":
                    return "el aviso dice Colombia sin nombrar ciudad"
                return None
            return ""

        def puntaje(v: Vacante, en_descripcion: bool) -> float | None:
            p = 0.0
            if grupos:
                titulo, depto = _RE_MODA_IA.sub(" ", sin_tildes(v.titulo)), sin_tildes(v.departamento)
                desc = sin_tildes(v.descripcion[:8000]) if en_descripcion else ""
                habs = {sin_tildes(h) for h in v.habilidades}
                for alternativas, solo_titulo in grupos:
                    if any(_coincide(titulo, t) for t in alternativas):
                        p += 5
                    elif not solo_titulo and any(_coincide(depto, t) for t in alternativas):
                        p += 2
                    elif any(v.area in GENERICOS.get(t, ()) for t in alternativas):
                        p += 1
                    elif any(AREA_DE_PALABRA.get(t) == v.area for t in alternativas):
                        p += 2
                    elif not solo_titulo and any(sin_tildes(normalizar_habilidad(t)) in habs for t in alternativas):
                        p += 1.5
                    elif any(_parecida(titulo, t) for t in alternativas[:1]):
                        p += 3
                    elif en_descripcion and not solo_titulo and any(_coincide(desc, t) for t in alternativas):
                        p += 1
                    else:
                        return None  # todos los términos tienen que aparecer
                frase = " ".join(g[0][0] for g in grupos)
                if len(grupos) > 1 and frase in titulo:
                    p += 3
            if hab_buscadas:
                p += 2 * len(set(hab_buscadas) & set(v.habilidades))
            if v.relevancia == "colombia":
                p += 0.5
            if v.dias is not None:
                p += max(0.0, 1.0 - v.dias / 60)
            return p

        def ronda(en_descripcion: bool):
            res = []
            for v in candidatas:
                motivo = filtra(v)
                if motivo is None:
                    continue
                p = puntaje(v, en_descripcion)
                if p is not None:
                    if ciudad_n and ciudad_n != "remoto" and not motivo:
                        p += 2  # está en la ciudad pedida: va antes que las remotas
                    res.append((p, v, motivo))
            return res

        resultados = ronda(False)
        amplio = False
        if grupos and len(resultados) < 3:
            resultados, amplio = ronda(True), True
        ocultas_que_coinciden = sum(1 for v in ocultas if filtra(v) is not None and puntaje(v, amplio) is not None)
        resultados.sort(key=lambda x: (-x[0], x[1].dias if x[1].dias is not None else 9999))
        total = len(resultados)
        pagina = []
        for _, v, motivo in resultados[desde: desde + limite]:
            r = v.resumen()
            if motivo:
                r["coincide_por"] = motivo
            pagina.append(r)
        res: dict[str, Any] = {"total": total, "mostrando": len(pagina), "desde": desde, "vacantes": pagina,
                               "datos_leidos": self.fechas(), "empresas_consultadas": len(elegidas)}
        if amplio:
            res["nota_busqueda"] = "Pocas vacantes tenían esas palabras en el título; incluí las que las tienen en la descripción."
        if desde + limite < total:
            res["siguiente_desde"] = desde + limite
        if solo_usd:
            res["filtro_salario"] = "Solo vacantes que publican el salario en dólares (USD)."
        if niveles_texto and niveles == niveles_texto:
            res["niveles_de_la_consulta"] = niveles_texto
        if ocultas_que_coinciden:
            res["ocultas_por_antiguas"] = ocultas_que_coinciden
            res["nota_antiguas"] = (f"Hay {ocultas_que_coinciden} vacantes más que coinciden pero llevan más de {DIAS_ANTIGUA} días publicadas; "
                                    "algunas empresas dejan abiertas vacantes permanentes. Para verlas, usa incluir_antiguas=true.")
        if avisos:
            res["avisos"] = avisos
        if not total:
            res["sugerencia"] = ("No hubo resultados. Prueba con menos palabras o en inglés (los títulos casi siempre están en inglés), sin ciudad"
                                 + (", o con incluir_antiguas=true." if ocultas_que_coinciden else ".")
                                 + (" Pocas empresas publican el salario: sin 'dólares' verás todas las vacantes." if solo_usd else ""))
        return res

    def comparar(self, ids: list[str]) -> dict[str, Any]:
        filas, faltan = [], []
        for i in dict.fromkeys(x.strip() for x in ids):  # sin repetidas
            v = self.obtener(i)
            if not v:
                faltan.append(i)
                continue
            filas.append({k: getattr(v, k) for k in ("id", "empresa", "titulo", "ubicacion", "modalidad", "nivel", "area", "salario",
                                                     "anos_experiencia", "pide_ingles", "contratista", "url")}
                         | {"dias_publicada": v.dias, "habilidades": [h for h in v.habilidades if h != "Inglés"]})
        res: dict[str, Any] = {"vacantes": filas}
        if len(filas) > 1:
            comunes = set(filas[0]["habilidades"]).intersection(*[set(f["habilidades"]) for f in filas[1:]])
            res["habilidades_en_todas"] = sorted(comunes)
        if faltan:
            res["no_encontradas"] = faltan
        return res

    def mercado(self, ciudad: str | None = None, empresas: list[str] | None = None, incluir_latam_remoto: bool = True,
                refrescar: bool = False) -> dict[str, Any]:
        avisos = list(self.datos_empresas.get("avisos_config", [])) + self.cargar(empresas, refrescar)
        lista, desconocidas = self._elegir(empresas)
        avisos += [f"'{x}' no está en la lista de empresas." for x in desconocidas]
        elegidas = {self._clave(e) for e in lista}
        ciudad_n = normalizar_ciudad(ciudad) if ciudad and sin_tildes(ciudad).strip() not in ("colombia", "todo colombia", "toda colombia", "cualquiera") else None
        if ciudad and ciudad.strip() and not ciudad_n and sin_tildes(ciudad).strip() not in ("colombia", "todo colombia", "toda colombia", "cualquiera"):
            avisos.append(f"No reconocí la ciudad '{ciudad}'; conté toda Colombia.")
        cand, ocultas = self._candidatas(elegidas, incluir_latam_remoto, True, None, False, None)
        vs = [v for v in cand if not v.convocatoria_abierta
              and (not ciudad_n or ciudad_n in v.ciudades or (ciudad_n == "remoto" and v.modalidad == "remoto"))]
        n = len(vs) or 1
        hab = Counter(h for v in vs for h in v.habilidades if h != "Inglés")
        res = {
            "vacantes_tech": len(vs),
            "por_area": {AREA_NOMBRES.get(k, k): c for k, c in Counter(v.area for v in vs).most_common()},
            "por_nivel": dict(Counter(v.nivel or "sin_dato" for v in vs).most_common()),
            "por_modalidad": dict(Counter(v.modalidad for v in vs).most_common()),
            "por_ciudad": dict(Counter(c for v in vs for c in (v.ciudades or (["remoto LATAM"] if v.relevancia == "latam_remoto" else ["Colombia, sin ciudad"]))).most_common(10)),
            "empresas_con_mas_vacantes": [{"empresa": e, "vacantes": c} for e, c in Counter(v.empresa for v in vs).most_common(10)],
            "habilidades_mas_pedidas": [{"habilidad": h, "porcentaje": round(100 * c / n)} for h, c in hab.most_common(15)],
            "piden_ingles_pct": round(100 * sum(v.pide_ingles for v in vs) / n),
            "publican_salario_pct": round(100 * sum(bool(v.salario) for v in vs) / n),
            "datos_leidos": self.fechas(), "empresas_consultadas": len(elegidas),
            "nota": f"Cuenta las vacantes tech de los últimos {DIAS_ANTIGUA} días de las empresas de la lista curada de este MCP, "
                    "sin duplicados ni convocatorias abiertas. No es todo el mercado colombiano.",
        }
        if ocultas:
            res["no_contadas_por_antiguas"] = len(ocultas)
        if avisos:
            res["avisos"] = avisos
        return res

    def listar_empresas(self) -> dict[str, Any]:
        filas = []
        for e in sorted(self.empresas.values(), key=lambda x: x["nombre"].lower()):
            st = self.estado.get(self._clave(e), {})
            fila = {"nombre": e["nombre"], "ats": e["ats"], "portal": pagina_publica(e["ats"], e["slug"]),
                    "ciudades": e.get("ciudades", []), "contrata_remoto_latam": e.get("remoto_latam", False)}
            if st:
                fila["vacantes_leidas"] = st.get("vacantes", 0)
                if st.get("error"):
                    fila["error"] = st["error"]
            filas.append(fila)
        return {"empresas": filas, "total": len(filas), "no_soportadas": self.datos_empresas.get("no_soportadas", []),
                "aviso": self.datos_empresas.get("aviso", "")}


def _ts(iso: str) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


# --- Encaje ---------------------------------------------------------------

# Saber una cosa implica la otra: quien usa PostgreSQL sabe SQL.
IMPLICA = {"PostgreSQL": ["SQL"], "MySQL": ["SQL"], "BigQuery": ["SQL"], "Snowflake": ["SQL"], "Redshift": ["SQL"], "dbt": ["SQL"],
           "Node.js": ["JavaScript"], "React": ["JavaScript"], "Vue": ["JavaScript"], "Angular": ["TypeScript", "JavaScript"],
           "Next.js": ["React", "JavaScript"], "TypeScript": ["JavaScript"], "React Native": ["React", "JavaScript"],
           "Django": ["Python"], "FastAPI": ["Python"], "Pandas": ["Python"], "PyTorch": ["Python", "Machine learning"],
           "TensorFlow": ["Machine learning"], "scikit-learn": ["Python", "Machine learning"], "Spring": ["Java"],
           "Kubernetes": ["Docker"], "LangChain": ["LLMs"], "RAG": ["LLMs"], "Databricks": ["Spark"]}


def encaje(v: Vacante, habilidades: list[str], anos_persona: int | None = None) -> dict[str, Any]:
    propias = {normalizar_habilidad(h) for h in habilidades if h.strip()}
    for h in list(propias):
        propias.update(IMPLICA.get(h, []))
    piden = [h for h in v.habilidades if h != "Inglés"]
    tienes = [h for h in piden if h in propias]
    faltan = [h for h in piden if h not in propias]
    extra = sorted(h for h in propias if h not in piden and h in {x for x in habilidades_en(" ".join(propias))}
                   and not (h == "Inglés" and v.pide_ingles))  # el inglés va aparte, en pide_ingles
    pct = round(100 * len(tienes) / len(piden)) if piden else None
    return {
        "vacante_id": v.id, "titulo": v.titulo, "empresa": v.empresa,
        "habilidades_que_menciona": piden, "coinciden": tienes, "no_mencionas": faltan,
        "porcentaje": pct, "pide_ingles": v.pide_ingles, "anos_experiencia_minimos": v.anos_experiencia,
        "tus_habilidades_que_no_pide": extra,
        "nota": "Compara palabras clave del texto de la vacante, no juzga el perfil. 'no_mencionas' puede incluir cosas que sí sabes: pregúntalas.",
    } | _brecha_anos(v, anos_persona)


def _brecha_anos(v: Vacante, anos_persona: int | None) -> dict[str, Any]:
    if anos_persona is None or v.anos_experiencia is None:
        return {}
    if anos_persona >= v.anos_experiencia:
        return {"anos_de_la_persona": anos_persona}
    return {"anos_de_la_persona": anos_persona,
            "aviso_anos": f"La vacante pide {v.anos_experiencia} años de experiencia y la persona tiene {anos_persona}. "
                          "Puede postular igual si cumple lo demás, pero conviene decírselo sin rodeos."}
