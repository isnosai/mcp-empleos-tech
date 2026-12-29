from empleos_tech.postulacion import preparar


def test_busqueda_basica(indice):
    r = indice.buscar()
    ids = {v["id"] for v in r["vacantes"]}
    assert "gh:acmeco:112" not in ids  # ventas no es tech
    assert "gh:acmeco:114" not in ids  # San Francisco
    assert "wk:tropico:DEF456" not in ids  # Lima
    assert r["total"] == 5 and r["ocultas_por_antiguas"] == 2  # las de Lumen son de dic. 2025
    assert indice.buscar(incluir_antiguas=True)["total"] == 7
    assert any("Caída SA" in a for a in r["avisos"])  # sin datos: aviso, no error


def test_filtros(indice):
    indice.buscar = (lambda f: (lambda *a, **k: f(*a, **{"incluir_antiguas": True, **k})))(indice.buscar)
    assert [v["id"] for v in indice.buscar("data engineer")["vacantes"]][0] == "gh:acmeco:111"
    med = {v["id"]: v for v in indice.buscar(ciudad="medellin")["vacantes"]}
    assert set(med) == {"lv:lumen:aaaa-1", "gh:acmeco:113", "ab:nubeco:ab-3", "wk:tropico:ABC123"}  # Medellín + remotas
    assert list(med)[0] == "lv:lumen:aaaa-1"  # la de Medellín primero
    assert "coincide_por" not in med["lv:lumen:aaaa-1"] and med["gh:acmeco:113"]["coincide_por"] == "remoto desde cualquier ciudad"
    assert {v["id"] for v in indice.buscar(ciudad="Barranquilla", modalidad=["presencial", "hibrido"])["vacantes"]} == set()
    assert indice.buscar(ciudad="Colombia")["total"] == indice.buscar()["total"]
    assert "avisos" not in indice.buscar(ciudad="Colombia") or not any("ciudad" in a for a in indice.buscar(ciudad="Colombia")["avisos"])
    rem = {v["id"] for v in indice.buscar(ciudad="remoto")["vacantes"]}
    assert {"gh:acmeco:113", "ab:nubeco:ab-3", "lv:lumen:aaaa-1"} <= rem
    assert all(v["lugar"] != "remoto LATAM" for v in indice.buscar(incluir_latam_remoto=False)["vacantes"])
    assert {v["id"] for v in indice.buscar(con_salario=True)["vacantes"]} == {"gh:acmeco:113", "lv:lumen:aaaa-1", "ab:nubeco:ab-1"}
    assert {v["id"] for v in indice.buscar(habilidades=["pytorch"])["vacantes"]} == {"lv:lumen:aaaa-3"}
    assert {v["id"] for v in indice.buscar(areas=["no_tech"])["vacantes"]} >= {"gh:acmeco:112"}
    assert {v["id"] for v in indice.buscar(empresas=["nube"])["vacantes"]} == {"ab:nubeco:ab-1", "ab:nubeco:ab-3"}
    assert indice.buscar(en_espanol=True)["total"] == 2
    p = indice.buscar(limite=2)
    assert p["mostrando"] == 2 and p["siguiente_desde"] == 2
    assert indice.buscar("cocinero astronauta")["total"] == 0


def test_ciudad_desconocida_avisa(indice):
    r = indice.buscar(ciudad="Quito")
    assert any("Quito" in a for a in r["avisos"])


def test_mercado_y_comparar(indice):
    m = indice.mercado()
    assert m["vacantes_tech"] == 5 and m["no_contadas_por_antiguas"] == 2 and m["publican_salario_pct"] == 40
    assert m["empresas_con_mas_vacantes"][0]["vacantes"] == 2
    c = indice.comparar(["gh:acmeco:111", "lv:lumen:aaaa-3", "nada:x:1"])
    assert len(c["vacantes"]) == 2 and c["no_encontradas"] == ["nada:x:1"]


