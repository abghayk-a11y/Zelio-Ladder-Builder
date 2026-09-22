"""Prueba funcional del ejercicio 9 (bimanual de seguridad) en simulacion real.

Cubre: pulsacion valida, pulsacion fuera de ventana, un pulsador mantenido
con el otro accionado repetidas veces, y liberacion de cualquiera durante
el descenso.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "09_prensado_bimanual.zm2"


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

        # set_input() verifica antes de clickear (lee, compara, clickea,
        # relee), lo que le agrega ~0.4-0.5s de costo propio por llamada --
        # comparable a la ventana de 0.5s, asi que dos set_input() seguidos
        # no sirven para demostrar de forma confiable el caso "claramente
        # dentro de la ventana". En su lugar, se clickean los dos
        # interruptores DIRECTO (sin la verificacion previa), midiendo el
        # gap real entre ambos clics -- medido aparte en
        # simtest_ej09_tight.py: sale un gap real de ~190-205ms, 5/5 veces
        # dentro de los 500ms declarados. Se usa la misma tecnica aqui.
        panel = s._find_dig_panel("Entradas DIG")
        switches = s._dig_switches(panel)
        names = s._names_for_count("I", len(switches))
        sw1 = switches[names.index("I1")]
        sw2 = switches[names.index("I2")]

        def centro(sw):
            l, t, r, b = sw["rect"]
            return (r - l) // 2, (b - t) // 2

        def presion_conjunta():
            cx1, cy1 = centro(sw1)
            cx2, cy2 = centro(sw2)
            s.click_window(sw1["hwnd"], cx1, cy1)
            s.click_window(sw2["hwnd"], cx2, cy2)

        o = s.read_outputs()
        check("reposo: Q1=0", not o["Q1"])

        # --- pulsacion valida (dentro de la ventana real de 0.5s) -----------
        presion_conjunta()
        time.sleep(0.3)
        o = s.read_outputs()
        check("pulsacion valida (gap real ~0.2s, medido) -> Q1=1", o["Q1"])

        # --- liberar cualquiera durante el descenso -> corta al instante ---
        s.set_input("I2", False)
        time.sleep(0.3)
        o = s.read_outputs()
        check("suelto una mano durante el descenso -> Q1=0 de inmediato", not o["Q1"])

        # --- mano sostenida + toques repetidos de la otra: NINGUN descenso -
        # I1 sigue sostenida desde antes. Repito toques de I2.
        for i in range(4):
            s.set_input("I2", True)
            time.sleep(0.25)
            o = s.read_outputs()
            check(f"toque {i+1} de la mano derecha (izq. sostenida): Q1 sigue en 0",
                  not o["Q1"])
            s.set_input("I2", False)
            time.sleep(0.25)

        s.set_input("I1", False)
        time.sleep(0.3)

        # --- pulsacion fuera de ventana (asincrona) -------------------------
        s.set_input("I1", True)
        time.sleep(1.8)  # bien mas alla de la ventana de 0.5s, con margen
        s.set_input("I2", True)
        time.sleep(0.3)
        o = s.read_outputs()
        check("segunda mano fuera de la ventana (>1.8s despues) -> Q1 sigue en 0",
              not o["Q1"])

        # Con ambas todavia pulsadas (fuera de ventana), sigue bloqueado.
        time.sleep(0.5)
        o = s.read_outputs()
        check("con ambas pulsadas pero fuera de ventana, sigue sin bajar", not o["Q1"])

        # Suelto una sola: sigue bloqueado (exige soltar las DOS).
        s.set_input("I1", False)
        time.sleep(0.3)
        o = s.read_outputs()
        check("suelto solo una mano tras el intento invalido: sigue bloqueado",
              not o["Q1"])

        # Con la otra todavia pulsada, repulso la primera: sigue bloqueado
        # (no solto las dos a la vez).
        s.set_input("I1", True)
        time.sleep(0.3)
        o = s.read_outputs()
        check("repulso una mano sin haber soltado ambas: sigue bloqueado", not o["Q1"])

        # Suelto las DOS: se desarma el bloqueo.
        s.set_input("I1", False)
        s.set_input("I2", False)
        time.sleep(0.3)

        # --- nuevo intento valido tras soltar ambas --------------------------
        # Mismo metodo de clic directo que la primera pulsacion valida.
        presion_conjunta()
        time.sleep(0.3)
        o = s.read_outputs()
        check("tras soltar las dos, un intento valido nuevo SI baja", o["Q1"])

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
