"""Aisla por que un Reset disparado por I1 no apaga la salida y uno por I4 si.

Programa minimo: una unica entrada pone las tres salidas, y cada salida tiene
su propio Reset desde una entrada distinta. Si solo falla el Reset de I1, el
problema es la direccion de entrada; si fallan varios, es el orden de filas.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "minimo_reset.zm2"

FILAS = [
    ([(1, "I", 2)], ("Q", 1, "set")),
    ([(1, "I", 2)], ("Q", 2, "set")),
    ([(1, "I", 2)], ("Q", 3, "set")),
    ([(1, "I", 1)], ("Q", 1, "reset")),   # reset desde I1
    ([(1, "I", 3)], ("Q", 2, "reset")),   # reset desde I3
    ([(1, "I", 4)], ("Q", 3, "reset")),   # reset desde I4
]


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 4, "Q": 3}))
    b.clear_io_comments()
    for contacts, coil in FILAS:
        b.add_row(contacts=contacts, coil=coil)
    b.save(OUT)
    print(f"generado {OUT.name}")

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.5)

        s.set_input("I2", True)
        time.sleep(0.6)
        s.set_input("I2", False)
        time.sleep(0.6)
        print(f"tras poner con I2      -> {s.read_outputs()}")

        for entrada, salida in (("I1", "Q1"), ("I3", "Q2"), ("I4", "Q3")):
            s.set_input(entrada, True)
            time.sleep(0.8)
            estado = s.read_outputs()
            print(f"{entrada} activada -> {salida}={estado[salida]}  (todas: {estado})")
            s.set_input(entrada, False)
            time.sleep(0.4)

        s.screenshot(s.main_hwnd, str(OUT.parent / "minimo_reset_ladder.png"))
        s.stop_simulation()


if __name__ == "__main__":
    main()
