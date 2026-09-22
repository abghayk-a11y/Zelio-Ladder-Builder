"""Complemento: Paro/Marcha con la MISMA pieza sin moverse del sensor (I3
nunca baja), el escenario exacto que el enunciado pide explicar. Cuenta
piezas indirectamente completando el lote y viendo cuantas hacen falta.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "05_cinta_conteo_lote.zm2"


def main() -> int:
    fallos = []

    def check(desc, cond):
        print(("OK  " if cond else "FALLO") + " " + desc)
        if not cond:
            fallos.append(desc)

    def pieza(s):
        s.set_input("I3", True)
        time.sleep(0.3)
        s.set_input("I3", False)
        time.sleep(0.3)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.3)

        for _ in range(4):
            pieza(s)
        o = s.read_outputs()
        check("4 piezas normales, todavia en marcha", o["Q1"] and not o["Q2"])

        # Pieza 5: llega y se queda quieta (nunca sale de I3) -- NO es la
        # ultima del lote, asi que si algo se duplica se va a notar mas
        # adelante (llegaria a 10 con una pieza de menos).
        s.set_input("I3", True)
        time.sleep(0.4)
        o = s.read_outputs()
        check("la pieza 5 al llegar (Q1 aun en marcha) ya fue contada, cinta sigue andando",
              o["Q1"] and not o["Q2"])

        # Paro con la pieza todavia bajo el sensor.
        s.set_input("I2", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Paro con la pieza 5 bajo el sensor -> Q1=0", not o["Q1"])
        s.set_input("I2", False)
        time.sleep(0.3)

        # Reanudo: la MISMA pieza 5 sigue en I3=1, sin haberse movido.
        s.set_input("I1", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("reanudo con la pieza 5 todavia ahi: cinta arranca, Q2 sigue en 0",
              o["Q1"] and not o["Q2"])
        s.set_input("I1", False)
        time.sleep(0.3)

        # Recien ahora la pieza 5 se va del sensor (empieza a moverse, libera
        # I3), como corresponde con la cinta otra vez en marcha.
        s.set_input("I3", False)
        time.sleep(0.3)

        # Si M1 duplico la pieza 5 al reanudar, el conteo interno ya seria 6
        # y con 4 piezas mas (4+6=10) completaria el lote. Si NO duplico
        # (conteo real = 5), con 4 mas quedan en 9, todavia sin completar.
        s.set_input("I1", True)
        time.sleep(0.3)
        s.set_input("I1", False)
        time.sleep(0.2)
        for _ in range(4):
            pieza(s)
        o = s.read_outputs()
        check("4 piezas mas (deberian ir 9 en total, NO 10): Q2 sigue en 0",
              not o["Q2"])

        # La pieza 10 de verdad: recien ahi debe completar el lote.
        pieza(s)
        o = s.read_outputs()
        check("la pieza numero 10 real completa el lote (Q2=1, Q1=0)",
              o["Q2"] and not o["Q1"])

        s.stop_simulation()

    print()
    if fallos:
        print(f"{len(fallos)} fallo(s).")
        return 1
    print("Todo OK: el escenario exacto del enunciado (pieza quieta en Paro/Marcha) no duplica.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
