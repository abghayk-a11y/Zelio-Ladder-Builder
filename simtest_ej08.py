"""Prueba funcional del ejercicio 8 (ventilacion escalonada) en simulacion real.

Cubre las 4 combinaciones validas de umbrales acumulativos, subiendo y
despues bajando la temperatura, para confirmar encendido y apagado
progresivos.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "08_ventilacion_escalonada.zm2"


def main() -> int:
    fallos = []

    def check(desc, cond):
        print(("OK  " if cond else "FALLO") + " " + desc)
        if not cond:
            fallos.append(desc)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        o = s.read_outputs()
        check("por debajo de T1: todos apagados", not o["Q1"] and not o["Q2"] and not o["Q3"])

        # --- subiendo la temperatura ---------------------------------------
        s.set_input("I1", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("[T1,T2): Q1=1, Q2=0, Q3=0", o["Q1"] and not o["Q2"] and not o["Q3"])

        s.set_input("I2", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("[T2,T3): Q1=1, Q2=1, Q3=0", o["Q1"] and o["Q2"] and not o["Q3"])

        s.set_input("I3", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check(">=T3: Q1=1, Q2=1, Q3=1", o["Q1"] and o["Q2"] and o["Q3"])

        # --- bajando la temperatura: apagado progresivo ---------------------
        s.set_input("I3", False)
        time.sleep(0.5)
        o = s.read_outputs()
        check("baja de T3: Q3 se apaga, Q1 y Q2 siguen", o["Q1"] and o["Q2"] and not o["Q3"])

        s.set_input("I2", False)
        time.sleep(0.5)
        o = s.read_outputs()
        check("baja de T2: Q2 se apaga, Q1 sigue", o["Q1"] and not o["Q2"] and not o["Q3"])

        s.set_input("I1", False)
        time.sleep(0.5)
        o = s.read_outputs()
        check("baja de T1: todos apagados de nuevo", not o["Q1"] and not o["Q2"] and not o["Q3"])

        s.stop_simulation()

    print()
    if fallos:
        print(f"{len(fallos)} verificacion(es) fallaron:")
        for f in fallos:
            print(f"  - {f}")
        return 1
    print("Todas las verificaciones pasaron.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
