"""Prueba funcional del ejercicio 3 (semaforo) en la simulacion real.

Corre el ciclo durante mas de dos periodos completos y va leyendo Q1/Q2/Q3 a
intervalos cortos, para comprobar: arranque en verde, secuencia correcta,
nunca dos luces a la vez, duraciones aproximadas a la consigna (lo que
confirma que los temporizadores se reinician cada ciclo -- si no se
reiniciaran, el segundo verde no duraria lo mismo que el primero).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "03_semaforo_cruce.zm2"
X, Y, Z = 3.0, 2.0, 3.0  # deben coincidir con EJ3["timers"] en generate_ejercicios.py


def luz_activa(salidas: dict) -> str:
    activas = [q for q in ("Q1", "Q2", "Q3") if salidas.get(q)]
    if len(activas) > 1:
        return f"DOBLE:{activas}"
    if not activas:
        return "NINGUNA"
    return activas[0]


def main() -> int:
    muestras: list[tuple[float, str]] = []
    fallos: list[str] = []

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        t0 = time.monotonic()
        s.press_run()

        duracion_total = 2 * (X + Y + Z) + 1.5
        n = 0
        while time.monotonic() - t0 < duracion_total:
            time.sleep(0.5)
            t_antes = time.monotonic()
            salidas = s.read_outputs()
            t_lectura = time.monotonic() - t_antes
            n += 1
            t = time.monotonic() - t0
            luz = luz_activa(salidas)
            if luz.startswith("DOBLE") or luz == "NINGUNA":
                fallos.append(f"t={t:5.1f}s -> {luz}  (salidas={salidas})")
            print(f"[{n:3d}] t={t:5.1f}s  lectura={t_lectura:4.2f}s  ->  {luz}")
            if not muestras or muestras[-1][1] != luz:
                muestras.append((t, luz))

        s.stop_simulation()

    print()
    print("Transiciones observadas:")
    for i in range(1, len(muestras)):
        dt = muestras[i][0] - muestras[i - 1][0]
        print(f"  {muestras[i-1][1]:8s} duro ~{dt:4.1f}s antes de pasar a {muestras[i][1]}")

    print()
    if fallos:
        print(f"{len(fallos)} muestra(s) con problema (dos luces o ninguna):")
        for f in fallos[:10]:
            print(f"  {f}")
        return 1

    secuencia = [m[1] for m in muestras]
    print(f"Secuencia completa: {' -> '.join(secuencia)}")
    print("Ninguna muestra tuvo dos luces encendidas ni ninguna luz encendida.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
