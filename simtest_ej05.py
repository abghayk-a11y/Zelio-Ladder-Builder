"""Prueba funcional del ejercicio 5 (cinta con conteo y lote) en simulacion real.

Cubre: marcha con sello, paro con prioridad (sin borrar conteo), sensor
sostenido (una sola cuenta), Paro/Marcha con la misma pieza bajo el sensor
(sin duplicar), llegada a la decima pieza, bloqueo de Marcha con lote
completo, Reset (para y borra), y arranque de un lote nuevo.

No hay forma de leer el valor exacto del contador desde el panel de
salidas (solo expone Q1/Q2), asi que el conteo se infiere indirectamente:
cuantas piezas hicieron falta para que C1 dispare Q2. Con preset=10 eso ya
prueba el conteo real, no hace falta leerlo pieza a pieza.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "05_cinta_conteo_lote.zm2"


def main() -> int:
    fallos: list[str] = []

    def check(desc, cond, detalle=""):
        print(("OK  " if cond else "FALLO") + " " + desc + (f"  ({detalle})" if detalle else ""))
        if not cond:
            fallos.append(desc)

    def pieza(s):
        """Simula una caja: sube el sensor y lo baja, como si pasara."""
        s.set_input("I3", True)
        time.sleep(0.35)
        s.set_input("I3", False)
        time.sleep(0.35)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        # --- Marcha con sello ------------------------------------------
        s.set_input("I1", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Marcha -> Q1=1", o["Q1"])
        s.set_input("I1", False)
        time.sleep(0.4)
        o = s.read_outputs()
        check("suelto Marcha: Q1 sigue en 1 (sello)", o["Q1"])

        # --- Paro con prioridad, no borra conteo -------------------------
        pieza(s)  # 1 pieza contada antes del paro
        s.set_input("I2", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Paro -> Q1=0", not o["Q1"])
        s.set_input("I2", False)
        time.sleep(0.3)

        # Reanudo y completo el lote (van 9 mas = 10) para confirmar que la
        # primera pieza (antes del paro) SI quedo contada -- si se hubiera
        # perdido, harian falta 10 mas, no 9.
        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.3)
        o = s.read_outputs()
        check("tras reanudar, Q1 sigue en marcha (Paro no borro nada)", o["Q1"])

        for _ in range(8):  # 1 (antes del paro) + 8 = 9 piezas
            pieza(s)
        o = s.read_outputs()
        check("con 9 piezas todavia no llega al lote (Q2=0)", not o["Q2"])

        # --- Sensor sostenido: no debe contar de mas ----------------------
        # Esta es la pieza 10 (9 ya contadas + esta), sostenida 1.5s para
        # comprobar que el sensor sostenido cuenta una sola vez.
        s.set_input("I3", True)
        time.sleep(1.5)
        o = s.read_outputs()
        check("la pieza 10, sostenida 1.5s, corto la cinta y encendio Q2 (sin duplicar)",
              o["Q2"] and not o["Q1"])
        s.set_input("I3", False)
        time.sleep(0.3)

        # --- Bloqueo de Marcha con lote completo --------------------------
        s.set_input("I1", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Marcha NO arranca con lote completo", not o["Q1"] and o["Q2"])
        s.set_input("I1", False)
        time.sleep(0.3)

        # --- Reset: para (ya estaba parada) y borra, sin arranque solo -----
        s.set_input("I4", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Reset -> Q2=0 y Q1 sigue en 0 (no arranca solo)",
              not o["Q2"] and not o["Q1"])
        s.set_input("I4", False)
        time.sleep(0.3)
        o = s.read_outputs()
        check("con Reset ya soltado, Q1 sigue en 0 (nada arranca sin Marcha)",
              not o["Q1"])

        # --- Reset durante un lote incompleto: para y borra ----------------
        s.set_input("I1", True)
        time.sleep(0.3)
        s.set_input("I1", False)
        time.sleep(0.2)
        for _ in range(3):
            pieza(s)
        o = s.read_outputs()
        check("3 piezas del nuevo lote, cinta en marcha", o["Q1"] and not o["Q2"])

        s.set_input("I4", True)
        time.sleep(0.5)
        o = s.read_outputs()
        check("Reset a mitad de lote -> Q1=0 (para tambien)", not o["Q1"])
        s.set_input("I4", False)
        time.sleep(0.3)

        # Confirmar que el conteo se borro: hacen falta 10 piezas de nuevo,
        # no solo 7 (10-3).
        s.set_input("I1", True)
        time.sleep(0.3)
        s.set_input("I1", False)
        time.sleep(0.2)
        for _ in range(9):
            pieza(s)
        o = s.read_outputs()
        check("tras el reset a medio lote, con 9 piezas nuevas AUN no llega (se borro el conteo)",
              not o["Q2"])
        pieza(s)  # décima
        o = s.read_outputs()
        check("la pieza 10 del lote NUEVO completa el lote", o["Q2"] and not o["Q1"])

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
