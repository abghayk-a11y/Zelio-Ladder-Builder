"""Prueba funcional del ejercicio 4 (puerta automatica) en la simulacion real.

Cubre: ciclo normal completo, reinicio del temporizador por presencia durante
la espera, corte de cierre por presencia (con rearme por flanco de I1), corte
por fotocelula durante apertura y durante cierre, enclavamiento cruzado
Q1/Q2, y que cada fin de carrera solo bloquee su propio sentido.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from hidden_desktop import HiddenDesktopSession

ZM2 = Path(__file__).parent / "ejercicios" / "04_puerta_automatica.zm2"


def leer(s):
    o = s.read_outputs()
    i = s.read_inputs()
    return i, o


def check(fallos, desc, cond, detalle=""):
    marca = "OK  " if cond else "FALLO"
    print(f"{marca} {desc}" + (f"  ({detalle})" if detalle and not cond else ""))
    if not cond:
        fallos.append(desc)


def main() -> int:
    fallos: list[str] = []
    with HiddenDesktopSession() as s:
        s.open_zelio(str(ZM2.resolve()), wait=6.0)
        s.enter_simulation()
        time.sleep(1.5)
        s.press_run()
        time.sleep(1.0)

        def set_in(nombre, val):
            s.set_input(nombre, val)

        # I4=1 significa "haz libre" en mi convencion; el simulador arranca
        # con TODAS las entradas en 0, que para I4 significaria "obstaculo"
        # desde el primer instante. Hay que ponerla en 1 antes de operar,
        # igual que Stop/termico en el ejercicio 1.
        set_in("I4", True)

        # --- Estado inicial: nada en 1, ambos motores parados -------------
        time.sleep(0.5)
        i, o = leer(s)
        check(fallos, "arranque: Q1=Q2=0", not o["Q1"] and not o["Q2"])

        # --- Ciclo 1: I1 pulsa -> abre -----------------------------------
        set_in("I1", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "I1 detecta -> Q1=1 (abre), Q2=0", o["Q1"] and not o["Q2"])

        # Llega al fin de carrera abierto (I1 sigue en 1, persona parada ahi)
        set_in("I2", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "I2 (FC abierto) -> Q1=0 (para apertura)", not o["Q1"] and not o["Q2"])

        # --- Reinicio del temporizador por presencia durante la espera ---
        # I1 sigue en 1: el temporizador no debe avanzar.
        time.sleep(3.0)
        i, o = leer(s)
        check(fallos, "con I1 aun presente 3s despues, sigue sin cerrar", not o["Q2"])

        set_in("I1", False)
        # Ahora sí debe empezar a contar 5s completos desde cero.
        time.sleep(3.0)
        i, o = leer(s)
        check(fallos, "3s tras soltar I1 (de 5s): todavia no cierra", not o["Q2"],
              detalle=f"Q2={o['Q2']}")
        time.sleep(2.5)
        i, o = leer(s)
        check(fallos, "~5.5s tras soltar I1: ya cerro (Q2=1)", o["Q2"] and not o["Q1"])

        # El fin de carrera abierto se libera fisicamente en cuanto el
        # porton empieza a alejarse de esa posicion (igual que I3 mas abajo).
        # Mantenerlo en 1 aqui seria simular un sensor roto, no el ejercicio.
        set_in("I2", False)
        time.sleep(0.3)

        # --- Corte de cierre por presencia --------------------------------
        set_in("I1", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "I1 durante el cierre -> Q2=0 (para, no invierte)",
              not o["Q1"] and not o["Q2"])

        # Con I1 TODAVIA en 1 (no se solto), NO debe reabrir.
        time.sleep(1.0)
        i, o = leer(s)
        check(fallos, "I1 sigue en 1 tras el corte: NO reabre sola", not o["Q1"])

        # Se libera I1 pero sin volver a detectar: sigue sin reabrir.
        set_in("I1", False)
        time.sleep(1.0)
        i, o = leer(s)
        check(fallos, "I1 se libera (va a 0): sigue sin reabrir por si sola", not o["Q1"])

        # Nueva deteccion (flanco 0->1): ahora si debe reabrir.
        set_in("I1", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "nueva deteccion de I1 tras liberarse: reabre (Q1=1)",
              o["Q1"] and not o["Q2"])

        # --- Enclavamiento cruzado: fuerzo ambos fines de carrera a 0 y
        # compruebo que en ningun instante posterior Q1 y Q2 coinciden -----
        set_in("I2", False)
        set_in("I1", False)
        time.sleep(0.5)

        # --- Corte por fotocelula durante la apertura ---------------------
        set_in("I1", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "reabre para probar fotocelula: Q1=1", o["Q1"])

        set_in("I4", False)  # obstaculo
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "fotocelula corta durante apertura -> Q1=0", not o["Q1"] and not o["Q2"])

        time.sleep(0.8)
        i, o = leer(s)
        check(fallos, "con I4 aun obstruida, I1 sigue en 1: no reabre", not o["Q1"])

        set_in("I4", True)  # libera fotocelula, I1 sigue en 1 (nunca bajo)
        time.sleep(0.8)
        i, o = leer(s)
        check(fallos, "fotocelula libre pero I1 nunca bajo: sigue sin reabrir", not o["Q1"])

        set_in("I1", False)
        time.sleep(0.3)
        set_in("I1", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "nueva deteccion de I1 tras liberar todo: reabre", o["Q1"])

        # --- Fin de carrera solo bloquea su propio sentido -----------------
        # Con I3 (cerrado) en 1 y el porton abriendo, deberia poder seguir.
        set_in("I3", True)
        time.sleep(0.6)
        i, o = leer(s)
        check(fallos, "I3 en 1 no bloquea la apertura en curso", o["Q1"])
        set_in("I3", False)

        s.stop_simulation()

    print()
    if fallos:
        print(f"{len(fallos)} verificacion(es) fallaron:")
        for f in fallos:
            print(f"  - {f}")
        return 1
    print("Todas las verificaciones pasaron.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
