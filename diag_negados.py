"""Es la negacion la que rompe el temporizador, no el orden ni la marca?

M1 = /I1 . /I2 (dos contactos negados en serie, igual que el semaforo:
/M2 . /M3), con I1 e I2 sin tocar (quedan en 0, asi que M1 deberia dar 1).
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "negados.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 2, "Q": 1}))
    b.clear_io_comments()
    b.add_row(contacts=[(1, "M", 1)], coil=("T", 1, "command"))
    b.add_row(contacts=[(1, "T", 1)], coil=("Q", 1, "direct"))
    b.add_row(contacts=[(1, "I", 1, True), (2, "I", 2, True)], coil=("M", 1, "direct"))
    b.set_timer_preset(1, 3)
    b.save(OUT)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        t0 = time.monotonic()
        s.press_run()
        disparo = None
        for _ in range(8):
            time.sleep(1.0)
            estado = s.read_outputs()
            t = time.monotonic() - t0
            print(f"  t={t:5.1f}s  Q1={int(estado['Q1'])}")
            if estado["Q1"] and disparo is None:
                disparo = t
        s.stop_simulation()
        print(f"-> {'disparo a los ~%.1fs' % disparo if disparo else 'NUNCA disparo'}")


if __name__ == "__main__":
    main()
