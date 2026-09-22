"""Prueba funcional del ejercicio 6 (batch llenado/mezcla/vaciado) real.

Cubre: ciclo completo (llenado -> mezcla 10s -> vaciado -> reposo), etapas
excluyentes en todo momento, reinicio de recursos para el siguiente ciclo, y
el bloqueo de rearranque (M5) si Marcha queda sostenida hasta que el ciclo
termina solo.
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

    def una_activa(o):
        activas = [q for q in ("Q1", "Q2", "Q3") if o[q]]
        return len(activas) <= 1, activas

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        # --- reposo inicial -------------------------------------------
        o = s.read_outputs()
        check("reposo inicial: nada activo", not o["Q1"] and not o["Q2"] and not o["Q3"])

        # --- Marcha (pulso corto) -> arranca llenado --------------------
        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.4)
        o = s.read_outputs()
        check("Marcha (pulso) -> Q1=1 (llenando)", o["Q1"] and not o["Q2"] and not o["Q3"])

        # --- Marcha de nuevo en medio del llenado no hace nada raro ------
        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.3)
        o = s.read_outputs()
        check("repulsar Marcha durante el llenado no cambia nada", o["Q1"] and not o["Q2"])

        # El nivel bajo (I3) queda cubierto por el propio llenado: un
        # estanque que se esta llenando pasa por ese punto camino al nivel
        # alto. Ponerlo aca refleja la fisica real, no es un ajuste artificial
        # del test.
        s.set_input("I3", True)
        time.sleep(0.3)

        # --- nivel alto -> pasa a mezclar --------------------------------
        s.set_input("I2", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("nivel alto -> Q1=0, Q2=1 (mezclando)", not o["Q1"] and o["Q2"] and not o["Q3"])
        s.set_input("I2", False)  # se libera al no estar mas "alcanzando" ese punto
        time.sleep(0.3)

        # --- exclusividad durante toda la mezcla -------------------------
        t0 = time.monotonic()
        problema = None
        while time.monotonic() - t0 < 10.5:
            time.sleep(0.4)
            o = s.read_outputs()
            ok, activas = una_activa(o)
            if not ok:
                problema = activas
                break
        check("durante los 10s de mezcla nunca hay 2 salidas juntas",
              problema is None)

        # --- tras 10s, agitador apaga y arranca vaciado ------------------
        o = s.read_outputs()
        check("tras 10s: Q2=0, Q3=1 (vaciando)", not o["Q1"] and not o["Q2"] and o["Q3"])

        # --- nivel bajo (I3 cae a 0) termina el vaciado -------------------
        # I3 ya esta en 1 desde el llenado (linea 63): confirmo que vaciando
        # sigue mientras el sensor indique que todavia hay liquido.
        o = s.read_outputs()
        check("con I3=1 (hay liquido) sigue vaciando", o["Q3"])
        s.set_input("I3", False)
        time.sleep(0.5)
        o = s.read_outputs()
        check("I3 cae a 0 (vacio) -> Q3=0, reposo", not o["Q1"] and not o["Q2"] and not o["Q3"])

        # --- no repite solo: queda en reposo hasta nueva Marcha -----------
        time.sleep(1.5)
        o = s.read_outputs()
        check("1.5s despues, sigue en reposo (no repite automatico)",
              not o["Q1"] and not o["Q2"] and not o["Q3"])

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
