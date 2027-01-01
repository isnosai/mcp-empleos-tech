"""Prueba de carga: un refresco lento no frena las búsquedas, los refrescos a la vez no releen todo y
las búsquedas simultáneas no se pisan."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from empleos_tech.fuentes import parse_greenhouse
from empleos_tech.indice import Indice

EMPRESAS = {"empresas": [{"nombre": f"E{k}", "ats": "greenhouse", "slug": f"e{k}"} for k in range(4)]}
DATOS = {"jobs": [
    {"id": 1, "title": "Software Engineer II (Colombia)", "absolute_url": "u1", "location": {"name": "Colombia, Remote"},
     "first_published": "2026-12-20T00:00:00Z", "content": ""},
    {"id": 2, "title": "Software Engineer II (LATAM)", "absolute_url": "u2", "location": {"name": "Latin America"},
     "first_published": "2026-12-20T00:00:00Z", "content": ""},
]}


class Fuente:
    def __init__(self):
        self.llamadas = 0
        self.frenar = None  # threading.Event: los refrescos esperan hasta que se suelte
        self._l = threading.Lock()

    def tablero(self, e, usar_cache=True):
        with self._l:
            self.llamadas += 1
        if not usar_cache and self.frenar is not None:
            self.frenar.wait(10)
        time.sleep(0.02)
        return parse_greenhouse(e, DATOS), "2026-12-28T00:00:00+00:00"


def test_refresco_lento_no_frena_busquedas():
    f = Fuente()
    i = Indice(f, EMPRESAS)
    i.cargar()
    f.frenar = threading.Event()
    t = threading.Thread(target=lambda: i.cargar(refrescar=True))
    t.start()
    try:
        time.sleep(0.1)
        inicio = time.time()
        r = i.buscar("engineer")
        assert time.time() - inicio < 1 and r["total"] == 4
    finally:
        f.frenar.set()
        t.join()


def test_datos_vencidos_no_esperan_a_la_lectura_en_curso():
    f = Fuente()
    i = Indice(f, EMPRESAS)
    i.cargar()
    i.ttl_s = 0  # todo vencido: la primera llamada relee, las demás responden con la copia anterior
    f.frenar = threading.Event()
    t = threading.Thread(target=lambda: i.cargar(refrescar=True))
    t.start()
    try:
        time.sleep(0.1)
        inicio = time.time()
        r = i.buscar("engineer")
        assert time.time() - inicio < 1 and r["total"] == 4 and any("lectura anterior" in a for a in r["avisos"])
    finally:
        f.frenar.set()
        t.join()


def test_refrescos_simultaneos_se_juntan():
    f = Fuente()
    i = Indice(f, EMPRESAS)
    i.cargar()
    f.llamadas = 0
    with ThreadPoolExecutor(10) as ex:
        list(ex.map(lambda _: i.cargar(refrescar=True), range(10)))
    assert f.llamadas <= 2 * len(EMPRESAS["empresas"])  # antes: 10 refrescos completos (40 lecturas)
    f.llamadas = 0
    i.cargar(refrescar=True)  # uno pedido después sí vuelve a leer
    assert f.llamadas == len(EMPRESAS["empresas"])


def test_busquedas_simultaneas_no_pisan_otros_ids():
    i = Indice(Fuente(), EMPRESAS)
    i.cargar()
    guardada = i.vacantes["gh:e0:1"]

    def una(k):
        con_latam = k % 2 == 0
        r = i.buscar("engineer", incluir_latam_remoto=con_latam)
        esperado = (lambda v: [v["id"][:-1] + "2"]) if con_latam else (lambda v: None)
        return all(v.get("otros_ids") == esperado(v) for v in r["vacantes"]) and r["total"] == 4

    with ThreadPoolExecutor(16) as ex:
        assert all(ex.map(una, range(400)))
    assert guardada.otros_ids == []  # el objeto del índice no se modifica


def test_fechas_mientras_crece_el_estado():
    i = Indice(Fuente(), EMPRESAS)
    fin = threading.Event()

    def crecer():
        k = 0
        while not fin.is_set():
            i.estado[f"x{k}@greenhouse"] = {"leido_en": "2026-12-28", "cargado_en": 0}
            k += 1
            if k % 500 == 0:
                i.estado.clear()
    t = threading.Thread(target=crecer)
    t.start()
    try:
        for _ in range(3000):
            i.fechas()  # antes: RuntimeError dictionary changed size during iteration
    finally:
        fin.set()
        t.join()
