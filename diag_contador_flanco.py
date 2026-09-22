"""Decide si el contador de Zelio ya detecta flanco solo en su entrada INC.

Preset=3. I1 manda "inc" de forma CONTINUA (se pone en 1 y se deja, sin
soltar). Si el contador cuenta en cada scan mientras I1 este en 1, llegaria a
3 casi al instante (decenas de scans por segundo). Si el contador solo cuenta
una vez por flanco de subida, el conteo se queda en 1 para siempre, sin
importar cuanto tiempo se mantenga I1 en 1 -- confirma que no hace falta una
marca de flanco propia.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "contador_flanco.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 2, "Q": 1}))
    b.clear_io_comments()
    b.add_row(contacts=[(1, "I", 1)], coil=("C", 1, "inc"))
    b.add_row(contacts=[(1, "C", 1)], coil=("Q", 1, "direct"))
    b.add_row(contacts=[(1, "I", 2)], coil=("C", 1, "reset"))
    b.set_counter_preset(1, 3)
    b.save(OUT)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(0.5)

        s.set_input("I1", True)
        print("I1 puesto en 1 de forma continua (nunca se suelta)...")
        for seg in range(1, 9):
            time.sleep(1.0)
            q1 = s.read_outputs()["Q1"]
            print(f"  t={seg}s  Q1(C1 llego a 3)={int(q1)}")
        s.stop_simulation()


if __name__ == "__main__":
    main()
