"""Genera demo/demo.gif: una terminal que corre empleos-tech-demo con datos reales de una instantánea.

Uso: EMPLEOS_TECH_INSTANTANEA=vacantes.json PYTHONPATH=src python scripts/make_gif.py
(vacantes.json sale de la rama `datos`, que llena la acción `vivo`).
"""

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
ESCENAS = [
    (["buscar", "data engineer", "--ciudad", "medellin", "--limite", "5"], '$ empleos-tech-demo buscar "data engineer" --ciudad medellin --limite 5'),
    (["mercado"], "$ empleos-tech-demo mercado"),
]
ANCHO, FILAS, TAM = 1180, 26, 15
FUENTE = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", TAM)
NEGRITA = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", TAM)
ALTO_LINEA = TAM + 6
MARGEN, BARRA = 18, 34
ALTO = BARRA + MARGEN * 2 + ALTO_LINEA * FILAS
FONDO, TEXTO, VERDE, AMARILLO, GRIS, CIAN = (24, 26, 33), (230, 232, 236), (124, 214, 120), (240, 200, 90), (140, 146, 160), (110, 200, 230)


def color(l: str):
    if l.startswith("$"):
        return VERDE, NEGRITA
    if l.strip().startswith("http"):
        return GRIS, FUENTE
    if l[:3].strip().rstrip(".").isdigit():
        return TEXTO, NEGRITA
    if "vacantes" in l and ("empresas" in l):
        return CIAN, NEGRITA
    if l.startswith(("Por ", "Lo más", "Piden")):
        return AMARILLO, FUENTE
    return TEXTO, FUENTE


def cuadro(lineas, cursor=False):
    img = Image.new("RGB", (ANCHO, ALTO), FONDO)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, ANCHO, BARRA], fill=(44, 47, 56))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([14 + i * 22, 11, 26 + i * 22, 23], fill=c)
    d.text((ANCHO // 2 - 170, 9), "empleos-tech · Colombia · Isnos AI", font=FUENTE, fill=GRIS)
    vista = lineas[-FILAS:]
    for i, l in enumerate(vista):
        col, f = color(l)
        d.text((MARGEN, BARRA + MARGEN + i * ALTO_LINEA), l[:118], font=f, fill=col)
    if cursor and vista:
        y = BARRA + MARGEN + (len(vista) - 1) * ALTO_LINEA
        x = MARGEN + int(d.textlength(vista[-1][:118], font=NEGRITA))
        d.rectangle([x + 2, y, x + 10, y + TAM + 2], fill=TEXTO)
    return img


def main() -> None:
    env = {**os.environ, "PYTHONPATH": str(RAIZ / "src"), "EMPLEOS_TECH_PRECARGA": "0"}
    cuadros, dur = [], []
    pantalla: list[str] = []
    for args, visible in ESCENAS:
        salida = subprocess.run([sys.executable, "-m", "empleos_tech.cli", *args], capture_output=True, text=True, check=True, env=env).stdout
        lineas = [l for l in salida.splitlines() if not l.startswith("·")]
        escrito = ""
        for ch in visible:
            escrito += ch
            cuadros.append(cuadro(pantalla + [escrito], cursor=True))
            dur.append(30)
        pantalla.append(escrito)
        cuadros.append(cuadro(pantalla))
        dur.append(500)
        for l in lineas:
            pantalla.append(l)
            cuadros.append(cuadro(pantalla))
            dur.append(110)
        dur[-1] = 4500
        pantalla = []
    destino = RAIZ / "demo" / "demo.gif"
    cuadros[0].save(destino, save_all=True, append_images=cuadros[1:], duration=dur, loop=0, optimize=True)
    print(destino, len(cuadros), "cuadros", destino.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
