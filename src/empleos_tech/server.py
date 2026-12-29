"""Servidor MCP: vacantes tech en Colombia leídas de los portales públicos de empleo de las empresas.

Proyecto abierto de Isnos AI. No está afiliado a ninguna de las empresas ni a sus proveedores de ATS.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from mcp.types import ToolAnnotations
from pydantic import Field

try:  # SDK oficial de MCP 2.x
    from mcp.server.mcpserver import MCPServer as _Servidor
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Servidor
    from mcp.server.fastmcp.exceptions import ToolError

from .fuentes import ErrorFuente
from .indice import Indice, encaje
from .postulacion import preparar

INSTRUCCIONES = """\
Busca vacantes de tecnología en Colombia (y remotas para LATAM) leyendo en vivo los portales públicos
de empleo de una lista curada de empresas (Greenhouse, Lever, Ashby y Workable). No usa LinkedIn ni
portales agregadores.

- buscar_vacantes: filtra por palabras, ciudad, modalidad, área, nivel, habilidades y días. La primera
  búsqueda lee todos los portales y puede tardar unos 20 segundos; después usa caché.
- Muestra a la persona título, empresa, ciudad o modalidad, hace cuántos días se publicó y el enlace.
  Si hay salario publicado, dilo; si no, no lo inventes.
- Si la persona comparte su CV o sus habilidades, extrae tú una lista corta de habilidades y pásala en
  analizar_encaje o preparar_postulacion. El CV no se envía a ningún lado: se queda contigo.
- preparar_postulacion devuelve requisitos, preguntas del formulario (cuando el portal las publica) y una
  guía. Tú redactas la carta y adaptas el CV con lo que la persona te dio, sin inventar nada.
