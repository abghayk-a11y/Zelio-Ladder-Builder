"""Hipotesis: Zelio solo honra UNA fila Reset por direccion de salida.

En el ejercicio 1, Q1 tenia dos Reset (I1 e I4) y solo actuaba el de I4, que es
el ultimo. Aqui se reproduce con lo minimo: un Set y dos Reset sobre Q1.
Si al activar I1 la salida no cae pero al activar I3 si, la regla es que gana
la ultima fila, y las demas se ignoran en silencio.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "doble_reset.zm2"

FILAS = [
    ([(1, "I", 2)], ("Q", 1, "set")),
    ([(1, "I", 1)], ("Q", 1, "reset")),   # primer Reset
    ([(1, "I", 3)], ("Q", 1, "reset")),   # segundo Reset
]


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 3, "Q": 1}))
    b.clear_io_comments()
    for contacts, coil in FILAS:
        b.add_row(contacts=contacts, coil=coil)
    b.save(OUT)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.5)

        for entrada in ("I1", "I3"):
            s.set_input("I2", True)
            time.sleep(0.5)
            s.set_input("I2", False)
            time.sleep(0.5)
            antes = s.read_outputs()["Q1"]
            s.set_input(entrada, True)
            time.sleep(0.8)
            despues = s.read_outputs()["Q1"]
            s.set_input(entrada, False)
            time.sleep(0.4)
            veredicto = "APAGA" if (antes and not despues) else "NO APAGA"
            print(f"Reset desde {entrada}: Q1 {antes} -> {despues}   {veredicto}")

        s.stop_simulation()


if __name__ == "__main__":
    main()
