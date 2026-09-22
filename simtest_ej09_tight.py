"""Prueba de timing ajustado para la ventana de 0.5s del ejercicio 9.

set_input() tiene su propio costo de verificacion (lee, compara, clickea,
duerme, relee) de ~0.4-0.5s por llamada, lo que hace que dos llamadas
seguidas produzcan un gap real comparable a la propia ventana -- no sirve
para demostrar el caso "claramente dentro de la ventana" de forma confiable.

Este script clickea los dos interruptores DIRECTO (click_window, sin la
verificacion previa de set_input), midiendo el gap real entre ambos clics,
para ver cual es el gap minimo que esta automatizacion puede producir de
verdad y si cae comodamente dentro de 0.5s.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "09_prensado_bimanual.zm2"


def main() -> int:
    gaps = []
    resultados = []

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        panel = s._find_dig_panel("Entradas DIG")
        switches = s._dig_switches(panel)
        names = s._names_for_count("I", len(switches))
        idx_i1 = names.index("I1")
        idx_i2 = names.index("I2")
        sw1, sw2 = switches[idx_i1], switches[idx_i2]

        def centro(sw):
            l, t, r, b = sw["rect"]
            return (r - l) // 2, (b - t) // 2

        for intento in range(5):
            # Asegurar reposo: ambas sueltas, esperar el bloqueo si quedo armado.
            s.set_input("I1", False)
            s.set_input("I2", False)
            time.sleep(0.3)

            cx1, cy1 = centro(sw1)
            cx2, cy2 = centro(sw2)
            t0 = time.monotonic()
            s.click_window(sw1["hwnd"], cx1, cy1)
            t_mid = time.monotonic()
            s.click_window(sw2["hwnd"], cx2, cy2)
            t1 = time.monotonic()
            gap = t1 - t0
            gaps.append(gap)

            time.sleep(0.3)
            o = s.read_outputs()
            resultados.append(o["Q1"])
            print(f"intento {intento+1}: gap entre clics = {gap*1000:.0f}ms "
                  f"(clic I1->I2 tardo {(t1-t_mid)*1000:.0f}ms) -> Q1={int(o['Q1'])}")

        # Limpieza final.
        s.set_input("I1", False)
        s.set_input("I2", False)
        s.stop_simulation()

    print()
    print(f"gap minimo observado: {min(gaps)*1000:.0f}ms, maximo: {max(gaps)*1000:.0f}ms, "
          f"ventana declarada: 500ms")
    exitosos = sum(resultados)
    print(f"{exitosos}/{len(resultados)} intentos con clics directos (gap real < ventana) "
          f"resultaron en Q1=1")
    return 0 if exitosos == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
