"""Reproduce el fallo especifico: tras un corte de cierre por presencia,
la nueva deteccion de I1 (tras liberarse) no reabre. Captura el ladder en
vivo en cada paso para ver el estado real de M1/M3/M4/M9.
"""
from __future__ import annotations

import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "04_puerta_automatica.zm2"
SHOTS = Path(__file__).parent / "diag"


def main() -> None:
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        s.set_input("I4", True)
        time.sleep(0.3)

        # Llego a abrir, luego a cerrar via ciclo completo rapido:
        s.set_input("I1", True)
        time.sleep(0.5)
        s.set_input("I2", True)
        time.sleep(0.5)
        s.set_input("I1", False)
        time.sleep(0.5)
        s.screenshot(s.main_hwnd, str(SHOTS / "reap_1_esperando.png"))

        # Forzar cierre ya (no esperar 5s): bajo I2 tambien para simular
        # que ya paso el timer -- en su lugar, esperamos el timer real.
        print("esperando 5.5s a que cierre solo...")
        time.sleep(5.5)
        s.screenshot(s.main_hwnd, str(SHOTS / "reap_2_cerrando.png"))

        # Interrumpo el cierre con presencia:
        s.set_input("I1", True)
        time.sleep(0.6)
        s.screenshot(s.main_hwnd, str(SHOTS / "reap_3_corte.png"))

        # Suelto:
        s.set_input("I1", False)
        time.sleep(0.6)
        s.screenshot(s.main_hwnd, str(SHOTS / "reap_4_soltado.png"))

        # Nueva deteccion:
        s.set_input("I1", True)
        time.sleep(0.6)
        s.screenshot(s.main_hwnd, str(SHOTS / "reap_5_nueva_deteccion.png"))

        s.stop_simulation()
        print("listo")


if __name__ == "__main__":
    main()
