"""Prueba funcional del ejercicio 1 (inversion de giro) en la simulacion real.

Comprueba el enclavamiento, el paro y el disparo del termico ejecutando el
programa dentro de ZelioSoft2, en un escritorio aislado.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "01_inversion_giro_motor.zm2"

# (descripcion, entradas a aplicar, {salida: valor esperado})
# Stop y termico son NC: I1/I4 en 1 = reposo/sano, en 0 = pulsado/disparado.
PASOS = [
    ("Stop y termico en reposo (I1=I4=1), nada girando",
     {"I1": True, "I4": True}, {"Q1": False, "Q2": False}),
    ("pulso Adelante -> giro horario",
     {"I2": True}, {"Q1": True, "Q2": False}),
    ("suelto el pulsador: el giro queda sellado",
     {"I2": False}, {"Q1": True, "Q2": False}),
    ("ENCLAVAMIENTO: pulso Atras con el motor girando horario",
     {"I3": True}, {"Q1": True, "Q2": False}),
    ("suelto Atras",
     {"I3": False}, {"Q1": True, "Q2": False}),
    ("Stop (I1 cae a 0)",
     {"I1": False}, {"Q1": False, "Q2": False}),
    ("suelto Stop (I1=1) y pulso Atras -> giro antihorario",
     {"I1": True, "I3": True}, {"Q1": False, "Q2": True}),
    ("suelto Atras: queda sellado",
     {"I3": False}, {"Q1": False, "Q2": True}),
    ("TERMICO dispara (I4 cae a 0) -> para todo",
     {"I4": False}, {"Q1": False, "Q2": False}),
    ("con el termico disparado, Adelante no arranca",
     {"I2": True}, {"Q1": False, "Q2": False}),
    # El orden importa: rearmar el termico con Adelante todavia pulsado
    # arrancaria el motor, que es lo que hace la fila de marcha. Aqui se suelta
    # primero el pulsador, que es lo que dice el enunciado del paso.
    ("suelto Adelante y despues rearmo el termico (I4=1)",
     {"I2": False, "I4": True}, {"Q1": False, "Q2": False}),
]


def main() -> int:
    fallos = []
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.5)

        for desc, entradas, esperado in PASOS:
            for nombre, valor in entradas.items():
                s.set_input(nombre, valor)
            time.sleep(0.6)
            salidas = s.read_outputs()
            malas = {k: (salidas.get(k), v) for k, v in esperado.items() if salidas.get(k) != v}
            if malas:
                fallos.append((desc, malas))
                print(f"FALLO {desc}")
                for k, (real, esp) in malas.items():
                    print(f"      {k}: esperaba {esp}, leyo {real}")
            else:
                estado = " ".join(f"{k}={'1' if salidas.get(k) else '0'}" for k in sorted(esperado))
                print(f"OK    {desc:55s} {estado}")

        s.stop_simulation()

    print()
    if fallos:
        print(f"{len(fallos)} paso(s) fallaron.")
        return 1
    print(f"Los {len(PASOS)} pasos pasan: enclavamiento, paro y termico funcionan.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