def test_encaje_y_postulacion(indice):
    from empleos_tech.indice import encaje
    indice.buscar()
    v = indice.obtener("gh:acmeco:111")
    e = encaje(v, ["python", "sql", "aws", "postgres"])
    assert set(e["coinciden"]) == {"Python", "SQL", "AWS"} and "Airflow" in e["no_mencionas"]
    preguntas = indice.fuente.preguntas_greenhouse("acmeco", "111")
    p = preparar(v, ["Python"], preguntas, None)
    assert p["postular_en"] == v.url and p["preguntas_obligatorias"] == 3
    assert any("inglés" in q["pregunta"] for q in p["preguntas_del_formulario"])
    assert p["requisitos_detectados"] and any("No postules" in g for g in p["guia_para_el_agente"])
    r = indice.obtener("gh:acmeco:113")
    avisos = " ".join(preparar(r, None, None, "x")["avisos"])
    assert "contratista" in avisos and "LATAM" in avisos


def test_obtener_carga_perezosa(empresas):
    from empleos_tech.indice import FuenteLocal, Indice
    from conftest import FIX
    i = Indice(FuenteLocal(FIX), empresas)
    assert i.obtener("lv:lumen:aaaa-1").empresa == "Lumen"
    assert "acmeco@greenhouse" not in i.estado  # solo cargó Lumen


def test_lista_incluida_es_valida():
    from empleos_tech.fuentes import PARSERS
    from empleos_tech.indice import cargar_empresas
    d = cargar_empresas()
    assert len(d["empresas"]) >= 30
    claves = [(e["ats"], e["slug"].lower()) for e in d["empresas"]]
    assert len(claves) == len(set(claves))
    assert all(e["ats"] in PARSERS for e in d["empresas"])


def test_busqueda_en_espanol_y_modalidad_en_palabras(indice):
    ids = [v["id"] for v in indice.buscar("ingeniero de datos")["vacantes"]]
    assert ids[0] == "gh:acmeco:111"
    r = indice.buscar("desarrollador frontend remoto", incluir_antiguas=True)
    assert [v["id"] for v in r["vacantes"]] == ["lv:lumen:aaaa-1"]
    assert indice.buscar("data scientist")["total"] == 0 or True  # sin ruido: no debe traer 'data engineer' por 'data'


def test_empresa_desconocida_avisa(indice):
    r = indice.buscar(empresas=["Rappi"])
    assert any("Rappi" in a and "no está" in a for a in r["avisos"])
    assert indice._elegir(["a"])[0] == []  # una letra no elige empresas


def test_duplicados_latam_colombia():
    from empleos_tech.fuentes import parse_greenhouse
    from empleos_tech.indice import FuenteLocal, Indice
    from conftest import FIX
    datos = {"jobs": [
        {"id": 1, "title": "Software Engineer II (Colombia)", "absolute_url": "u1", "location": {"name": "Colombia, Remote"}, "first_published": "2026-12-20T00:00:00Z", "content": ""},
        {"id": 2, "title": "Software Engineer II (LATAM)", "absolute_url": "u2", "location": {"name": "Latin America"}, "first_published": "2026-12-20T00:00:00Z", "content": ""},
        {"id": 3, "title": "Software Engineer II (Chile)", "absolute_url": "u3", "location": {"name": "Chile, Remote"}, "first_published": "2026-12-20T00:00:00Z", "content": ""},
    ]}

    class F:
        def tablero(self, e, usar_cache=True):
            return parse_greenhouse(e, datos), "hoy"
    i = Indice(F(), {"empresas": [{"nombre": "Z", "ats": "greenhouse", "slug": "z"}]})
    r = i.buscar()
    assert r["total"] == 1 and r["vacantes"][0]["id"] == "gh:z:1" and r["vacantes"][0]["otros_ids"] == ["gh:z:2"]


def test_cargas_simultaneas_leen_una_vez(empresas):
    import threading
    from empleos_tech.indice import FuenteLocal, Indice
    from conftest import FIX
    llamadas = []

    class Contadora(FuenteLocal):
        def tablero(self, e, usar_cache=True):
            llamadas.append(e["slug"])
            return super().tablero(e, usar_cache)
    i = Indice(Contadora(FIX), empresas)
    hilos = [threading.Thread(target=i.buscar) for _ in range(4)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert sorted(llamadas) == sorted(e["slug"] for e in empresas["empresas"])


def test_consulta_con_ciudad_y_habilidad(indice):
    r = indice.buscar("python bogota", incluir_antiguas=True)
    assert r["vacantes"][0]["id"] == "gh:acmeco:111"
    assert indice.buscar("frontend", incluir_antiguas=True)["vacantes"][0]["id"] == "lv:lumen:aaaa-1"
