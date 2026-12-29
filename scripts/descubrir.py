"""Prueba nombres de empresas en los cuatro portales públicos y dice cuáles tienen vacantes tech para Colombia.

Uso: python scripts/descubrir.py candidatas.txt salida.json
Lee solo las APIs públicas de listado (GET), con el mismo User-Agent y robots.txt del servidor, y espera entre llamadas.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from empleos_tech.fuentes import ErrorFuente, Lector, PARSERS, url_tablero


def variantes(nombre: str) -> list[str]:
    t = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "", t)
    guion = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return list(dict.fromkeys([base, guion]))


def probar(lector: Lector, ats: str, nombre: str) -> dict | None:
    for slug in variantes(nombre):
        e = {"nombre": nombre, "ats": ats, "slug": slug}
        try:
            datos, _ = lector.leer_json(url_tablero(ats, slug), usar_cache=False)
            vs = PARSERS[ats](e, datos)
        except (ErrorFuente, Exception):
            continue
        if not vs:
            continue
        co = [v for v in vs if v.relevancia and v.area != "no_tech"]
        return {"nombre": nombre, "ats": ats, "slug": slug, "total": len(vs), "tech_colombia": len(co),
                "ciudades": sorted({c for v in co for c in v.ciudades}), "ejemplos": [v.titulo for v in co[:3]]}
    return None


def main() -> int:
    nombres = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip() and not l.startswith("#")]
    lector = Lector(ttl_horas=0)
    tareas = [(ats, n) for ats in ("greenhouse", "lever", "ashby", "workable") for n in nombres]
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = [r for r in ex.map(lambda t: probar(lector, *t), tareas) if r]
    res.sort(key=lambda r: -r["tech_colombia"])
    json.dump(res, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in res:
        print(f"{r['ats']:<10} {r['slug']:<22} {r['tech_colombia']:>3} tech Colombia de {r['total']:>4}  {', '.join(r['ciudades'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
