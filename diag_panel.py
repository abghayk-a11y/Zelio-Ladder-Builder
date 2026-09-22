"""Diagnostico: comprobar que el panel 'Entradas DIG' se mapea a la direccion real.

Activa una sola entrada, captura el panel y lo que read_inputs() cree leer.
Si el orden geometrico de los interruptores no coincide con I1..I6, set_input()
y read_inputs() se equivocan a la vez y la verificacion no lo detecta.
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

        panel = s._find_dig_panel("Entradas DIG")
        switches = s._dig_switches(panel)
        print(f"{len(switches)} interruptores, rects en el orden que usa el driver:")
        for i, sw in enumerate(switches):
            print(f"  idx {i} -> {s._names_for_count('I', len(switches))[i]:3s} rect={sw['rect']}")

        for objetivo in ("I1", "I4"):
            for n in s._names_for_count("I", len(switches)):
                s.set_input(n, n == objetivo)
            time.sleep(0.8)
            s.force_repaint()
            s.screenshot(panel, str(SHOTS / f"entradas_{objetivo}.png"))
            s.screenshot(s.main_hwnd, str(SHOTS / f"ladder_{objetivo}.png"))
            print(f"{objetivo}: read_inputs -> {s.read_inputs()}  read_outputs -> {s.read_outputs()}")

        s.stop_simulation()


if __name__ == "__main__":
    main()
