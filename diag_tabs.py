"""Lista los controles hijos de la ventana principal para encontrar el tab bar."""
from __future__ import annotations

from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "03_semaforo_cruce.zm2"


def main() -> None:
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        for c in s.list_children(s.main_hwnd):
            print(c)


if __name__ == "__main__":
    main()
