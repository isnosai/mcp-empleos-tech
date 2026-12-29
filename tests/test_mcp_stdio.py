"""Prueba de punta a punta: arranca el servidor por stdio y lo usa como lo haría Claude Desktop."""

import json
import os
import sys
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

RAIZ = Path(__file__).resolve().parents[1]
FIX = RAIZ / "tests" / "fixtures"


def _attr(obj, camel, snake):
    return getattr(obj, camel, None) if hasattr(obj, camel) else getattr(obj, snake, None)


def _datos(res):
    sc = _attr(res, "structuredContent", "structured_content")
    if sc:
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    return json.loads(res.content[0].text)


async def _sesion():
    env = {**os.environ, "PYTHONPATH": str(RAIZ / "src"), "EMPLEOS_TECH_DATOS_LOCALES": str(FIX),
           "EMPLEOS_TECH_EMPRESAS": str(FIX / "empresas-prueba.json")}
    params = StdioServerParameters(command=sys.executable, args=["-m", "empleos_tech"], env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            h = {t.name: t for t in (await s.list_tools()).tools}
            assert {"buscar_vacantes", "ver_vacante", "analizar_encaje", "preparar_postulacion", "comparar_vacantes",
                    "resumen_mercado", "listar_empresas", "actualizar_vacantes"} <= set(h)
            assert _attr(h["buscar_vacantes"].annotations, "readOnlyHint", "read_only_hint") is True
            assert _attr(h["buscar_vacantes"], "outputSchema", "output_schema")

            b = _datos(await s.call_tool("buscar_vacantes", {"consulta": "data", "ciudad": "Bogotá", "incluir_antiguas": True}))
            assert b["vacantes"][0]["id"] == "gh:acmeco:111"
            v = _datos(await s.call_tool("ver_vacante", {"vacante_id": "gh:acmeco:111"}))
            assert "Airflow" in v["descripcion"]
            e = _datos(await s.call_tool("analizar_encaje", {"vacante_ids": ["gh:acmeco:111", "lv:lumen:aaaa-3"], "habilidades": ["Python", "SQL"]}))
            assert e["resultados"][0]["vacante_id"] == "gh:acmeco:111"
            p = _datos(await s.call_tool("preparar_postulacion", {"vacante_id": "gh:acmeco:111", "habilidades": ["Python"]}))
            assert p["preguntas_obligatorias"] == 3
            c = _datos(await s.call_tool("comparar_vacantes", {"vacante_ids": ["gh:acmeco:111", "ab:nubeco:ab-1"]}))
            assert len(c["vacantes"]) == 2
            m = _datos(await s.call_tool("resumen_mercado", {}))
            assert m["vacantes_tech"] == 7
            le = _datos(await s.call_tool("listar_empresas", {}))
            assert le["total"] == 5
            malo = await s.call_tool("ver_vacante", {"vacante_id": "gh:acmeco:999"})
            assert _attr(malo, "isError", "is_error")
            assert any(x.name == "buscar_trabajo" for x in (await s.list_prompts()).prompts)
            assert "empleos-tech://empresas" in {str(x.uri) for x in (await s.list_resources()).resources}


def test_servidor_por_stdio():
    anyio.run(_sesion)
