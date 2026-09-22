"""Prueba la sospecha: si el conteo se manda como "I3 . Q1", el propio
flanco de Q1 al reanudar (Paro->Marcha) podria contar de nuevo la misma caja
que nunca se movio de I3. Preset alto (99) para poder leer el conteo
indirectamente por diferencia de comportamiento, usando un segundo contador
en paralelo como testigo de cuantos incrementos "reales" ocurrieron.

Metodo: cuento con preset=2. Si tras UNA sola caja (I3 sube una vez) mas un
ciclo Paro/Marcha con la caja todavia ahi, el contador YA llega a 2, es el
bug (conto 2 veces). Si se queda en 1 (Q1=el testigo de 'genero 2' sigue en
0), el diseño I3.Q1 es seguro.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession

OUT = Path(__file__).parent / "diag" / "contador_resume.zm2"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    b = ZM2Builder(pick_template({"I": 3, "Q": 2}))
    b.clear_io_comments()
    # I1=Marcha(con sello simplificado: aqui directo para simplificar la
    # prueba, no hace falta el sello para este diagnostico puntual),
    # I2=Paro, I3=sensor.
    b.add_row(contacts=[(1, "I", 1), (2, "I", 2, True)], coil=("Q", 1, "direct"))
    b.add_row(contacts=[(1, "I", 3), (2, "Q", 1)], coil=("C", 1, "inc"))
    b.add_row(contacts=[(1, "C", 1)], coil=("Q", 2, "direct"))  # Q2 = llego a 2
    b.set_counter_preset(1, 2)

    b.save(OUT)

    with HiddenDesktopSession() as s:
        s.open_zelio(str(OUT.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(0.5)

        def leer():
            return s.read_outputs()

        s.set_input("I1", True)  # marcha
        time.sleep(0.5)
        print(f"marcha activa, Q1={leer()['Q1']}")

        s.set_input("I3", True)  # llega una caja, queda ahi
        time.sleep(0.5)
        print(f"caja detectada (I3=1), conteo deberia ser 1. Q2(llego a 2)={leer()['Q2']}")

        s.set_input("I1", False)  # paro (I2 no lo toco, uso I1 directo sin sello en esta prueba)
        time.sleep(0.5)
        print(f"parado (I1=0), Q1={leer()['Q1']}, I3 sigue en {s.read_inputs()['I3']}")

        s.set_input("I1", True)  # reanuda, LA CAJA (I3) nunca se movio de 1
        time.sleep(0.6)
        q2 = leer()["Q2"]
        print(f"reanudado con la misma caja todavia en I3=1. Q2(llego a 2)={q2}")
        print("-> BUG (conto 2 veces)" if q2 else "-> seguro (sigue en 1, no duplico)")

        s.stop_simulation()


if __name__ == "__main__":
    main()
