"""Genera un .lsp que dibuja (via entmake, sin prompts) los 9 ladders reales
de generate_ejercicios.py, uno debajo del otro, para pegar en el tablero de
AutoCAD (EPE3 - Bosquejo Tablero.dwg).

Simbolos (simplificados, ladder IEC clasico):
  - Contacto NA: dos rayitas verticales "| |" sobre el renglon.
  - Contacto NC: lo mismo + una diagonal cruzando.
  - Bobina directa: circulo, direccion escrita al lado.
  - Bobina Set/Reset: circulo con "S"/"R" adentro.
  - Bobina de mando de temporizador/contador: rectangulo con "Tn"/"Cn" y su
    consigna.
  - Rama (branch_of): segundo renglon corto en paralelo con el primer
    contacto de la fila referenciada, reconectado con verticales.

Uso: correr este script (python build_ladder_lisp.py), genera
ladder_diagrams.lsp en esta misma carpeta. En AutoCAD:
    (load "C:/Users/martinchu/Desktop/claud test/zelio_mcp/ladder_diagrams.lsp")
    DIBUJARLADDERS
"""
from __future__ import annotations

from pathlib import Path

from generate_ejercicios import PROGRAMAS

OUT = Path(__file__).parent / "ladder_diagrams.lsp"

ROW_H = 60.0          # separacion vertical entre renglones
CONTACT_W = 80.0       # ancho por contacto
TICK_HALF = 10.0       # medio alto de cada rayita del contacto
TICK_GAP = 18.0        # separacion entre las dos rayitas de un contacto
COIL_R = 12.0
LEFT_MARGIN = 40.0     # desde el riel izquierdo hasta el primer contacto
COIL_GAP = 90.0        # desde el ultimo contacto hasta el riel derecho
BRANCH_DY = 34.0       # cuanto baja el renglon de rama respecto del principal
TITLE_GAP = 70.0       # espacio para el titulo arriba de cada red
BLOCK_GAP = 90.0       # espacio entre el final de una red y el titulo de la siguiente

lines: list[str] = []


def entline(x1, y1, x2, y2, color=7):
    lines.append(
        f'(entmake (list \'(0 . "LINE") (cons 8 "0") (cons 62 {color}) '
        f"(cons 10 (list {x1:.2f} {y1:.2f} 0.0)) (cons 11 (list {x2:.2f} {y2:.2f} 0.0))))"
    )


def entcircle(cx, cy, r, color=1):
    lines.append(
        f'(entmake (list \'(0 . "CIRCLE") (cons 8 "0") (cons 62 {color}) '
        f"(cons 10 (list {cx:.2f} {cy:.2f} 0.0)) (cons 40 {r:.2f})))"
    )


def enttext(x, y, h, s, color=7, just_center=False):
    s = s.replace('"', "'")
    lines.append(
        f'(entmake (list \'(0 . "TEXT") (cons 8 "0") (cons 62 {color}) '
        f"(cons 10 (list {x:.2f} {y:.2f} 0.0)) (cons 40 {h:.2f}) (cons 1 \"{s}\")))"
    )


def addr_label(kind: str, idx: int, negate: bool) -> str:
    s = f"{kind}{idx}"
    return ("/" + s) if negate else s


def draw_contact(x_left: float, y: float, kind: str, idx: int, negate: bool, width: float = CONTACT_W):
    cx = x_left + width / 2.0
    x1 = cx - TICK_GAP / 2.0
    x2 = cx + TICK_GAP / 2.0
    entline(x_left, y, x1, y)
    entline(x1, y - TICK_HALF, x1, y + TICK_HALF)
    entline(x2, y - TICK_HALF, x2, y + TICK_HALF)
    entline(x2, y, x_left + width, y)
    if negate:
        entline(x1 - 2, y - TICK_HALF - 2, x2 + 2, y + TICK_HALF + 2, color=1)
    enttext(x_left + 4, y + TICK_HALF + 4, 9, addr_label(kind, idx, negate))
    return x_left + width


