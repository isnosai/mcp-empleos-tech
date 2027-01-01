"""Uso en la terminal, sin cliente MCP: buscar, ver el mercado, verificar portales y exportar."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from .indice import Indice, exportar, exportar_web
from .textos import AREA_NOMBRES, NIVELES

MODALIDAD = {"remoto": "remoto", "hibrido": "híbrido", "presencial": "presencial", "sin_dato": ""}


def _linea(v: dict) -> str:
    mod = MODALIDAD.get(v["modalidad"], "")
    lugar = v["lugar"] + (f" ({mod})" if mod and mod not in v["lugar"] else "")
    partes = [f"{v['titulo']} · {v['empresa']}", lugar]
    if v.get("salario"):
        partes.append(v["salario"])
    d = v.get("dias_publicada")
    if d is not None:
        partes.append("hoy" if d == 0 else f"hace {d} d")
    return " — ".join(partes) + f"\n    {v['url']}"


def _positivo(x: str) -> int:
    n = int(x)
    if n < 1:
        raise argparse.ArgumentTypeError("debe ser 1 o más")
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="empleos-tech-demo", description="Vacantes tech en Colombia desde los portales públicos de las empresas.")
    sub = p.add_subparsers(dest="cmd")
    b = sub.add_parser("buscar", help="Buscar vacantes")
    b.add_argument("consulta", nargs="?", default="")
    b.add_argument("--ciudad")
    b.add_argument("--modalidad", nargs="*", choices=["remoto", "hibrido", "presencial", "sin_dato"])
    b.add_argument("--area", nargs="*", choices=list(AREA_NOMBRES))
    b.add_argument("--nivel", nargs="*", choices=NIVELES + ["sin_dato"])
    b.add_argument("--empresa", nargs="*")
    b.add_argument("--habilidad", nargs="*")
    b.add_argument("--dias", type=_positivo)
    b.add_argument("--solo-colombia", action="store_true", help="Sin vacantes remotas LATAM que no nombran Colombia")
    b.add_argument("--con-salario", action="store_true")
    b.add_argument("--antiguas", action="store_true", help="Incluir vacantes de hace más de 90 días")
    b.add_argument("--limite", type=_positivo, default=10)
    b.add_argument("--json", action="store_true")
    m = sub.add_parser("mercado", help="Resumen del mercado tech de hoy")
    m.add_argument("--ciudad")
    m.add_argument("--json", action="store_true")
    sub.add_parser("verificar", help="Lee cada portal y dice cuántas vacantes trae")
    e = sub.add_parser("exportar", help="Guarda una instantánea normalizada en JSON")
    e.add_argument("--salida", default="vacantes.json")
    e.add_argument("--web", help="Además, guarda aquí los datos para la página web (vacantes-web.json)")
    a = p.parse_args(argv)
    if not a.cmd:
        p.print_help()
        return 0
    i = Indice()
    if a.cmd == "buscar":
        r = i.buscar(a.consulta, a.ciudad, a.modalidad, a.area, a.nivel, a.empresa, a.habilidad, a.dias, not a.solo_colombia,
                     True, a.con_salario, False, a.limite, incluir_antiguas=a.antiguas)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 0
        print(f"{r['total']} vacantes en {r['empresas_consultadas']} empresas. Mostrando {r['mostrando']}:\n")
        for n, v in enumerate(r["vacantes"], 1):
            print(f"{n:>2}. {_linea(v)}")
        for av in r.get("avisos", [])[:5]:
            print("· " + av)
        if len(r.get("avisos", [])) > 5:
            print(f"· y {len(r['avisos']) - 5} portales más no respondieron")
        return 0
    if a.cmd == "mercado":
        r = i.mercado(a.ciudad)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 0
        print(f"{r['vacantes_tech']} vacantes tech en {r['empresas_consultadas']} empresas\n")
        print("Por área:      " + ", ".join(f"{k} {v}" for k, v in list(r["por_area"].items())[:6]))
        print("Por modalidad: " + ", ".join(f"{MODALIDAD.get(k) or 'sin dato'} {v}" for k, v in r["por_modalidad"].items()))
        print("Por ciudad:    " + ", ".join(f"{k} {v}" for k, v in list(r["por_ciudad"].items())[:6]))
        print("Lo más pedido: " + ", ".join(f"{h['habilidad']} {h['porcentaje']}%" for h in r["habilidades_mas_pedidas"][:8]))
        print(f"Piden inglés: {r['piden_ingles_pct']}% · Publican salario: {r['publican_salario_pct']}%")
        return 0
    if a.cmd == "verificar":
        avisos = i.cargar()
        por_emp = Counter((v.ats, v.empresa_slug) for v in i.vacantes.values() if v.relevancia and v.area != "no_tech")
        for e in sorted(i.empresas.values(), key=lambda x: x["nombre"].lower()):
            st = i.estado.get(Indice._clave(e), {})
            estado = f"ERROR {st['error']}" if st.get("error") else f"{st.get('vacantes', 0)} vacantes, {por_emp[(e['ats'], e['slug'])]} tech en Colombia/LATAM"
            print(f"{e['ats']:<10} {e['slug']:<18} {estado}")
        print(f"\n{len(i.empresas) - len(avisos)} de {len(i.empresas)} portales respondieron")
        return 1 if len(avisos) > len(i.empresas) // 2 else 0
    if a.cmd == "exportar":
        i.cargar()
        d = exportar(i)
        with open(a.salida, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        print(f"{len(d['vacantes'])} vacantes guardadas en {a.salida}", file=sys.stderr)
        if a.web:
            w = exportar_web(i)
            with open(a.web, "w", encoding="utf-8") as f:
                json.dump(w, f, ensure_ascii=False, separators=(",", ":"))
            print(f"{len(w['vacantes'])} vacantes para la web en {a.web}", file=sys.stderr)
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
