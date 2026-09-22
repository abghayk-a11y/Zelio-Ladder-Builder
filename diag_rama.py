"""Comprueba si branch_of (rama en paralelo / contacto de sello) funciona.

Es el circuito clasico de marcha-paro: el contacto de la propia salida va en
paralelo con el pulsador de marcha, y los contactos NC de paro van en serie.
Si esto funciona no hacen falta bobinas Set/Reset ni marcas auxiliares.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "rama_sello.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 2, "Q": 1}))
    b.clear_io_comments()
    # Fila 1: MARCHA(I2) . /PARO(I1) -> Q1
    b.add_row(contacts=[(1, "I", 2), (2, "I", 1, True)], coil=("Q", 1, "direct"))
    # Fila 2: contacto de sello Q1 en paralelo con el pulsador de marcha.
    b.add_row(contacts=[(1, "Q", 1)], branch_of=(1, 1))
    b.save(OUT)
    print(f"generado {OUT.name}")

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.screenshot(s.main_hwnd, str(OUT.parent / "rama_edicion.png"))
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.5)

        def estado(etiqueta: str) -> None:
            time.sleep(0.6)
            print(f"{etiqueta:34s} Q1={s.read_outputs()['Q1']}")

        estado("reposo")
        s.set_input("I2", True)
        estado("MARCHA pulsada")
        s.set_input("I2", False)
        estado("MARCHA soltada (debe quedar sellado)")
        s.set_input("I1", True)
        estado("PARO pulsado (debe caer)")
        s.set_input("I1", False)
        estado("PARO soltado (debe seguir caido)")

        s.screenshot(s.main_hwnd, str(OUT.parent / "rama_simulacion.png"))
        s.stop_simulation()


if __name__ == "__main__":
    main()
