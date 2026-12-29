"""Índice en memoria de las vacantes: carga los tableros, filtra, ordena y resume."""

from __future__ import annotations

import json
import os
import re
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


def exportar(indice: "Indice", max_desc: int = 2500) -> dict[str, Any]:
    from dataclasses import asdict
    from datetime import datetime, timezone
    vacantes = []
    for v in indice.vacantes.values():
        if not v.relevancia:
            continue
        d = asdict(v)
        d["descripcion"] = v.descripcion[:max_desc]
        vacantes.append(d)
    empresas = {f"{e['ats']}:{e['slug']}": indice.estado.get(Indice._clave(e), {}) for e in indice.empresas.values()}
    return {"generado": datetime.now(timezone.utc).isoformat(), "fuente": "portales públicos de empleo de cada empresa",
            "empresas": empresas, "vacantes": sorted(vacantes, key=lambda x: x["id"])}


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


class Indice:
    def __init__(self, fuente=None, empresas: dict | None = None):
        self.fuente = fuente or fuente_por_defecto()
        self.datos_empresas = empresas or cargar_empresas()
        self.empresas = {e["slug"].lower() + "@" + e["ats"]: e for e in self.datos_empresas["empresas"]}
        self.vacantes: dict[str, Vacante] = {}
        self.estado: dict[str, dict] = {}

    # -- carga --
    def _elegir(self, empresas: Iterable[str] | None) -> list[dict]:
        if not empresas:
            return list(self.empresas.values())
        buscadas = [sin_tildes(x) for x in empresas]
        return [e for e in self.empresas.values() if any(b in sin_tildes(e["nombre"]) or b == e["slug"].lower() for b in buscadas)]

    def cargar(self, empresas: Iterable[str] | None = None, refrescar: bool = False) -> list[str]:
        elegidas = [e for e in self._elegir(empresas) if refrescar or self._clave(e) not in self.estado]
        avisos: list[str] = []

        def uno(e: dict):
            try:
                vs, leido = self.fuente.tablero(e, usar_cache=not refrescar)
                return e, vs, leido, None
            except ErrorFuente as err:
                return e, [], None, str(err)
            except Exception as err:  # una respuesta rara no debe tumbar la búsqueda entera
                return e, [], None, f"formato inesperado ({type(err).__name__})"

        if elegidas:
            with ThreadPoolExecutor(max_workers=HILOS) as ex:
                for e, vs, leido, error in ex.map(uno, elegidas):
                    clave = self._clave(e)
                    for k in [k for k, v in self.vacantes.items() if v.empresa_slug == e["slug"] and v.ats == e["ats"]]:
                        del self.vacantes[k]
                    for v in vs:
                        self.vacantes[v.id] = v
                    self.estado[clave] = {"leido_en": leido, "error": error, "vacantes": len(vs)}
                    if error:
                        avisos.append(f"{e['nombre']}: {error}")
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

    def buscar(self, consulta: str = "", ciudad: str | None = None, modalidad: list[str] | None = None, areas: list[str] | None = None,
               niveles: list[str] | None = None, empresas: list[str] | None = None, habilidades: list[str] | None = None,
               dias: int | None = None, incluir_latam_remoto: bool = True, solo_tech: bool = True, con_salario: bool = False,
               en_espanol: bool = False, limite: int = 10, desde: int = 0, refrescar: bool = False,
               incluir_antiguas: bool = False) -> dict[str, Any]:
        avisos = self.cargar(empresas, refrescar)
        elegidas = {self._clave(e) for e in self._elegir(empresas)}
        terminos = [t for t in re.split(r"[\s,;/]+", sin_tildes(consulta)) if len(t) > 1]
        hab_buscadas = [normalizar_habilidad(h) for h in habilidades or []]
        ciudad_n = normalizar_ciudad(ciudad) if ciudad else None
        if ciudad and not ciudad_n:
            avisos.append(f"No reconocí la ciudad '{ciudad}'; busqué en todo Colombia.")
        resultados = []
        ocultas = 0
        for v in self.vacantes.values():
            if f"{v.empresa_slug.lower()}@{v.ats}" not in elegidas:
                continue
            if v.relevancia is None or (v.relevancia == "latam_remoto" and not incluir_latam_remoto):
                continue
            if solo_tech and v.area == "no_tech" and not areas:
                continue
            if areas and v.area not in areas:
                continue
            if niveles and (v.nivel or "sin_dato") not in niveles:
                continue
            if modalidad and v.modalidad not in modalidad:
                continue
            if ciudad_n == "remoto":
                if v.modalidad != "remoto" and v.relevancia != "latam_remoto":
                    continue
            elif ciudad_n and ciudad_n not in v.ciudades:
                continue
            if dias is not None and (v.dias is None or v.dias > dias):
                continue
            if dias is None and not incluir_antiguas and v.dias is not None and v.dias > DIAS_ANTIGUA:
                ocultas += 1
                continue
            if con_salario and not v.salario:
                continue
            if en_espanol and v.idioma != "es":
                continue
            puntaje = 0.0
            if terminos:
                titulo = sin_tildes(v.titulo)
                depto = sin_tildes(v.departamento)
                desc = sin_tildes(v.descripcion[:8000])
                faltan = 0
                for t in terminos:
                    if _coincide(titulo, t):
                        puntaje += 5
                    elif _coincide(depto, t):
                        puntaje += 2
                    elif _coincide(desc, t):
                        puntaje += 1
                    else:
                        faltan += 1
                if faltan == len(terminos) or faltan > len(terminos) // 2:
                    continue
            if hab_buscadas:
                comunes = len(set(hab_buscadas) & set(v.habilidades))
                if not comunes:
                    continue
                puntaje += 2 * comunes
            if v.relevancia == "colombia":
                puntaje += 0.5
            if v.dias is not None:
                puntaje += max(0.0, 1.0 - v.dias / 60)
            resultados.append((puntaje, v.publicada or "", v))
        resultados.sort(key=lambda x: (-x[0], -_ts(x[1]) if x[1] else 0.0))
        total = len(resultados)
        pagina = [r[2].resumen() for r in resultados[desde: desde + limite]]
        res: dict[str, Any] = {
            "total": total, "mostrando": len(pagina), "desde": desde, "vacantes": pagina,
            "datos_leidos": self.fechas(), "empresas_consultadas": len(elegidas),
        }
        if desde + limite < total:
            res["siguiente_desde"] = desde + limite
        if ocultas:
            res["ocultas_por_antiguas"] = ocultas
            res["nota_antiguas"] = f"Oculté {ocultas} vacantes publicadas hace más de {DIAS_ANTIGUA} días; usa incluir_antiguas=true para verlas."
        if avisos:
            res["avisos"] = avisos
        if not total:
            res["sugerencia"] = "No hubo resultados. Prueba con menos palabras, sin ciudad, o con incluir_latam_remoto=true."
        return res

    def comparar(self, ids: list[str]) -> dict[str, Any]:
        filas, faltan = [], []
        for i in ids:
            v = self.obtener(i)
            if not v:
                faltan.append(i)
                continue
            filas.append({k: getattr(v, k) for k in ("id", "empresa", "titulo", "ubicacion", "modalidad", "nivel", "area", "salario",
                                                     "anos_experiencia", "pide_ingles", "contratista", "publicada", "url")}
                         | {"dias_publicada": v.dias, "habilidades": v.habilidades})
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
        elegidas = {self._clave(e) for e in self._elegir(empresas)}
        ciudad_n = normalizar_ciudad(ciudad) if ciudad else None
        vs = [v for v in self.vacantes.values() if f"{v.empresa_slug.lower()}@{v.ats}" in elegidas and v.relevancia
              and v.area != "no_tech" and (incluir_latam_remoto or v.relevancia == "colombia")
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
            "contratista_pct": round(100 * sum(v.contratista for v in vs) / n),
            "datos_leidos": self.fechas(), "empresas_consultadas": len(elegidas),
            "nota": "Cuenta solo las empresas de la lista curada de este MCP, no todo el mercado colombiano.",
        }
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
