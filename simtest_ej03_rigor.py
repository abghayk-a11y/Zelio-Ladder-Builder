"""Reverificacion rigurosa del ejercicio 3 (semaforo): muestra mucho mas
grande que la corrida original (que dio 1 lectura ambigua en 12
transiciones, sobre 5 corridas de ~2 ciclos cada una).

Esta vez: una sola corrida larga (10 ciclos completos, ~80s reales con
X=3,Y=2,Z=3), muestreando cada 0.3s (mas fino que antes), y ante CUALQUIER
lectura con dos luces o ninguna, se hace una segunda lectura INMEDIATA (sin
el sleep normal) para distinguir un solapamiento real (se sostendria en la
relectura) de un artefacto de captura a mitad de repintado (deberia
desaparecer en la relectura inmediata).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "03_semaforo_cruce.zm2"
X, Y, Z = 3.0, 2.0, 3.0


def luz_activa(o: dict) -> str:
    activas = [q for q in ("Q1", "Q2", "Q3") if o.get(q)]
    if len(activas) > 1:
        return f"DOBLE:{activas}"
    if not activas:
        return "NINGUNA"
    return activas[0]


def main() -> int:
    anomalias = []
    n_ciclos = 10
    duracion = n_ciclos * (X + Y + Z) + 2

    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        t0 = time.monotonic()
        s.press_run()

        n = 0
        ultima_luz = None
        while time.monotonic() - t0 < duracion:
            time.sleep(0.3)
            o = s.read_outputs()
            n += 1
            luz = luz_activa(o)
            t = time.monotonic() - t0

            if luz.startswith("DOBLE") or luz == "NINGUNA":
                # Relectura inmediata, sin sleep, para distinguir real de artefacto.
                o2 = s.read_outputs()
                luz2 = luz_activa(o2)
                confirmado = luz2 == luz
                anomalias.append((t, luz, luz2, confirmado))
                print(f"[{n:4d}] t={t:6.1f}s  ANOMALIA: {luz}  "
                      f"relectura inmediata: {luz2}  "
                      f"{'CONFIRMADA (real)' if confirmado else 'NO se repite (artefacto)'}")

            if luz != ultima_luz and not luz.startswith("DOBLE") and luz != "NINGUNA":
                ultima_luz = luz

        s.stop_simulation()

    print()
    print(f"{n} muestras en {n_ciclos} ciclos (~{duracion:.0f}s reales).")
    print(f"{len(anomalias)} anomalia(s) detectada(s) en la primera lectura.")
    confirmadas = [a for a in anomalias if a[3]]
    print(f"{len(confirmadas)} confirmada(s) en la relectura inmediata (solapamiento real).")
    if confirmadas:
        print("Detalle de las confirmadas:")
        for t, l1, l2, _ in confirmadas:
            print(f"  t={t:.1f}s  {l1} -> relectura {l2}")
        return 1
    print("Ninguna anomalia se sostuvo en la relectura inmediata: consistente con",
          "artefacto de captura, no con un problema real de la logica.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
