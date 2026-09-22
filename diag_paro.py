"""Diagnostico del paso que falla: arrancar Q1 y despues pulsar PARO (I1).

Compara lo que dice read_outputs() con la captura del ladder y del panel de
salidas, que es la fuente de verdad.
"""
from __future__ import annotations

import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "01_inversion_giro_motor.zm2"
SHOTS = Path(__file__).parent / "diag"


def main() -> None:
    SHOTS.mkdir(exist_ok=True)
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.5)

        salidas_panel = s._find_dig_panel("Salidas DIG")

        def instantanea(etiqueta: str) -> None:
            time.sleep(0.8)
            print(f"{etiqueta:24s} entradas={s.read_inputs()}")
            print(f"{'':24s} salidas ={s.read_outputs()}")
            s.screenshot(s.main_hwnd, str(SHOTS / f"paro_{etiqueta}_ladder.png"))
            s.screenshot(salidas_panel, str(SHOTS / f"paro_{etiqueta}_salidas.png"))

        s.set_input("I2", True)
        instantanea("1_marcha_adelante")

        s.set_input("I2", False)
        instantanea("2_pulsador_suelto")

        s.set_input("I1", True)
        instantanea("3_paro_pulsado")

        s.stop_simulation()


if __name__ == "__main__":
    main()
