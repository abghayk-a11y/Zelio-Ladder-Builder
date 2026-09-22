"""Prueba funcional del ejercicio 7 (taladrado semiautomatico) real.

Cubre: ciclo completo, prensa sujeta durante bajada Y subida, husillo solo
durante bajada, Inicio sostenido (no repite ciclo), ausencia de confirmacion
de sujecion (no baja), y ciclo nuevo tras terminar.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "07_estacion_taladrado.zm2"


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

        # Condicion inicial que yo declare: el taladro arranca arriba.
        s.set_input("I4", True)
        time.sleep(0.3)
        o = s.read_outputs()
        check("reposo (taladro arriba, I4=1): nada activo", not any(o.values()))

        # --- ausencia de confirmacion de sujecion: Inicio no basta --------
        s.set_input("I1", True)
        time.sleep(0.4)
        o = s.read_outputs()
        check("Inicio -> Q1=1 (sujeta), pero no baja todavia", o["Q1"] and not o["Q2"])
        time.sleep(0.6)
        o = s.read_outputs()
        check("sin confirmacion de sujecion (I2): sigue sin bajar", not o["Q2"] and not o["Q4"])
        s.set_input("I1", False)
        time.sleep(0.3)

        # --- confirmacion de sujecion -> empieza a bajar, con husillo -----
        s.set_input("I2", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("confirmacion sujecion -> Q2=1 (bajando), Q4=1 (husillo), Q1 sigue",
              o["Q1"] and o["Q2"] and o["Q4"] and not o["Q3"])
        s.set_input("I4", False)  # el taladro se aleja del extremo superior
        time.sleep(0.3)

        # --- FC inferior -> termina bajada, empieza subida, husillo apaga -
        s.set_input("I3", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("FC inferior -> Q2=0, Q3=1 (subiendo), Q4=0 (husillo apagado), Q1 sigue",
              o["Q1"] and not o["Q2"] and o["Q3"] and not o["Q4"])
        s.set_input("I3", False)  # se aleja del extremo inferior
        time.sleep(0.3)

        # --- durante la subida, la prensa sigue sujetando (regla 5) -------
        o = s.read_outputs()
        check("durante la subida, la prensa sigue sujetando (Q1=1)", o["Q1"])

        # --- FC superior -> termina ciclo, libera prensa -------------------
        s.set_input("I4", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("FC superior -> Q1=0 (libera), Q3=0, ciclo terminado",
              not o["Q1"] and not o["Q2"] and not o["Q3"] and not o["Q4"])

        # --- Inicio sostenido no repite ciclo -------------------------------
        s.set_input("I1", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Inicio (nueva pulsacion) arranca otro ciclo: Q1=1", o["Q1"])
        # Sin soltar Inicio, simulo confirmacion+bajada+FC inferior+subida
        # rapido para terminar el ciclo y ver si, CON Inicio TODAVIA pulsado,
        # se dispara un tercero solo.
        s.set_input("I2", True)
        time.sleep(0.4)
        s.set_input("I4", False)
        time.sleep(0.2)
        s.set_input("I3", True)
        time.sleep(0.4)
        s.set_input("I3", False)
        time.sleep(0.2)
        s.set_input("I4", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("ciclo termino con Inicio TODAVIA pulsado: no arranca un tercero solo",
              not o["Q1"] and not o["Q2"] and not o["Q3"])

        s.set_input("I1", False)
        s.set_input("I2", False)
        time.sleep(0.3)

        # --- nuevo ciclo tras soltar y volver a pulsar Inicio ---------------
        s.set_input("I1", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("suelto y repulso Inicio: arranca un ciclo nuevo (Q1=1)", o["Q1"])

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
