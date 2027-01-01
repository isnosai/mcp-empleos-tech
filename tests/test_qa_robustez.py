"""Casos que encontró la ronda de QA: configuración rota, instantáneas que fallan y entradas raras."""

import json

import anyio
import pytest

from empleos_tech.cli import main as cli
from empleos_tech.fuentes import ErrorFuente, Lector, Vacante, ttl_horas_env
from empleos_tech.indice import FuenteInstantanea, Indice, cargar_empresas, encaje
from empleos_tech.textos import normalizar_ciudad


@pytest.mark.parametrize("valor", ["abc", "", "   ", "-1", "nan", "inf"])
def test_ttl_invalido_usa_el_de_defecto(monkeypatch, valor):
    monkeypatch.setenv("EMPLEOS_TECH_TTL_HORAS", valor)
    assert ttl_horas_env() == 6.0
    assert Lector().ttl_s == 6 * 3600


def test_ttl_valido(monkeypatch):
    monkeypatch.setenv("EMPLEOS_TECH_TTL_HORAS", "0.5")
    assert ttl_horas_env() == 0.5


def test_empresas_extra_en_lista_y_con_basura(tmp_path):
    ruta = tmp_path / "extra.json"
    ruta.write_text(json.dumps([{"ats": "lever", "slug": "nueva", "nombre": "Nueva"}, "hola", 3, {"ats": "lever", "slug": 5},
                                {"ats": "lever", "slug": "nueva"}]), "utf-8")
    d = cargar_empresas(str(ruta))
    nuevas = [e for e in d["empresas"] if e["slug"] == "nueva"]
    assert len(nuevas) == 1 and nuevas[0]["nombre"] == "Nueva"


@pytest.mark.parametrize("contenido", [None, "no es json", ""])
def test_empresas_extra_ilegible_no_tumba(tmp_path, contenido):
    ruta = tmp_path / "extra.json"
    if contenido is not None:
        ruta.write_text(contenido, "utf-8")
    d = cargar_empresas(str(ruta))
    assert len(d["empresas"]) > 10
    assert any("EMPLEOS_TECH_EMPRESAS_EXTRA" in a for a in d["avisos_config"])


def test_empresas_propia_ilegible_usa_la_incluida(tmp_path, monkeypatch):
    ruta = tmp_path / "propia.json"
    ruta.write_text("{roto", "utf-8")
    monkeypatch.setenv("EMPLEOS_TECH_EMPRESAS", str(ruta))
    d = cargar_empresas()
    assert len(d["empresas"]) > 10 and d["avisos_config"]
    ruta.write_text(json.dumps({"empresas": [{"nombre": "Sin ats"}, {"ats": "lever", "slug": "ok", "nombre": None}]}), "utf-8")
    d = cargar_empresas()
    assert d["empresas"] == [{"ats": "lever", "slug": "ok", "nombre": "ok"}]
    Indice(FuenteInstantanea(str(tmp_path / "x.json")), d)  # no revienta


INSTANTANEA = {"generado": "2026-12-28T00:00:00+00:00", "empresas": {"greenhouse:acmeco": {"leido_en": "2026-12-28T00:00:00+00:00"}},
               "vacantes": [{"id": "gh:acmeco:1", "empresa": "AcmeCo", "empresa_slug": "acmeco", "ats": "greenhouse",
                             "titulo": "Data Engineer", "url": "u", "url_postular": "u", "ubicacion": "Bogotá", "ciudades": ["Bogotá"],
                             "relevancia": "colombia", "modalidad": "remoto", "area": "datos", "nivel": "senior",
                             "publicada": "2026-12-20T00:00:00+00:00", "habilidades": ["Python"]}]}


class LectorFalso:
    def __init__(self, falla=False):
        self.llamadas, self.falla = 0, falla

    def leer_json(self, url, usar_cache=True):
        self.llamadas += 1
        if self.falla:
            raise ErrorFuente("sin conexión (prueba)")
        return json.loads(json.dumps(INSTANTANEA)), "x"


