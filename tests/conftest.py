import json
from pathlib import Path

import os

import pytest

os.environ.setdefault("EMPLEOS_TECH_HOY", "2026-12-28")

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def empresas():
    return json.loads((FIX / "empresas-prueba.json").read_text("utf-8"))


@pytest.fixture
def indice(empresas):
    from empleos_tech.indice import FuenteLocal, Indice
    return Indice(FuenteLocal(FIX), empresas)
