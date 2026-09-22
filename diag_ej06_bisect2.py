"""Igual que diag_ej06_bisect.py pero CON las filas 1-3 (M5, bloqueo de
rearranque) incluidas, para confirmar que son las que rompen el temporizador.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "ej06_bisect2.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 3, "Q": 3}))
    b.clear_io_comments()
    b.add_row(contacts=[(1, "I", 1), (2, "M", 1, True), (3, "M", 2, True), (4, "M", 3, True), (5, "M", 5, True)],
              coil=("M", 1, "set"))
    b.add_row(contacts=[(1, "I", 1), (2, "M", 1, True), (3, "M", 2, True), (4, "M", 3, True), (5, "M", 5, True)],
              coil=("M", 5, "set"))
    b.add_row(contacts=[(1, "I", 1, True)], coil=("M", 5, "reset"))
    b.add_row(contacts=[(1, "M", 1), (2, "I", 2)], coil=("M", 2, "set"))
    b.add_row(contacts=[(1, "M", 2)], coil=("M", 1, "reset"))
    b.add_row(contacts=[(1, "M", 2)], coil=("T", 1, "command"))
    b.add_row(contacts=[(1, "M", 2), (2, "T", 1)], coil=("M", 3, "set"))
    b.add_row(contacts=[(1, "M", 3)], coil=("M", 2, "reset"))
    b.add_row(contacts=[(1, "I", 3, True)], coil=("M", 3, "reset"))
    b.add_row(contacts=[(1, "M", 1)], coil=("Q", 1, "direct"))
    b.add_row(contacts=[(1, "M", 2)], coil=("Q", 2, "direct"))
    b.add_row(contacts=[(1, "M", 3)], coil=("Q", 3, "direct"))
    b.set_timer_preset(1, 3)
    b.save(OUT)
    print("generado, filas:", len(b.rows))

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        t0 = time.monotonic()
        s.press_run()

        s.set_input("I1", True)
        time.sleep(0.4)
        s.set_input("I1", False)
        time.sleep(0.3)
        print("Q tras marcha:", s.read_outputs())

        s.set_input("I2", True)
        time.sleep(0.4)
        s.set_input("I2", False)
        print("Q tras nivel alto:", s.read_outputs())

        disparo = None
        for _ in range(8):
            time.sleep(1.0)
            o = s.read_outputs()
            t = time.monotonic() - t0
            print(f"  t={t:5.1f}s  Q1={int(o['Q1'])} Q2={int(o['Q2'])} Q3={int(o['Q3'])}")
            if o["Q3"] and disparo is None:
                disparo = t
        s.stop_simulation()
        print(f"-> {'paso a vaciado a los ~%.1fs' % disparo if disparo else 'NUNCA paso a vaciado'}")


if __name__ == "__main__":
    main()