def draw_coil(x_left: float, x_right: float, y: float, coil, timers: dict, counters: dict):
    if coil is None:
        entline(x_left, y, x_right, y)
        return
    kind, idx, mode = coil
    cx = x_right - COIL_GAP / 2.0
    entline(x_left, y, cx - COIL_R, y)
    if kind in ("T", "C") and mode in ("command", "inc", "reset"):
        w, h = 34.0, 24.0
        entline(cx - w / 2, y - h / 2, cx + w / 2, y - h / 2)
        entline(cx + w / 2, y - h / 2, cx + w / 2, y + h / 2)
        entline(cx + w / 2, y + h / 2, cx - w / 2, y + h / 2)
        entline(cx - w / 2, y + h / 2, cx - w / 2, y - h / 2)
        preset = timers.get(idx) if kind == "T" else counters.get(idx)
        tag = f"{kind}{idx}"
        sub = {"command": "IN", "inc": "INC", "reset": "RST"}[mode]
        enttext(cx - w / 2 + 3, y + 2, 8, tag)
        enttext(cx - w / 2 + 3, y - h / 2 + 3, 7, sub, color=1)
        if preset is not None:
            enttext(cx - w / 2, y + h / 2 + 4, 8, f"={preset}")
        entline(cx + w / 2, y, x_right, y)
        return
    entcircle(cx, y, COIL_R)
    if mode == "set":
        enttext(cx - 5, y - 4, 9, "S", color=7)
        enttext(cx - COIL_R, y + COIL_R + 4, 9, f"{kind}{idx}")
    elif mode == "reset":
        enttext(cx - 5, y - 4, 9, "R", color=7)
        enttext(cx - COIL_R, y + COIL_R + 4, 9, f"{kind}{idx}")
    else:
        enttext(cx + COIL_R + 4, y - 4, 9, f"{kind}{idx}")
    entline(cx + COIL_R, y, x_right, y)


def build_row(ox, y, row, timers, counters, right_rail_x) -> None:
    contacts = row[0]
    coil = row[1]
    x = ox + LEFT_MARGIN
    entline(ox, y, x, y)
    for c in contacts:
        kind, idx, negate = c[1], c[2], (len(c) > 3 and c[3])
        x = draw_contact(x, y, kind, idx, negate)
    draw_coil(x, right_rail_x, y, coil, timers, counters)


def build_branch(ox, y_main, row_idx, branch_row, timers, counters):
    contacts = branch_row[0]
    x_start = ox + LEFT_MARGIN
    x_end = x_start + CONTACT_W
    y_branch = y_main - BRANCH_DY
    entline(x_start, y_main, x_start, y_branch, color=5)
    entline(x_end, y_main, x_end, y_branch, color=5)
    n = len(contacts)
    seg = (x_end - x_start) / max(n, 1)
    x = x_start
    for c in contacts:
        kind, idx, negate = c[1], c[2], (len(c) > 3 and c[3])
        draw_contact(x, y_branch, kind, idx, negate, width=seg)
        x += seg


def build_exercise(ox, oy_top, ej) -> float:
    """Dibuja un ejercicio con esquina superior izquierda en (ox, oy_top).
    Devuelve la coordenada Y inferior usada (mas negativa)."""
    rows = ej["rows"]
    n = len(rows)
    timers = ej.get("timers", {})
    counters = ej.get("counters", {})

    y_positions = []
    y = oy_top - TITLE_GAP
    for row in rows:
        y_positions.append(y)
        y -= ROW_H

    max_contacts = max((len(row[0]) for row in rows), default=1)
    right_rail_x = ox + LEFT_MARGIN + max(max_contacts, 1) * CONTACT_W + COIL_GAP + 200

    for row, y in zip(rows, y_positions):
        is_pure_branch = row[1] is None and len(row) > 2 and row[2] is not None
        if is_pure_branch:
            continue
        build_row(ox, y, row, timers, counters, right_rail_x)

    for row, y in zip(rows, y_positions):
        if len(row) > 2 and row[2] is not None:
            ref_row_idx, _ = row[2]
            y_ref = y_positions[ref_row_idx - 1]
            build_branch(ox, y_ref, ref_row_idx, row, timers, counters)

    top_rail_y = oy_top - TITLE_GAP + ROW_H / 2.0
    bottom_rail_y = y_positions[-1] - ROW_H / 2.0
    entline(ox, top_rail_y, ox, bottom_rail_y, color=1)
    entline(right_rail_x, top_rail_y, right_rail_x, bottom_rail_y, color=1)

    n_str = ej["slug"].split("_")[0]
    enttext(ox, oy_top, 22, f"EJ{n_str} - {ej['titulo']}", color=2)

    return bottom_rail_y - BLOCK_GAP


def main():
    lines.append(";; Generado por build_ladder_lisp.py -- 9 ladders reales de los ejercicios Zelio")
    lines.append("(defun c:DIBUJARLADDERS ()")
    lines.append('  (command "_.UNDO" "_M")')

    ox = 0.0
    oy = 0.0
    for ej in PROGRAMAS:
        oy = build_exercise(ox, oy, ej)

    lines.append('  (princ "\\nListo: 9 ladders dibujados.")')
    lines.append("  (princ)")
    lines.append(")")
    lines.append('(princ "\\nEscribi DIBUJARLADDERS y Enter para dibujar los 9 ladders.")')
    lines.append("(princ)")

    body = "\n".join(lines[:2]) + "\n" + "\n".join(f"  {l}" for l in lines[2:-4]) + "\n" + "\n".join(lines[-4:])
    OUT.write_text(body, encoding="utf-8")
    print(f"OK {OUT} ({len(lines)} formas lisp aprox, {OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
