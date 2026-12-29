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
    assert {v["id"] for v in indice.buscar(ciudad="medellin")["vacantes"]} == {"lv:lumen:aaaa-1"}
    assert {v["id"] for v in indice.buscar(ciudad="Barranquilla")["vacantes"]} == {"wk:tropico:ABC123"}
    rem = {v["id"] for v in indice.buscar(ciudad="remoto")["vacantes"]}
    assert {"gh:acmeco:113", "ab:nubeco:ab-3", "lv:lumen:aaaa-1"} <= rem
    assert all(v["relevancia"] == "colombia" for v in indice.buscar(incluir_latam_remoto=False)["vacantes"])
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
    assert m["vacantes_tech"] == 7 and m["publican_salario_pct"] == 43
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
