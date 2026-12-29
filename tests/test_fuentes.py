import json
import urllib.error

import pytest

from empleos_tech.fuentes import ErrorFuente, Lector, parse_ashby, parse_greenhouse, parse_lever, parse_workable

from conftest import FIX

E = {"nombre": "X", "slug": "x"}


def _j(n):
    return json.loads((FIX / n).read_text("utf-8"))


def test_greenhouse():
    vs = {v.id: v for v in parse_greenhouse(E, _j("greenhouse-acmeco.json"))}
    v = vs["gh:x:111"]
    assert v.relevancia == "colombia" and v.ciudades == ["Bogotá"] and v.modalidad == "hibrido" and v.area == "datos"
    assert v.nivel == "senior" and v.idioma == "en" and v.pide_ingles and v.anos_experiencia == 5
    assert {"Python", "SQL", "Airflow", "dbt", "Snowflake", "AWS", "Docker"} <= set(v.habilidades)
    assert "&lt;" not in v.descripcion and "Requirements" in v.descripcion
    r = vs["gh:x:113"]
    assert r.relevancia == "latam_remoto" and r.modalidad == "remoto" and r.contratista and r.salario == "4,000 - 6,000 USD"
    assert r.url == "https://acme.careers/jobs/113"
    assert vs["gh:x:114"].relevancia is None
    assert vs["gh:x:112"].area == "no_tech"


def test_lever():
    vs = {v.id: v for v in parse_lever(E, _j("lever-lumen.json"))}
    v = vs["lv:x:aaaa-1"]
    assert v.ciudades == ["Medellín", "Bogotá"] and v.modalidad == "remoto" and v.idioma == "es"
    assert v.salario == "9,000,000 - 12,000,000 COP al mes" and v.url_postular.endswith("/apply")
    assert v.nivel == "semi_senior" and v.area == "frontend" and "Cypress" in " ".join(v.habilidades)
    assert v.publicada.startswith("2025") or v.publicada.startswith("2026")
    ml = vs["lv:x:aaaa-3"]
    assert ml.relevancia == "colombia" and ml.area == "ia_ml" and {"PyTorch", "MLOps", "LLMs", "RAG"} <= set(ml.habilidades)


def test_ashby():
    vs = {v.id: v for v in parse_ashby(E, _j("ashby-nubeco.json"))}
    assert "ab:x:ab-2" not in vs  # no listada
    pm = vs["ab:x:ab-1"]
    assert pm.ciudades == ["Bogotá", "Cali"] and pm.salario == "COP 14M - 18M" and pm.modalidad == "hibrido" and pm.area == "producto"
    sre = vs["ab:x:ab-3"]
    assert sre.relevancia == "latam_remoto" and sre.modalidad == "remoto" and "Terraform" in sre.habilidades


def test_workable_deduplica():
    vs = parse_workable(E, _j("workable-tropico.json"))
    assert len(vs) == 2
    qa = [v for v in vs if v.id == "wk:x:ABC123"][0]
    assert qa.ciudades == ["Barranquilla"] and qa.modalidad == "remoto" and "Guadalajara" in qa.ubicacion
    assert [v for v in vs if v.id == "wk:x:DEF456"][0].relevancia is None


def test_lector_cache_robots_y_errores(tmp_path):
    llamadas = []

    def abrir(url):
        llamadas.append(url)
        if url.endswith("robots.txt"):
            return b"User-agent: *\nDisallow: /privado\n"
        if "falla" in url:
            raise urllib.error.HTTPError(url, 404, "no", {}, None)
        return json.dumps({"jobs": []}).encode()

    lec = Lector(cache_dir=tmp_path, ttl_horas=1, abrir=abrir)
    datos, _ = lec.leer_json("https://ejemplo.co/v1/boards/a/jobs")
    assert datos == {"jobs": []}
    lec.leer_json("https://ejemplo.co/v1/boards/a/jobs")
    assert sum(1 for u in llamadas if "boards/a" in u) == 1  # segunda vez, caché
    assert sum(1 for u in llamadas if "robots" in u) == 1
    with pytest.raises(ErrorFuente, match="robots"):
        lec.leer_json("https://ejemplo.co/privado/x")
    with pytest.raises(ErrorFuente, match="404"):
        lec.leer_json("https://ejemplo.co/falla")
    assert not any("privado" in u for u in llamadas)


def test_user_agent_no_lleva_datos_personales():
    from empleos_tech.fuentes import USER_AGENT
    assert USER_AGENT.startswith("isnos-mcp-empleos-tech/") and "@" not in USER_AGENT


def test_lever_salario_de_relleno():
    j = [{"id": "z", "text": "Data Engineer", "hostedUrl": "u", "categories": {"location": "Bogotá"}, "salaryRange": {"min": 1, "max": 1, "currency": "USD", "interval": "per-month-salary"},
          "salaryDescriptionPlain": "About Us\nWe build software. " * 30}]
    assert parse_lever(E, j)[0].salario is None
