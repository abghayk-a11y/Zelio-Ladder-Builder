"""Complemento: fotocelula durante el CIERRE (no probado en simtest_ej04.py),
y un barrido continuo de Q1/Q2 durante un ciclo completo para confirmar que
nunca coinciden.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "04_puerta_automatica.zm2"


def main() -> int:
    fallos = []
    dobles = []
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)
        s.set_input("I4", True)
        time.sleep(0.3)

        def check(desc, cond):
            print(("OK  " if cond else "FALLO") + " " + desc)
            if not cond:
                fallos.append(desc)

        def barrer(segundos):
            t0 = time.monotonic()
            while time.monotonic() - t0 < segundos:
                time.sleep(0.4)
                o = s.read_outputs()
                if o["Q1"] and o["Q2"]:
                    dobles.append(time.monotonic() - t0)

        # Ciclo hasta cerrando
        s.set_input("I1", True)
        time.sleep(0.6)
        s.set_input("I2", True)
        time.sleep(0.6)
        s.set_input("I1", False)
        time.sleep(0.3)
        s.set_input("I2", False)  # se libera al alejarse, como en el otro test
        print("esperando cierre automatico...")
        barrer(6.0)
        o = s.read_outputs()
        check("cerro solo (Q2=1) tras la espera", o["Q2"] and not o["Q1"])

        # Fotocelula corta DURANTE el cierre
        s.set_input("I4", False)
        time.sleep(0.6)
        o = s.read_outputs()
        check("fotocelula corta durante el cierre -> Q1=0, Q2=0", not o["Q1"] and not o["Q2"])

        time.sleep(0.8)
        o = s.read_outputs()
        check("obstaculo sigue: no reintenta cerrar solo", not o["Q2"])

        s.set_input("I4", True)
        time.sleep(0.8)
        o = s.read_outputs()
        check("fotocelula libre: NO retoma el cierre solo (no hay reintento)",
              not o["Q2"] and not o["Q1"])

        # Sin nueva deteccion de I1 (nunca bajo desde antes... en este caso I1
        # ya estaba en 0 desde el inicio de este tramo): una detección ahora
        # cuenta como nueva (0->1) y debe abrir, no reanudar el cierre.
        s.set_input("I1", True)
        time.sleep(0.6)
        o = s.read_outputs()
        check("nueva deteccion de I1 tras el corte: ABRE (no reanuda cierre)",
              o["Q1"] and not o["Q2"])

        s.stop_simulation()

    print()
    print(f"Barrido continuo: {len(dobles)} instante(s) con Q1=Q2=1 detectados.")
    if fallos or dobles:
        print(f"{len(fallos)} verificacion(es) fallaron.")
        return 1
    print("Todo OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
