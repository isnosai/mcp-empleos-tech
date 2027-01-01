from empleos_tech.textos import (
    anos_experiencia, area_de, ciudades_en, html_a_texto, idioma_de, modalidad_de, nivel_de, normalizar_habilidad,
    relevancia_colombia, requisitos_de,
)


def test_ciudades_y_relevancia():
    assert ciudades_en("Bogota D.C. / DC / Colombia; Mexico City") == ["Bogotá"]
    assert ciudades_en("Medellin, Antioquia") == ["Medellín"]
    assert ciudades_en("San Diego, California") == []
    assert ciudades_en("Yerevan, Armenia") == []
    assert relevancia_colombia(["Remote - LATAM"])[0] == "latam_remoto"
    assert relevancia_colombia(["Remote"], ["CO"])[0] == "colombia"
    assert relevancia_colombia(["Mexico City"], ["MX"])[0] is None
    assert relevancia_colombia(["US (Remote)"])[0] is None
    assert relevancia_colombia(["Pereira, Risaralda"]) == ("colombia", ["Pereira"])


def test_area_y_nivel():
    assert area_de("Senior Data Engineer") == "datos"
    assert area_de("Machine Learning Engineer") == "ia_ml"
    assert area_de("Account Executive") == "no_tech"
    assert area_de("Sales Engineer") == "no_tech"
    assert area_de("Desarrollador(a) Frontend Semi Senior") == "frontend"
    assert area_de("Product Manager, Pagos") == "producto"
    assert area_de("Site Reliability Engineer") == "devops_sre"
    assert area_de("Product Designer") == "diseno"
    assert nivel_de("Desarrollador Semi Senior") == "semi_senior"
    assert nivel_de("Sr. Backend Engineer") == "senior"
    assert nivel_de("Staff Engineer") == "lider"
    assert nivel_de("Engineering Manager") == "gerencia"
    assert nivel_de("Practicante de datos") == "practicante"
    assert nivel_de("Backend Engineer") is None


def test_modalidad_idioma_y_textos():
    assert modalidad_de("Hybrid", []) == "hibrido"
    assert modalidad_de(None, ["Backend Engineer (Remote, LATAM)"]) == "remoto"
    assert modalidad_de("unspecified", ["Bogotá"]) == "sin_dato"
    assert idioma_de("We are looking for an engineer with experience in the cloud and you will") == "en"
    assert idioma_de("Buscamos una persona con experiencia en la nube para el equipo de datos") == "es"
    assert html_a_texto("&lt;p&gt;Hola &amp;amp; chao&lt;/p&gt;") == "Hola & chao"
    assert anos_experiencia("3+ years of experience; ideally 5 years") == 3
    assert anos_experiencia("Mínimo 2 años de experiencia") == 2
    assert normalizar_habilidad("postgres") == "PostgreSQL"
    assert normalizar_habilidad("Inglés B2") == "Inglés"
    assert normalizar_habilidad("k8s") == "Kubernetes"
    reqs = requisitos_de("About\nRequirements\n- 5+ years of experience with Python\n- Experience with Airflow and dbt\nBenefits:\nGym")
    assert reqs[0].startswith("5+ years")


def test_pais_en_titulo_y_salario_en_texto():
    from empleos_tech.textos import salario_en_texto, titulo_es_de_otro_pais
    assert titulo_es_de_otro_pais("Software Engineer II (Chile)")
    assert titulo_es_de_otro_pais("Implementation Specialist - US")
    assert not titulo_es_de_otro_pais("Senior Software Engineer (Colombia)")
    assert not titulo_es_de_otro_pais("Data Engineer (LATAM)")
    assert not titulo_es_de_otro_pais("Bus Engineer")
    assert relevancia_colombia(["Bogotá, Colombia"], titulo="Software Engineer II (Chile)")[0] is None
    assert salario_en_texto("the compensation range is $5,000 - $9,500 USD per month.") == "$5,000 - $9,500 USD al mes"
    assert salario_en_texto("Salario: COP 8.000.000 a COP 10.000.000 mensuales").startswith("COP 8.000.000 a COP 10.000.000")
    assert salario_en_texto("We raised $20M - $30M in funding") is None


def test_ronda_dos():
    from empleos_tech.textos import area_de, habilidades_en, salario_en_texto
    assert salario_en_texto("Salary of COP 6,000,000 + annual bonus") == "COP 6,000,000 al mes"
    assert salario_en_texto("Compensation: 4k-6k USD per month") == "4k-6k USD al mes"
    assert area_de("QA, Customer Success Manager") == "no_tech"
    assert area_de("Controllership Analyst (Special Cases, Data)") == "no_tech"
    assert area_de("Senior Software Engineer (AI-Native)") == "ingenieria"
    assert habilidades_en("payment rails and guardrails, philanthropic work at CI&T") == []
    assert {"Ruby", "CI/CD"} <= set(habilidades_en("Ruby on Rails, GitLab CI"))


def test_sin_tildes_rapido_igual_al_original():
    import unicodedata
    from empleos_tech.textos import sin_tildes

    def original(x):
        x = unicodedata.normalize("NFKD", x or "")
        return "".join(c for c in x if not unicodedata.combining(c)).lower()
    muestras = ["", None, "Ingeniería de Datos en BOGOTÁ", "Señor Ñandú", "Data Engineer (LATAM)", "ﬁnanzas ①",
                "Crème brûlée 🚀 über", "e\u0301", "Ελληνικά ΆΈ", "İstanbul", "日本語テキスト"]
    for m in muestras:
        assert sin_tildes(m) == original(m), m
