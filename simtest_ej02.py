"""Prueba funcional del ejercicio 2 (control de nivel) en la simulacion real.

Verifica las 6 reglas del enunciado sobre el archivo compilado, en ZelioSoft2,
en un escritorio aislado.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "02_control_nivel_estanque.zm2"

# (descripcion, entradas a aplicar, {salida: valor esperado})
PASOS = [
    # --- Ciclo normal de llenado y descenso, en el orden del enunciado -----
    ("arranque en 0,0 (regla 1: debajo del bajo -> arranca)",
     {}, {"Q1": True}),
    ("sube y alcanza el sensor bajo (regla 2: continua)",
     {"I1": True}, {"Q1": True}),
    ("sube y alcanza el sensor alto (regla 3: se detiene)",
     {"I2": True}, {"Q1": False}),
    ("baja y deja de cubrir el sensor alto (regla 4: sigue apagada)",
     {"I2": False}, {"Q1": False}),
    ("baja mas pero sin llegar al sensor bajo: sigue apagada",
     {"I1": True}, {"Q1": False}),
    ("baja del sensor bajo (regla 5: vuelve a arrancar)",
     {"I1": False}, {"Q1": True}),

    # --- Regla 6: prioridad del nivel alto sobre el bajo -------------------
    ("con la bomba en marcha, disparo I1 e I2 a la vez: I2 manda",
     {"I1": True, "I2": True}, {"Q1": False}),
    ("suelto ambos para dejar el sistema en reposo",
     {"I1": False, "I2": False}, {"Q1": True}),  # I1=0 sigue mandando arranque
]

# NO se probo dinamicamente "arranca apagada si Run cae entre sensores".
# Intento real (ver commit): el simulador arranca siempre en I1=0,I2=0, que
# YA es "debajo del sensor bajo" -- la bomba se enciende ahi en el primer
# scan, antes de que un clic automatizado llegue a poner I1=1. No hay forma
# de observar el estado "arranca entre sensores" con este metodo de
# automatizacion (los paneles de entrada no existen hasta despues de Run, y
# para entonces el primer scan en 0,0 ya paso). Esa propiedad queda como
# garantia logica de la formula (Q1 arranca en 0 en el simulador; el tramo
# I1=1,I2=0 nunca fuerza Q1 a 1, solo lo retiene), no como algo simulado.


def ejecutar(s: HiddenDesktopSession, desc: str, entradas: dict, esperado: dict, fallos: list) -> None:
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
        i1, i2 = s.read_inputs()["I1"], s.read_inputs()["I2"]
        print(f"OK    {desc:65s} I1={int(i1)} I2={int(i2)} Q1={int(salidas.get('Q1', False))}")


def main() -> int:
    fallos = []
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.5)

        for desc, entradas, esperado in PASOS:
            ejecutar(s, desc, entradas, esperado, fallos)

        s.stop_simulation()

    print()
    if fallos:
        print(f"{len(fallos)} paso(s) fallaron.")
        return 1
    print(f"Los {len(PASOS)} pasos pasan: las 6 reglas del enunciado se cumplen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
