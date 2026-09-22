"""Abre cada ejercicio generado en ZelioSoft2 real, en un escritorio aislado.

Comprueba que la app carga el archivo de verdad: si el .zm2 estuviera mal
formado, ZelioSoft2 abriria con el titulo pelado "ZelioSoft 2" (o un dialogo
de error) en vez de "ZelioSoft 2 - [<archivo> - Edicion]".
"""
from __future__ import annotations

import sys
from pathlib import Path

import win32gui

from hidden_desktop import HiddenDesktopSession

BASE = Path(__file__).parent
OUT_DIR = BASE / "ejercicios"
SHOTS = BASE / "ejercicios" / "capturas"


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    archivos = sorted(OUT_DIR.glob("*.zm2"))
    if not archivos:
        print("No hay archivos en ejercicios/")
        return 1

    fallos = []
    for zm2 in archivos:
        with HiddenDesktopSession() as s:
            hwnd = s.open_zelio(str(zm2.resolve()), wait=6.0)
            titulo = s._call(win32gui.GetWindowText, hwnd)
            cargado = zm2.stem in titulo
            s.screenshot(hwnd, str(SHOTS / f"{zm2.stem}.png"))
            estado = "OK  " if cargado else "FALLO"
            print(f"{estado} {zm2.name:36s} titulo: {titulo!r}")
            if not cargado:
                fallos.append(zm2.name)

    print()
    if fallos:
        print(f"{len(fallos)} archivo(s) no cargaron: {', '.join(fallos)}")
        return 1
    print(f"Los {len(archivos)} programas abren correctamente en ZelioSoft2.")
    print(f"Capturas en {SHOTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
