"""Índice en memoria de las vacantes: carga los tableros, filtra, ordena y resume."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from importlib import resources
from pathlib import Path
from typing import Any, Iterable

from .fuentes import ATS_DE_PREFIJO, PARSERS, ErrorFuente, Lector, Vacante, pagina_publica, parse_preguntas
from .textos import AREA_NOMBRES, NIVELES, habilidades_en, normalizar_ciudad, normalizar_habilidad, sin_tildes

HILOS = 6
DIAS_ANTIGUA = 90


def cargar_empresas(extra: str | None = None) -> dict[str, Any]:
    propia = os.environ.get("EMPLEOS_TECH_EMPRESAS")
    if propia:  # reemplaza la lista incluida (pruebas, o una lista propia)
        datos = json.loads(Path(propia).read_text("utf-8"))
    else:
        datos = json.loads(resources.files("empleos_tech.data").joinpath("empresas.json").read_text("utf-8"))
    ruta = extra or os.environ.get("EMPLEOS_TECH_EMPRESAS_EXTRA")
    if ruta:
        adicionales = json.loads(Path(ruta).read_text("utf-8"))
        vistos = {(e["ats"], e["slug"].lower()) for e in datos["empresas"]}
        for e in adicionales.get("empresas", adicionales if isinstance(adicionales, list) else []):
            if e.get("ats") in PARSERS and e.get("slug") and (e["ats"], e["slug"].lower()) not in vistos:
                datos["empresas"].append({"nombre": e.get("nombre", e["slug"]), "ats": e["ats"], "slug": e["slug"],
                                          "ciudades": e.get("ciudades", []), "remoto_latam": bool(e.get("remoto_latam")), "verificada": "agregada por ti"})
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

    def __init__(self, origen: str, lector: Lector | None = None):
        self.origen = origen
        self._lector = lector
        self._datos: dict | None = None

    def _cargar(self) -> dict:
        if self._datos is None:
            if self.origen.startswith("https://"):
                self._datos, _ = (self._lector or Lector()).leer_json(self.origen)
            else:
                self._datos = json.loads(Path(self.origen).read_text("utf-8"))
        return self._datos

    def tablero(self, empresa: dict, usar_cache: bool = True) -> tuple[list[Vacante], str]:
        d = self._cargar()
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
        return Lector().preguntas_greenhouse(slug, pid)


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
STOPWORDS = set("de del la las el los en y o para con por un una a al que como trabajo empleo vacante vacantes cargo puesto "
                "of the and or for with in at to job jobs role position colombia".split())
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
    "ia": ["ai", "ia", "ml", "llm"], "ai": ["ai", "ml", "llm"], "movil": ["mobile", "ios", "android", "movil"],
    "practicante": ["intern", "practicante", "trainee"], "practicas": ["intern", "practicas", "internship"],
    "frontend": ["frontend", "front-end", "front"], "backend": ["backend", "back-end", "back"],
    "fullstack": ["fullstack", "full-stack", "full stack"], "sr": ["senior", "sr"], "jr": ["junior", "jr"],
}
_RE_SUFIJO_REGION = re.compile(r"\s*[(\[]?\s*[-–|,]?\s*\b(latam|colombia|latin america|remote|remoto|hybrid|hibrido|bogota|medellin)\b\s*[)\]]?\s*", re.I)


def _titulo_base(t: str) -> str:
    """'Software Engineer II (Colombia)' y 'Software Engineer II (LATAM)' son la misma vacante publicada dos veces."""
    base = _RE_SUFIJO_REGION.sub(" ", sin_tildes(t))
    return re.sub(r"[^a-z0-9+#]+", " ", base).strip()


AREA_DE_PALABRA = {
    "backend": "backend", "back": "backend", "frontend": "frontend", "front": "frontend", "fullstack": "fullstack",
    "android": "movil", "ios": "movil", "mobile": "movil", "movil": "movil", "ux": "diseno", "ui": "diseno", "diseno": "diseno",
    "design": "diseno", "devops": "devops_sre", "sre": "devops_sre", "cloud": "devops_sre", "qa": "qa", "seguridad": "seguridad",
    "security": "seguridad", "data": "datos", "datos": "datos", "ml": "ia_ml", "ia": "ia_ml", "ai": "ia_ml", "producto": "producto",
}


def _terminos(consulta: str) -> tuple[list[list[str]], list[str], str | None]:
    """Separa la consulta en términos (cada uno con sus traducciones), modalidades y una ciudad dichas en palabras."""
    grupos, modalidades, ciudad = [], [], None
    for t in re.split(r"[\s,;/]+", sin_tildes(consulta)):
        t = t.strip(".()")
        if not t or t in STOPWORDS:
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
        grupos.append(SINONIMOS.get(t, [t]))
    return grupos, modalidades, ciudad


class Indice:
    def __init__(self, fuente=None, empresas: dict | None = None, ttl_horas: float | None = None):
        self.fuente = fuente or fuente_por_defecto()
        self.datos_empresas = empresas or cargar_empresas()
        self.empresas = {e["slug"].lower() + "@" + e["ats"]: e for e in self.datos_empresas["empresas"]}
        self.vacantes: dict[str, Vacante] = {}
        self.estado: dict[str, dict] = {}
        self.ttl_s = 3600 * float(ttl_horas if ttl_horas is not None else os.environ.get("EMPLEOS_TECH_TTL_HORAS", 6))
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

    def cargar(self, empresas: Iterable[str] | None = None, refrescar: bool = False) -> list[str]:
        """Lee los portales que falten o estén vencidos. Varias llamadas a la vez esperan la misma lectura."""
        avisos: list[str] = []
        with self._lock:
            elegidas = [e for e in self._elegir(empresas)[0] if refrescar or self._vencida(e)]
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
                if error and clave in self.estado and not refrescar:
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
        leidas = sorted(s["leido_en"] for s in self.estado.values() if s.get("leido_en") and s["leido_en"][:2] == "20")
        return {"mas_antigua": leidas[0] if leidas else None, "mas_reciente": leidas[-1] if leidas else None}

    # -- consulta --
    def obtener(self, vid: str) -> Vacante | None:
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
                    incluir_antiguas: bool, dias: int | None) -> tuple[list[Vacante], int]:
        """Vacantes relevantes para Colombia, sin duplicados (la versión Colombia gana a la LATAM)."""
        ocultas = 0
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
                ocultas += 1
                continue
            grupos.setdefault((v.empresa_slug, v.ats, _titulo_base(v.titulo)), []).append(v)
        salida = []
        for vs in grupos.values():
            vs.sort(key=lambda x: (x.relevancia != "colombia", -(len(x.ciudades)), x.dias if x.dias is not None else 9999))
            principal = vs[0]
            principal.otros_ids = [x.id for x in vs[1:]]
            salida.append(principal)
        return salida, ocultas

    def buscar(self, consulta: str = "", ciudad: str | None = None, modalidad: list[str] | None = None, areas: list[str] | None = None,
               niveles: list[str] | None = None, empresas: list[str] | None = None, habilidades: list[str] | None = None,
               dias: int | None = None, incluir_latam_remoto: bool = True, solo_tech: bool = True, con_salario: bool = False,
               en_espanol: bool = False, limite: int = 10, desde: int = 0, refrescar: bool = False,
               incluir_antiguas: bool = False, incluir_convocatorias: bool = False) -> dict[str, Any]:
        avisos = self.cargar(empresas, refrescar)
        lista, desconocidas = self._elegir(empresas)
        for x in desconocidas:
            avisos.append(f"'{x}' no está en la lista de empresas de este MCP (mira listar_empresas). No significa que no tenga vacantes.")
        elegidas = {self._clave(e) for e in lista}
        grupos, modalidades_texto, ciudad_texto = _terminos(consulta)
        if ciudad_texto and not ciudad:
            ciudad = ciudad_texto
        modalidad = list(modalidad or []) + [m for m in modalidades_texto if m not in (modalidad or [])]
        hab_buscadas = [normalizar_habilidad(h) for h in habilidades or []]
        ciudad_n = None
        if ciudad and sin_tildes(ciudad).strip() not in ("colombia", "todo colombia", "cualquiera", ""):
            ciudad_n = normalizar_ciudad(ciudad)
            if not ciudad_n:
                avisos.append(f"No reconocí la ciudad '{ciudad}'; busqué en todo Colombia.")
        candidatas, ocultas = self._candidatas(elegidas, incluir_latam_remoto, solo_tech, areas, incluir_antiguas, dias)

        def filtra(v: Vacante) -> str | None:
            """Devuelve por qué coincide la ubicación ('' si no hay filtro) o None si no pasa."""
            if niveles and (v.nivel or "sin_dato") not in niveles:
                return None
            if modalidad and v.modalidad not in modalidad and not ("remoto" in modalidad and v.relevancia == "latam_remoto" and v.modalidad == "sin_dato"):
                return None
            if con_salario and not v.salario:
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
                return None
            return ""

        def puntaje(v: Vacante, en_descripcion: bool) -> float | None:
            p = 0.0
            if grupos:
                titulo, depto = sin_tildes(v.titulo), sin_tildes(v.departamento)
                desc = sin_tildes(v.descripcion[:8000]) if en_descripcion else ""
                habs = {sin_tildes(h) for h in v.habilidades}
                for alternativas in grupos:
                    if any(_coincide(titulo, t) for t in alternativas):
                        p += 5
                    elif any(_coincide(depto, t) for t in alternativas):
                        p += 2
                    elif any(AREA_DE_PALABRA.get(t) == v.area for t in alternativas):
                        p += 2
                    elif any(sin_tildes(normalizar_habilidad(t)) in habs for t in alternativas):
                        p += 1.5
                    elif en_descripcion and any(_coincide(desc, t) for t in alternativas):
                        p += 1
                    else:
                        return None  # todos los términos tienen que aparecer
                frase = " ".join(g[0] for g in grupos)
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
        if ocultas:
            res["ocultas_por_antiguas"] = ocultas
        if avisos:
            res["avisos"] = avisos
        if not total:
            res["sugerencia"] = "No hubo resultados. Prueba con menos palabras o en inglés (los títulos casi siempre están en inglés), sin ciudad, o con incluir_antiguas=true."
        return res

    def comparar(self, ids: list[str]) -> dict[str, Any]:
        filas, faltan = [], []
        for i in ids:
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
        avisos = self.cargar(empresas, refrescar)
        lista, desconocidas = self._elegir(empresas)
        avisos += [f"'{x}' no está en la lista de empresas." for x in desconocidas]
        elegidas = {self._clave(e) for e in lista}
        ciudad_n = normalizar_ciudad(ciudad) if ciudad else None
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
            res["no_contadas_por_antiguas"] = ocultas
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

def encaje(v: Vacante, habilidades: list[str]) -> dict[str, Any]:
    propias = {normalizar_habilidad(h) for h in habilidades if h.strip()}
    piden = [h for h in v.habilidades if h != "Inglés"]
    tienes = [h for h in piden if h in propias]
    faltan = [h for h in piden if h not in propias]
    extra = sorted(h for h in propias if h not in piden and h in {x for x in habilidades_en(" ".join(propias))})
    pct = round(100 * len(tienes) / len(piden)) if piden else None
    return {
        "vacante_id": v.id, "titulo": v.titulo, "empresa": v.empresa,
        "habilidades_que_menciona": piden, "coinciden": tienes, "no_mencionas": faltan,
        "porcentaje": pct, "pide_ingles": v.pide_ingles, "anos_experiencia_minimos": v.anos_experiencia,
        "tus_habilidades_que_no_pide": extra,
        "nota": "Compara palabras clave del texto de la vacante, no juzga el perfil. 'no_mencionas' puede incluir cosas que sí sabes: pregúntalas.",
    }
