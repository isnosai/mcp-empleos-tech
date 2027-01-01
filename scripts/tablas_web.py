"""Genera demo/tablas.js con las tablas del buscador de indice.py, para que la página y el MCP busquen igual.

Uso: python scripts/tablas_web.py   (la prueba tests/test_tablas_web.py avisa si quedó desactualizado)
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from empleos_tech import indice, textos  # noqa: E402


def contenido() -> str:
    tablas = {
        "STOP": sorted(indice.STOPWORDS), "NIVEL": indice.NIVEL_DE_PALABRA, "FRASES": indice.FRASES,
        "SIN": indice.SINONIMOS, "SOLO_TITULO": sorted(indice.SOLO_TITULO),
        "GENERICOS": {k: sorted(v) for k, v in indice.GENERICOS.items()}, "MODALIDAD": indice.PALABRAS_MODALIDAD,
        "USD": sorted(indice.MONEDA_USD), "SALARIO": sorted(indice.PALABRAS_SALARIO), "AREA": indice.AREA_DE_PALABRA,
        "HABILIDADES": indice.VOCABULARIO_HABILIDADES, "CIUDADES": textos.CIUDADES, "ALIAS_CIUDAD": textos._ALIAS_CIUDAD, "DIAS_ANTIGUA": indice.DIAS_ANTIGUA,
    }
    return ("// Generado por scripts/tablas_web.py desde src/empleos_tech/indice.py. No lo edites a mano.\n"
            "(function (raiz) {\n  const T = " + json.dumps(tablas, ensure_ascii=False, sort_keys=True) + ";\n"
            "  raiz.EmpleosTablas = T;\n  if (typeof module !== \"undefined\") module.exports = T;\n"
            "})(typeof window !== \"undefined\" ? window : globalThis);\n")


if __name__ == "__main__":
    (RAIZ / "demo" / "tablas.js").write_text(contenido(), encoding="utf-8")
    print("demo/tablas.js listo")
