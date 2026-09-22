"""Comprueba, mirando la app real, que tipo de temporizador trae el template.

No lo asumo: abro el archivo compilado, voy a la pestana Parametrizacion y
capturo lo que Zelio muestra de verdad para T1.
"""
from __future__ import annotations

import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "03_semaforo_cruce.zm2"


def main() -> None:
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.screenshot(s.main_hwnd, "diag/tabs_antes.png")
        # La pestana "Parametrizacion" esta en la fila de tabs debajo de la
        # barra de herramientas, junto a "Introduccion Ladder". Coordenadas
        # tomadas de una captura de esta misma ventana.
        s.click_window(s.main_hwnd, 293, 100)
        time.sleep(1.0)
        s.screenshot(s.main_hwnd, "diag/parametrizacion_T1.png")
        print("captura lista")


if __name__ == "__main__":
    main()
