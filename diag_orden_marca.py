"""Aisla si el orden de filas rompe un temporizador mandado por una marca.

Variante A: la fila que LEE M1 (para mandar T1) va ANTES que la fila que
ESCRIBE M1. Variante B: el orden inverso. Si solo A falla, el problema es
el orden de las lineas, tal como preguntaba el usuario.
"""
from __future__ import annotations

import time
from pathlib import Path

from zm2builder import ZM2Builder, pick_template
from hidden_desktop import HiddenDesktopSession


def construir(nombre: str, t1_command_primero: bool) -> Path:
    out = Path(__file__).parent / "diag" / f"{nombre}.zm2"
    b = ZM2Builder(pick_template({"I": 1, "Q": 1}))
    b.clear_io_comments()
    fila_t1 = ([(1, "M", 1)], ("T", 1, "command"))
    fila_m1 = ([(1, "I", 1)], ("M", 1, "direct"))
    if t1_command_primero:
        b.add_row(*fila_t1)
        b.add_row(*fila_m1)
    else:
        b.add_row(*fila_m1)
        b.add_row(*fila_t1)
    b.add_row(contacts=[(1, "T", 1)], coil=("Q", 1, "direct"))
    b.set_timer_preset(1, 3)
    b.save(out)
    return out


def probar(zm2: Path, etiqueta: str) -> None:
    with HiddenDesktopSession() as s:
        s.open_zelio(str(zm2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        t0 = time.monotonic()
        s.press_run()
        s.set_input("I1", True)
        print(f"--- {etiqueta} ---")
        disparo = None
        for _ in range(7):
            time.sleep(1.0)
            q1 = s.read_outputs()["Q1"]
            t = time.monotonic() - t0
            print(f"  t={t:5.1f}s  Q1={int(q1)}")
            if q1 and disparo is None:
                disparo = t
        s.stop_simulation()
        print(f"  -> {'disparo a los ~%.1fs' % disparo if disparo else 'NUNCA disparo en 7s'}")


def main() -> None:
    a = construir("orden_A_t1_antes_de_m1", t1_command_primero=True)
    probar(a, "A: fila T1-command ANTES que fila M1 (como el semaforo)")
    b = construir("orden_B_m1_antes_de_t1", t1_command_primero=False)
    probar(b, "B: fila M1 ANTES que fila T1-command")


if __name__ == "__main__":
    main()
