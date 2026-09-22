"""Aisla si una marca Set/Reset (latch) mandando un temporizador funciona,
en el mismo estilo exacto que fallo en el ejercicio 6 (I1 -> Set M1 -> T1
command -> Q1), usando el mismo constructor y template que ej03 (donde
Set/Reset M2 -> T2 SI funciono).
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "setreset_timer.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 1, "Q": 1}))
    b.clear_io_comments()
    b.add_row(contacts=[(1, "I", 1)], coil=("M", 1, "set"))
    b.add_row(contacts=[(1, "M", 1)], coil=("T", 1, "command"))
    b.add_row(contacts=[(1, "T", 1)], coil=("Q", 1, "direct"))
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
        time.sleep(0.3)
        s.set_input("I1", False)  # M1 queda en 1 por el Set (latch)

        disparo = None
        for _ in range(8):
            time.sleep(1.0)
            q1 = s.read_outputs()["Q1"]
            t = time.monotonic() - t0
            print(f"  t={t:5.1f}s  Q1={int(q1)}")
            if q1 and disparo is None:
                disparo = t
        s.stop_simulation()
        print(f"-> {'disparo a los ~%.1fs' % disparo if disparo else 'NUNCA disparo'}")


if __name__ == "__main__":
    main()