def test_instantanea_https_que_falla_se_pide_una_vez(empresas):
    lector = LectorFalso(falla=True)
    i = Indice(FuenteInstantanea("https://ejemplo.invalid/v.json", lector), empresas)
    r = i.buscar()
    assert r["total"] == 0 and lector.llamadas == 1
    assert all("instantánea" in a for a in r["avisos"])


def test_actualizar_vuelve_a_leer_la_instantanea(empresas):
    lector = LectorFalso()
    fuente = FuenteInstantanea("https://ejemplo.invalid/v.json", lector)
    i = Indice(fuente, empresas)
    i.cargar()
    assert lector.llamadas == 1
    fuente._leida_en = 0  # pasó el minuto
    i.cargar(refrescar=True)
    assert lector.llamadas == 2


def test_refrescar_con_error_no_borra_lo_que_habia(empresas):
    lector = LectorFalso()
    fuente = FuenteInstantanea("https://ejemplo.invalid/v.json", lector)
    i = Indice(fuente, empresas)
    i.cargar()
    assert "gh:acmeco:1" in i.vacantes
    fuente._datos, fuente._leida_en, lector.falla = None, 0, True
    avisos = i.cargar(refrescar=True)
    assert "gh:acmeco:1" in i.vacantes
    assert any("datos anteriores" in a for a in avisos)


def test_instantanea_malformada(tmp_path, empresas):
    ruta = tmp_path / "v.json"
    for contenido in ["", "[1, 2]", '{"empresas": "x"}', json.dumps(INSTANTANEA)[:50]]:
        ruta.write_text(contenido, "utf-8")
        r = Indice(FuenteInstantanea(str(ruta)), empresas).buscar()
        assert r["total"] == 0 and "no pude leer la instantánea" in r["avisos"][0]


def test_ciudad_con_puntuacion():
    assert normalizar_ciudad("Bogotá, D.C.") == "Bogotá"
    assert normalizar_ciudad("BOGOTÁ D.C.") == "Bogotá"
    assert normalizar_ciudad("Medellín.") == "Medellín"
    assert normalizar_ciudad("Narnia") is None


def test_mercado_avisa_ciudad_desconocida(indice):
    m = indice.mercado("Narnia")
    assert any("Narnia" in a for a in m.get("avisos", []))
    assert not any("Bogotá" in a for a in indice.mercado("Bogotá").get("avisos", []))


def test_encaje_no_dice_que_el_ingles_no_lo_piden():
    v = Vacante(id="gh:a:1", empresa="A", empresa_slug="a", ats="greenhouse", titulo="Data Engineer", url="u", url_postular="u",
                ubicacion="Bogotá", ciudades=["Bogotá"], relevancia="colombia", modalidad="remoto", area="datos", nivel="senior",
                pide_ingles=True, habilidades=["Python", "Inglés"])
    assert "Inglés" not in encaje(v, ["Python", "inglés B2"])["tus_habilidades_que_no_pide"]


def test_comparar_sin_repetidas_y_con_espacios(indice):
    r = indice.comparar(["gh:acmeco:111", " gh:acmeco:111 ", "gh:acmeco:111"])
    assert len(r["vacantes"]) == 1 and "no_encontradas" not in r


def test_actualizar_avisa_empresa_desconocida(indice):
    from empleos_tech import server
    server._estado["i"] = indice
    try:
        r = anyio.run(lambda: server.actualizar_vacantes(["zzz-no-existe"]))
    finally:
        server._estado.clear()
    assert any("zzz-no-existe" in a for a in r["avisos"])


@pytest.mark.parametrize("args", [["buscar", "--limite", "-5"], ["buscar", "--dias", "0"], ["buscar", "--area", "nope"]])
def test_cli_rechaza_argumentos_invalidos(args):
    with pytest.raises(SystemExit) as e:
        cli(args)
    assert e.value.code == 2
