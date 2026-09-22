"""Complemento: caso borde que motivo el fix -- si el nivel bajo (I3) YA
esta en 0 justo cuando se cumplen los 10s de mezcla (el tanque ya vacio, o
el sensor nunca detecto liquido), el sistema no debe quedar trabado en
mezclando para siempre: debe pasar directo a reposo.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "06_llenado_mezclado_batch.zm2"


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

        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.3)

        # OJO: nunca toco I3. Queda en 0 (vacio) durante todo el llenado y
        # la mezcla -- el caso borde real: nivel bajo ya satisfecho antes de
        # llegar a vaciado.
        s.set_input("I2", True)
        time.sleep(0.5)
        s.set_input("I2", False)
        o = s.read_outputs()
        check("mezclando, con I3=0 (vacio) desde el arranque", o["Q2"])

        time.sleep(11.0)  # mas que los 10s de consigna
        o = s.read_outputs()
        check("tras 10s con I3 ya en 0: NO se queda trabado, pasa a reposo",
              not o["Q1"] and not o["Q2"] and not o["Q3"])

        # Confirmar que de verdad es reposo y no un vaciado invisible: un
        # nuevo ciclo debe poder arrancar con Marcha.
        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.4)
        o = s.read_outputs()
        check("un ciclo nuevo arranca normalmente despues (Q1=1)", o["Q1"])

        s.stop_simulation()

    print()
    if fallos:
        print(f"{len(fallos)} fallo(s).")
        return 1
    print("Todo OK: nivel bajo ya satisfecho no traba el sistema.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