- Nunca postules por la persona: ella envía la postulación en el enlace de la empresa.
- Las vacantes cambian a diario: cita la fecha de datos_leidos y sugiere abrir el enlace para confirmar.
"""

servidor = _Servidor("empleos-tech-colombia", instructions=INSTRUCCIONES)

LEE_INTERNET = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=True)

Area = Literal["ia_ml", "datos", "backend", "frontend", "fullstack", "movil", "devops_sre", "qa", "seguridad", "producto", "diseno",
               "gestion_tech", "ingenieria", "no_tech"]
Nivel = Literal["practicante", "junior", "semi_senior", "senior", "lider", "gerencia", "sin_dato"]
Modalidad = Literal["remoto", "hibrido", "presencial", "sin_dato"]

_estado: dict[str, Any] = {}


def _indice() -> Indice:
    if "i" not in _estado:
        _estado["i"] = Indice()
    return _estado["i"]


def _vacante(vacante_id: str):
    v = _indice().obtener(vacante_id)
    if not v:
        raise ToolError(f"No encontré la vacante {vacante_id}. Puede haber cerrado; busca de nuevo con buscar_vacantes.")
    return v


@servidor.tool(title="Buscar vacantes tech en Colombia", annotations=LEE_INTERNET)
def buscar_vacantes(
    consulta: Annotated[str, Field(description="Palabras del cargo o tema, p. ej. 'data engineer', 'backend python', 'product manager'. Vacío lista todo.")] = "",
    ciudad: Annotated[str | None, Field(description="Bogotá, Medellín, Cali, Barranquilla, Bucaramanga, Pereira… o 'remoto'.")] = None,
    modalidad: Annotated[list[Modalidad] | None, Field(description="Modalidades aceptadas.")] = None,
    areas: Annotated[list[Area] | None, Field(description="Áreas: ia_ml, datos, backend, frontend, fullstack, movil, devops_sre, qa, seguridad, producto, diseno, gestion_tech, ingenieria.")] = None,
    niveles: Annotated[list[Nivel] | None, Field(description="Niveles según el título del cargo.")] = None,
    empresas: Annotated[list[str] | None, Field(description="Limitar a estas empresas (nombre), p. ej. ['Addi', 'Clara'].")] = None,
    habilidades: Annotated[list[str] | None, Field(description="Exigir al menos una de estas habilidades en la vacante, p. ej. ['Python', 'AWS'].")] = None,
    dias: Annotated[int | None, Field(ge=1, le=365, description="Solo vacantes publicadas en los últimos N días.")] = None,
    incluir_latam_remoto: Annotated[bool, Field(description="Incluir vacantes remotas para LATAM que no nombran Colombia.")] = True,
    con_salario: Annotated[bool, Field(description="Solo vacantes que publican salario.")] = False,
    en_espanol: Annotated[bool, Field(description="Solo vacantes escritas en español.")] = False,
    incluir_antiguas: Annotated[bool, Field(description="Incluir vacantes publicadas hace más de 90 días (suelen estar cubiertas).")] = False,
    limite: Annotated[int, Field(ge=1, le=50, description="Cuántas mostrar.")] = 10,
    desde: Annotated[int, Field(ge=0, description="Para paginar: usa siguiente_desde.")] = 0,
) -> dict[str, Any]:
    """Busca vacantes de tecnología en Colombia y remotas para LATAM en los portales públicos de empleo de
    las empresas de la lista. Devuelve título, empresa, ciudad, modalidad, área, nivel, fecha, salario si
    está publicado, habilidades mencionadas y el enlace. Ordena por coincidencia y por lo más reciente."""
    return _indice().buscar(consulta, ciudad, modalidad, areas, niveles, empresas, habilidades, dias, incluir_latam_remoto,
                            True, con_salario, en_espanol, limite, desde, incluir_antiguas=incluir_antiguas)


@servidor.tool(title="Ver una vacante", annotations=LEE_INTERNET)
def ver_vacante(
    vacante_id: Annotated[str, Field(description="ID que devuelve buscar_vacantes, p. ej. 'gh:clara:5317618007'.")],
    max_caracteres: Annotated[int, Field(ge=500, le=20000, description="Largo máximo de la descripción.")] = 6000,
) -> dict[str, Any]:
    """Detalle de una vacante: descripción en texto plano, requisitos, habilidades, salario si lo hay y enlaces."""
    v = _vacante(vacante_id)
    d = v.completa(max_caracteres)
    d["dias_publicada"] = v.dias
    return d


@servidor.tool(title="Analizar encaje con mis habilidades", annotations=LEE_INTERNET)
def analizar_encaje(
    vacante_ids: Annotated[list[str], Field(min_length=1, max_length=10, description="IDs de vacantes.")],
    habilidades: Annotated[list[str], Field(min_length=1, max_length=60, description="Habilidades de la persona, sacadas de su CV o de lo que contó: ['Python', 'SQL', 'AWS', 'inglés B2'].")],
) -> dict[str, Any]:
    """Compara una lista de habilidades con lo que menciona cada vacante: qué coincide y qué no aparece.
    Solo recibe la lista de habilidades; el CV no sale de la conversación."""
    salida, faltan = [], []
    for i in vacante_ids:
        v = _indice().obtener(i)
        if v:
            salida.append(encaje(v, habilidades))
        else:
            faltan.append(i)
    salida.sort(key=lambda x: -(x["porcentaje"] or 0))
    res: dict[str, Any] = {"resultados": salida}
    if faltan:
        res["no_encontradas"] = faltan
    return res


@servidor.tool(title="Preparar la postulación", annotations=LEE_INTERNET)
def preparar_postulacion(
    vacante_id: Annotated[str, Field(description="ID de la vacante.")],
    habilidades: Annotated[list[str] | None, Field(max_length=60, description="Habilidades de la persona, para calcular el encaje.")] = None,
) -> dict[str, Any]:
    """Junta lo necesario para postular: requisitos, preguntas del formulario cuando el portal las publica
    (Greenhouse), idioma, avisos y una guía para que el agente redacte la carta y adapte el CV sin inventar.
    No envía nada: la persona postula en el enlace."""
    v = _vacante(vacante_id)
    preguntas, error = None, None
    if v.ats == "greenhouse":
        try:
            preguntas = _indice().fuente.preguntas_greenhouse(v.empresa_slug, v.id.split(":")[2])
        except ErrorFuente as e:
            error = str(e)
    return preparar(v, habilidades, preguntas, error)


@servidor.tool(title="Comparar vacantes", annotations=LEE_INTERNET)
def comparar_vacantes(
    vacante_ids: Annotated[list[str], Field(min_length=2, max_length=10, description="IDs de 2 a 10 vacantes.")],
) -> dict[str, Any]:
    """Pone lado a lado modalidad, nivel, salario, experiencia, inglés, fecha y habilidades de varias vacantes."""
    return _indice().comparar(vacante_ids)


@servidor.tool(title="Resumen del mercado tech", annotations=LEE_INTERNET)
def resumen_mercado(
    ciudad: Annotated[str | None, Field(description="Filtrar por ciudad o 'remoto'.")] = None,
    empresas: Annotated[list[str] | None, Field(description="Limitar a estas empresas.")] = None,
    incluir_latam_remoto: Annotated[bool, Field(description="Contar vacantes remotas LATAM.")] = True,
) -> dict[str, Any]:
    """Cuenta las vacantes tech de hoy por área, nivel, modalidad, ciudad y empresa, y las habilidades más
    pedidas. Solo cubre las empresas de la lista, no todo el mercado."""
    return _indice().mercado(ciudad, empresas, incluir_latam_remoto)


@servidor.tool(title="Listar empresas", annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def listar_empresas() -> dict[str, Any]:
    """Empresas cuyos portales públicos lee este MCP, con su portal y ciudades, y las que no se pueden leer."""
    return _indice().listar_empresas()


@servidor.tool(title="Actualizar vacantes", annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=True))
def actualizar_vacantes(
    empresas: Annotated[list[str] | None, Field(description="Solo estas empresas. Vacío: todas.")] = None,
) -> dict[str, Any]:
    """Vuelve a leer los portales sin usar la caché (normalmente dura 6 horas)."""
    i = _indice()
    avisos = i.cargar(empresas, refrescar=True)
    res: dict[str, Any] = {"vacantes_en_indice": len(i.vacantes), "datos_leidos": i.fechas()}
    if avisos:
        res["avisos"] = avisos
    return res


@servidor.prompt(title="Buscar trabajo tech en Colombia")
def buscar_trabajo(cargo: str = "data engineer", ciudad: str = "Bogotá", habilidades: str = "Python, SQL") -> str:
    """Busca vacantes y prepara la mejor postulación."""
    return (
        f"Busca vacantes de {cargo} en {ciudad} o remotas, publicadas en el último mes. Mis habilidades: {habilidades}. "
        "Muéstrame las 5 que mejor encajan con el enlace y el salario si lo publican, y luego prepárame la postulación "
        "de la que me recomiendes, sin inventar nada que yo no te haya dicho."
    )


@servidor.resource("empleos-tech://empresas", name="empresas", mime_type="application/json")
def recurso_empresas() -> str:
    """Lista curada de empresas y sus portales públicos de empleo."""
    return json.dumps(_indice().datos_empresas, ensure_ascii=False)


def main() -> None:
    servidor.run()


if __name__ == "__main__":
    main()
