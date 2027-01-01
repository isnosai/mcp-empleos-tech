"""Tercera ronda de QA: consultas como las escribe la gente, niveles, tipeo, años y habilidades implícitas."""
from empleos_tech.fuentes import PARSERS, ErrorFuente, _construir
from empleos_tech.indice import FuenteInstantanea, _distancia_1, _terminos, encaje
from empleos_tech.textos import anos_experiencia, area_de, habilidades_en, niveles_en_titulo

E = {"nombre": "Acme", "slug": "acme"}


def test_niveles_y_frases_salen_de_la_consulta():
    grupos, mods, ciudad, niveles = _terminos("data scientist senior Medellín remoto")
    assert niveles == ["senior"] and mods == ["remoto"] and ciudad == "Medellín"
    assert [g[0][0] for g in grupos] == ["data", "scientist"]
    _, _, _, niveles = _terminos("junior frontend sin experiencia")
    assert niveles == ["junior"]
    grupos, *_ = _terminos("machine learning engineer")
    assert grupos[0][0][0] == "ml"
    grupos, *_ = _terminos("trabajos para alguien que sabe SQL y Excel que pague en dólares")
    assert [g[0][0] for g in grupos] == ["sql", "excel"]


def test_tipeo_en_habilidad_junto_a_otras_palabras():
    grupos, _, _, niveles = _terminos("senior data scientist pyton")
    assert niveles == ["senior"] and grupos[-1][0] == ["python"]


def test_ia_solo_cuenta_en_el_titulo():
    grupos, *_ = _terminos("ia")
    assert grupos[0][1] is True


def test_errores_de_tipeo():
    assert _distancia_1("pyton", "python") and _distancia_1("desarollador", "desarrollador")
    assert _distancia_1("pytohn", "python") and not _distancia_1("java", "javascript")


def test_niveles_del_titulo():
    assert niveles_en_titulo("Junior/Semi-Senior Back-End Developer") == {"junior", "semi_senior"}
    assert niveles_en_titulo("Sr. Data Scientist") == {"senior"}


def test_anos_de_experiencia():
    assert anos_experiencia("3+ years of experience; ideally 5 years") == 3
    assert anos_experiencia("Minimum 1 year in a similar role. 5+ years of software engineering experience") == 5
    assert anos_experiencia("We have 10 years in the market. 3+ years of experience in Python") == 3


def test_habilidades_sin_ruido():
    assert "Swift" not in habilidades_en("We process SWIFT transfers and ACH payments")
    assert "Swift" in habilidades_en("iOS engineer with Swift and SwiftUI")
    v = _construir(E, "greenhouse", "1", "Software Architect", "https://x", "", ["Bogotá"], [], None, "Prod_Spark", "", None, None, "Java")
    assert "Spark" not in v.habilidades


def test_areas_corregidas():
    assert area_de("Instructional Designer") == "no_tech"
    assert area_de("Quality Assurance (Support)") == "no_tech"
    assert area_de("IT Operations Intern") != "no_tech"


def test_encaje_con_implicaciones_y_anos():
    v = _construir(E, "greenhouse", "2", "Backend Engineer", "https://x", "", ["Bogotá"], [], None, "", "", None, None,
                   "Requirements: 5+ years of experience with SQL and JavaScript. English required.")
    r = encaje(v, ["PostgreSQL", "Node.js"], 3)
    assert "SQL" in r["coinciden"] and "JavaScript" in r["coinciden"]
    assert "aviso_anos" in r and "5" in r["aviso_anos"]
    assert "aviso_anos" not in encaje(v, ["SQL"], 6)


def test_una_vacante_mala_no_tumba_el_portal():
    datos = {"jobs": [None, {"id": 1, "title": "Data Engineer", "location": "texto raro"},
                      {"id": 2, "title": "Backend Engineer", "location": {"name": "Bogotá"}, "absolute_url": "https://x"}]}
    vs = PARSERS["greenhouse"](E, datos)
    assert [v.titulo for v in vs] == ["Backend Engineer"]
    try:
        PARSERS["lever"](E, {"ok": False})
        raise AssertionError("debía fallar")
    except ErrorFuente:
        pass


def test_instantanea_no_llama_a_los_portales(tmp_path):
    f = FuenteInstantanea(str(tmp_path / "no-existe.json"))
    try:
        f.preguntas_greenhouse("acme", "1")
        raise AssertionError("debía fallar")
    except ErrorFuente as e:
        assert "instantánea" in str(e)
