"""Generate complete .zm2 program for 8-vehicle automated parking lot.

Hardware: Telemecanique / Schneider Zelio Logic SR2B201BD (20 E/S, 24VDC)
"""
from pathlib import Path
from zm2builder import ZM2Builder

def generate():
    template_path = Path("templates/SR2B201BD.zm2")
    output_path = Path("estacionamiento_8_vehiculos.zm2")

    builder = ZM2Builder(template_path)

    # -------------------------------------------------------------
    # CICLO DE ENTRADA
    # -------------------------------------------------------------
    # R1: Apertura de barrera de entrada si hay vehículo (I1), pulsa ticket (I2),
    #     hay espacio (/C1), no hay emergencia (/I6) y no está cerrando (/Q2)
    builder.add_row(
        contacts=[(1, "I", 1), (2, "I", 2), (3, "C", 1, True), (4, "I", 6, True), (5, "Q", 2, True)],
        coil=("Q", 1, "set")
    )

    # R2: Conteo entrada (+1 vehículo) - solo cuenta 1 vez por vehículo (/M1)
    builder.add_row(
        contacts=[(1, "I", 1), (2, "I", 2), (3, "C", 1, True), (4, "M", 1, True)],
        coil=("C", 1, "inc")
    )

    # R3: Set memoria flanco de entrada M1
    builder.add_row(
        contacts=[(1, "I", 1), (2, "I", 2)],
        coil=("M", 1, "set")
    )

    # R4: Reset memoria flanco de entrada cuando el auto libera el sensor I1
    builder.add_row(
        contacts=[(1, "I", 1, True)],
        coil=("M", 1, "reset")
    )

    # R5: Fin de carrera barrera abierta (I3) detiene motor de apertura Q1
    builder.add_row(
        contacts=[(1, "I", 3), (2, "Q", 1)],
        coil=("Q", 1, "reset")
    )

    # R6: Temporizador T1 (5s) barrera abierta en I3
    builder.add_row(
        contacts=[(1, "I", 3), (2, "Q", 1, True), (3, "Q", 2, True), (4, "I", 6, True)],
        coil=("T", 1, "command")
    )

    # R7: Tras 5s (T1), inicia el cierre de barrera de entrada (Q2)
    builder.add_row(
        contacts=[(1, "T", 1), (2, "Q", 1, True), (3, "I", 6, True)],
        coil=("Q", 2, "set")
    )

    # R8: Temporizador T4 (5s) carrera de bajada entrada
    builder.add_row(
        contacts=[(1, "Q", 2), (2, "I", 6, True)],
        coil=("T", 4, "command")
    )

    # R9: Fin de bajada de entrada tras 5s (T4) detiene motor Q2
    builder.add_row(
        contacts=[(1, "T", 4)],
        coil=("Q", 2, "reset")
    )

    # -------------------------------------------------------------
    # CICLO DE SALIDA
    # -------------------------------------------------------------
    # R10: Apertura de barrera de salida con sensor (I4) y pulsador (I5),
    #      sin emergencia (/I6) y no cerrando (/Q4)
    builder.add_row(
        contacts=[(1, "I", 4), (2, "I", 5), (3, "I", 6, True), (4, "Q", 4, True)],
        coil=("Q", 3, "set")
    )

    # R11: Temporizador T2 (5s) barrera de salida abierta
    builder.add_row(
        contacts=[(1, "Q", 3), (2, "I", 6, True)],
        coil=("T", 2, "command")
    )

    # R12: Fin de apertura de salida tras 5s (T2)
    builder.add_row(
        contacts=[(1, "T", 2)],
        coil=("Q", 3, "reset")
    )

    # R13: Inicia cierre de barrera de salida (Q4) tras 5s (T2)
    builder.add_row(
        contacts=[(1, "T", 2), (2, "Q", 3, True), (3, "I", 6, True)],
        coil=("Q", 4, "set")
    )

    # R14: Temporizador T5 (5s) carrera de bajada salida
    builder.add_row(
        contacts=[(1, "Q", 4), (2, "I", 6, True)],
        coil=("T", 5, "command")
    )

    # R15: Fin de bajada de salida tras 5s (T5) detiene motor Q4
    builder.add_row(
        contacts=[(1, "T", 5)],
        coil=("Q", 4, "reset")
    )

    # R16: Dirección de cuenta hacia abajo (decremento) en contador C1
    builder.add_row(
        contacts=[(1, "I", 4), (2, "I", 5), (3, "M", 2, True)],
        coil=("C", 1, "dir")
    )

    # R17: Pulso de decremento (-1 vehículo) en contador C1
    builder.add_row(
        contacts=[(1, "I", 4), (2, "I", 5), (3, "M", 2, True)],
        coil=("C", 1, "inc")
    )

    # R18: Set memoria flanco de salida M2
    builder.add_row(
        contacts=[(1, "I", 4), (2, "I", 5)],
        coil=("M", 2, "set")
    )

    # R19: Reset memoria flanco de salida cuando el auto libera el sensor I4
    builder.add_row(
        contacts=[(1, "I", 4, True)],
        coil=("M", 2, "reset")
    )

    # -------------------------------------------------------------
    # SEÑALIZACIÓN (DISPONIBLE / COMPLETO)
    # -------------------------------------------------------------
    # R20: Luz verde "Disponible" (Q5): encendida si no está lleno (/C1) y no hay emergencia (/I6)
    builder.add_row(
        contacts=[(1, "C", 1, True), (2, "I", 6, True)],
        coil=("Q", 5, "direct")
    )

    # R21: Luz roja "Completo" (Q6): encendida si el estacionamiento alcanzó 8 vehículos (C1)
    builder.add_row(
        contacts=[(1, "C", 1)],
        coil=("Q", 6, "direct")
    )

    # -------------------------------------------------------------
    # ALARMA POR INTENTO EN LLENO (3 SEGUNDOS)
    # -------------------------------------------------------------
    # R22: Intento de entrada con cupo lleno (I1 + I2 + C1) activa marca M3
    builder.add_row(
        contacts=[(1, "I", 1), (2, "I", 2), (3, "C", 1), (4, "I", 6, True)],
        coil=("M", 3, "set")
    )

    # R23: Temporizador T3 (3s) duración de alarma por intento
    builder.add_row(
        contacts=[(1, "M", 3)],
        coil=("T", 3, "command")
    )

    # R24: Reset de marca M3 al terminar los 3s (T3)
    builder.add_row(
        contacts=[(1, "T", 3)],
        coil=("M", 3, "reset")
    )

    # -------------------------------------------------------------
    # CONTROL DE ALARMA (Q7)
    # -------------------------------------------------------------
    # R25: Alarma encendida por parada de emergencia (I6)
    builder.add_row(
        contacts=[(1, "I", 6)],
        coil=("Q", 7, "set")
    )

    # R26: Alarma encendida durante los 3s de intento en lleno (M3)
    builder.add_row(
        contacts=[(1, "M", 3)],
        coil=("Q", 7, "set")
    )

    # R27: Apaga alarma cuando no hay emergencia (/I6) ni intento en lleno activo (/M3)
    builder.add_row(
        contacts=[(1, "I", 6, True), (2, "M", 3, True)],
        coil=("Q", 7, "reset")
    )

    # -------------------------------------------------------------
    # SEGURIDAD PARADA DE EMERGENCIA (I6 DETIENE TODO)
    # -------------------------------------------------------------
    # R28: Emergencia detiene abrir entrada
    builder.add_row(
        contacts=[(1, "I", 6)],
        coil=("Q", 1, "reset")
    )

    # R29: Emergencia detiene cerrar entrada
    builder.add_row(
        contacts=[(1, "I", 6)],
        coil=("Q", 2, "reset")
    )

    # R30: Emergencia detiene abrir salida
    builder.add_row(
        contacts=[(1, "I", 6)],
        coil=("Q", 3, "reset")
    )

    # R31: Emergencia detiene cerrar salida
    builder.add_row(
        contacts=[(1, "I", 6)],
        coil=("Q", 4, "reset")
    )

    # -------------------------------------------------------------
    # BOTÓN DE REINICIO (IB)
    # -------------------------------------------------------------
    # R32: Reinicia el contador C1 solo si no hay vehículos en tránsito (/I1 y /I4)
    builder.add_row(
        contacts=[(1, "I", "B"), (2, "I", 1, True), (3, "I", 4, True)],
        coil=("C", 1, "reset")
    )

    # -------------------------------------------------------------
    # PRESETS (CONSIGNAS)
    # -------------------------------------------------------------
    builder.set_counter_preset(1, 8)   # C1 = 8 vehículos de capacidad máxima
    builder.set_timer_preset(1, 5)     # T1 = 5s barrera entrada abierta
    builder.set_timer_preset(2, 5)     # T2 = 5s barrera salida abierta
    builder.set_timer_preset(3, 3)     # T3 = 3s alarma intento cupo lleno
    builder.set_timer_preset(4, 5)     # T4 = 5s maniobra cierre entrada
    builder.set_timer_preset(5, 5)     # T5 = 5s maniobra cierre salida

    # Guardar archivo
    out = builder.save(output_path)
    print(f"Archivo generado exitosamente: {out.resolve()} ({out.stat().st_size} bytes)")

if __name__ == "__main__":
    generate()
