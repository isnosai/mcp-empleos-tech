"""Títulos reales vistos en los portales (dic. 2026), con el área, el nivel y la relevancia esperados."""

import pytest

from empleos_tech.textos import area_de, limpiar_titulo, nivel_de, relevancia_colombia

CASOS = [
    ("Senior Backend Engineer — ClarOps (Remote, LATAM)", "backend", "senior"),
    ("Senior Data Scientist – Risk Modeling (Senior Data Scientist – Modelado de Riesgos) - Hybrid", "datos", "senior"),
    ("QA Automation Lead (Líder de Automatización de QA) - Remote First", "qa", "lider"),
    ("Senior AI Engineer - Internal Solutions", "ia_ml", "senior"),
    ("Head of People - AI Platform (Bogota)", "no_tech", "gerencia"),
    ("Sales Development Representative (AI & Automation) - Bogotá", "no_tech", None),
    ("Growth Designer (AI Focused) - Bogotá (Hybrid)", "diseno", None),
    ("Product Designer, Design Systems (Diseñador de Producto, Sistemas de Diseño)", "diseno", None),
    ("Global Head of Product Marketing (AI-Native)", "no_tech", "gerencia"),
    ("[Job-31837] Master DataOps, Colombia", "datos", None),
    ("206. Middle QE (Quality Engineer)", "qa", "semi_senior"),
    ("Senior Database Reliability Engineer", "devops_sre", "senior"),
    ("Data Scientist IC2", "datos", "semi_senior"),
    ("Product Manager", "producto", None),
    ("Senior Product Manager - Credit", "producto", "senior"),
    ("Engineering Manager, Payments", "gestion_tech", "gerencia"),
    ("Lead Generation Specialist", "no_tech", None),
    ("Business Analyst Career Opportunities at Dev.Pro - 01", "no_tech", None),
    ("Sr Data Engineer ( Snowflake )", "datos", "senior"),
    ("Analytics Engineer (Python & SQL) – FinOps", "datos", None),
    ("Desarrollador(a) Backend Java Semi Senior", "backend", "semi_senior"),
    ("Practicante de Analítica", "datos", "practicante"),
    ("Customer Success Manager - Colombia", "no_tech", None),
    ("iOS Engineer", "movil", None),
    ("Practicante de Ingeniería Industrial – Operaciones y Customer Support", "no_tech", "practicante"),
    ("Staff Software Engineer – Remote First", "ingenieria", "lider"),
]


@pytest.mark.parametrize("titulo,area,nivel", CASOS)
def test_titulos(titulo, area, nivel):
    assert area_de(titulo) == area
    assert nivel_de(titulo) == nivel


def test_limpieza_y_paises():
    assert limpiar_titulo("204. Senior Data Engineer") == "Senior Data Engineer"
    assert limpiar_titulo("[Job - 32939] Data Engineer") == "Data Engineer"
    assert relevancia_colombia(["Chile, Remote"], titulo="Software Engineer II (Chile)")[0] is None
    assert relevancia_colombia(["Colombia, Remote"], titulo="Software Engineer II (Colombia)")[0] == "colombia"
    assert relevancia_colombia(["Mexico City, CDMX"], titulo="Senior Engineer - Latam")[0] is None
    assert relevancia_colombia(["Remote"], titulo="Senior Engineer - Latam")[0] == "latam_remoto"
    assert relevancia_colombia(["Supervisor"], titulo="Supervisor de campo Bogotá/Cali")[1] == ["Bogotá", "Cali"]
