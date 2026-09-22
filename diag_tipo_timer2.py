"""Aisla el comportamiento real del temporizador por defecto del template.

I1 manda T1 (consigna 3s) directamente. Si T1 nunca dispara mientras I1 esta
en 1 pero SI dispara poco despues de que I1 cae a 0, es un retardo a la
desconexion (TOF), no a la conexion (TON).
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "tipo_timer.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 1, "Q": 1}))
    b.clear_io_comments()
    b.add_row(contacts=[(1, "I", 1)], coil=("T", 1, "command"))
    b.add_row(contacts=[(1, "T", 1)], coil=("Q", 1, "direct"))
    b.set_timer_preset(1, 3)
    b.save(OUT)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        t0 = time.monotonic()
        s.press_run()

        s.set_input("I1", True)
        print("I1=1")
        for _ in range(8):
            time.sleep(1.0)
            q1 = s.read_outputs()["Q1"]
            print(f"  t={time.monotonic()-t0:5.1f}s  I1=1  Q1={int(q1)}")

        s.set_input("I1", False)
        print("I1=0")
        for _ in range(6):
            time.sleep(1.0)
            q1 = s.read_outputs()["Q1"]
            print(f"  t={time.monotonic()-t0:5.1f}s  I1=0  Q1={int(q1)}")

        s.stop_simulation()


if __name__ == "__main__":
    main()
