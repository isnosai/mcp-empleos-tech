import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_tablas_de_la_pagina_al_dia():
    spec = importlib.util.spec_from_file_location("tablas_web", RAIZ / "scripts" / "tablas_web.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert (RAIZ / "demo" / "tablas.js").read_text("utf-8") == m.contenido(), "Corre: python scripts/tablas_web.py"
