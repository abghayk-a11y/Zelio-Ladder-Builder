"""Declarative ladder-program builder on top of zelio_driver.

Instead of hand-writing ~15 driver calls per exercise (what every exercise
in this session did), describe the program as a list of rows and call
build_program() once. Handles contact placement, NA/NC inversion, coil
placement (direct/set/reset for outputs, run for timers, inc/reset for
counters), wiring empty columns, and parallel-branch links -- all the
repeated bookkeeping that caused most of the coordinate/wiring bugs when
done by hand.

Row spec (a dict):
    {
        "contacts": [(col, kind, number), ...] or [(col, kind, number, nc), ...],
            kind: "I" (input), "O" (output feedback contact), "T" (timer
            done bit), "C" (counter preset-reached bit). nc defaults to
            False (NA); pass True for an inverted/NC contact.
        "coil": (kind, number, func) or None,
            kind "O": func "direct" | "set" | "reset"
            kind "T": func ignored, always the timer's enable/"Comando" coil
            kind "C": func "inc" | "reset"
        "branch_of": (row_number, col) or None,
            marks this row as a parallel-branch of `row_number`'s same
            `col` (seal-in / OR technique) -- no coil, no extra wiring
            beyond the branch's own contact (wiring a branch row further
            breaks 'Coherencia del programa': verified twice building
            exercises 4 and 6 by hand).
    }

Row numbers are implicit: 1-based, in list order.

Example (motor start/stop with interlock, exercise 1's simple version):
    build_program(ctx, [
        {"contacts": [(1, "I", 1), (2, "I", 2, True), (3, "O", 2, True)],
         "coil": ("O", 1, "direct")},
        {"contacts": [(1, "I", 2), (2, "I", 1, True), (3, "O", 1, True)],
         "coil": ("O", 2, "direct")},
    ])
"""
from __future__ import annotations

import zelio_driver as z

_PLACE_CONTACT = {
    "I": z.place_input,
    "O": z.place_output_contact,
    "T": z.place_timer_contact,
    "C": z.place_counter_contact,
}


def _place_contact(ctx, kind: str, number: int, row: int, col: int, nc: bool) -> None:
    fn = _PLACE_CONTACT.get(kind)
    if fn is None:
        raise ValueError(f"unknown contact kind {kind!r} (expected I/O/T/C)")
    fn(ctx, number, row, col)
    if nc:
        z.toggle_nc(ctx, row, col)


def _place_coil(ctx, kind: str, number: int, row: int, func: str) -> None:
    if kind == "O":
        z.place_coil(ctx, number, row, func)
    elif kind == "T":
        z.place_timer_coil(ctx, number, row)
    elif kind == "C":
        if func == "inc":
            z.place_counter_increment_coil(ctx, number, row)
        elif func == "reset":
            z.place_counter_reset_coil(ctx, number, row)
        else:
            raise ValueError(f"counter coil func must be 'inc' or 'reset', got {func!r}")
    else:
        raise ValueError(f"unknown coil kind {kind!r} (expected O/T/C)")


def build_program(ctx, rows: list[dict]) -> None:
    used_cols_per_row: list[set[int]] = []

    for row_no, row in enumerate(rows, start=1):
        used = set()
        for spec in row.get("contacts", []):
            col, kind, number = spec[0], spec[1], spec[2]
            nc = spec[3] if len(spec) > 3 else False
            _place_contact(ctx, kind, number, row_no, col, nc)
            used.add(col)
        coil = row.get("coil")
        if coil is not None:
            kind, number, func = coil
            _place_coil(ctx, kind, number, row_no, func)
        used_cols_per_row.append(used)

    # wire empty Contacto columns -- but NOT for branch rows, which must
    # stop exactly at their own contact (ponytail: learned this the hard
    # way, wiring past a branch's contact breaks coherence every time).
    for row_no, row in enumerate(rows, start=1):
        if row.get("branch_of") is not None:
            continue
        used = used_cols_per_row[row_no - 1]
        for col in (1, 2, 3, 4, 5):
            if col not in used:
                z.click(ctx, z.COL_X[col], z.row_y(row_no))

    # parallel-branch links, once every row/contact exists
    for row_no, row in enumerate(rows, start=1):
        branch = row.get("branch_of")
        if branch is not None:
            top_row, col = branch
            if row_no != top_row + 1:
                raise ValueError(
                    f"branch row {row_no} branches off row {top_row} but isn't "
                    f"immediately after it -- link_parallel() clicks the seam "
                    f"right below top_row, so a gap links the wrong rows silently. "
                    f"Move this branch row to position {top_row + 1}."
                )
            z.link_parallel(ctx, col, top_row, row_no, side="left")
            z.link_parallel(ctx, col, top_row, row_no, side="right")


# --- row-building shortcuts --------------------------------------------------
# Every exercise built this session repeated the same two shapes over and
# over: a Set row + a Reset row for one output, and a branch row for an OR
# condition. These just save re-typing the row-dict boilerplate -- they
# return plain row dicts, so mix them freely with hand-written rows in the
# list passed to build_program().

def set_reset_pair(output_num: int, set_contacts: list[tuple], reset_contacts: list[tuple]) -> list[dict]:
    """Two rows: SET `output_num` on `set_contacts`, RESET it on
    `reset_contacts`. Each contacts list is the same (col, kind, number[, nc])
    tuples build_program() takes directly."""
    return [
        {"contacts": set_contacts, "coil": ("O", output_num, "set")},
        {"contacts": reset_contacts, "coil": ("O", output_num, "reset")},
    ]


def branch_row(top_row: int, col: int, contacts: list[tuple]) -> dict:
    """One parallel-branch row hanging off `top_row`'s `col` (seal-in / OR
    technique) -- no coil, wired only up to its own contact. `top_row` is
    the 1-based row number of the row it parallels.

    MUST be placed immediately after `top_row` in the rows list (i.e. this
    dict becomes row `top_row + 1`) -- link_parallel()'s click lands on the
    seam directly below `top_row`, so a non-adjacent branch silently links
    the wrong two rows instead of raising an error. Verified live: placing
    a branch at row 3 for top_row=1 (with row 2 in between) created the
    link between rows 1-2, not 1-3."""
    return {"contacts": contacts, "coil": None, "branch_of": (top_row, col)}


def timer_enable_row(timer_no: int, enable_contacts: list[tuple]) -> dict:
    """Row dict for a timer's enable/'Comando' coil -- the 'run this timer
    while some contact is true' row seen in every timed exercise (semaforo,
    puerta, batch, ...). After build_program places it, set the duration
    with z.set_timer_duration(ctx, that_row_number, seconds) -- duration is
    a separate immediate driver call, not part of the deferred row spec."""
    return {"contacts": enable_contacts, "coil": ("T", timer_no, "run")}


def set_comments(ctx, inputs: dict[int, str] | None = None, outputs: dict[int, str] | None = None) -> None:
    for num, text in (inputs or {}).items():
        z.set_comment(ctx, "I", num, text)
    for num, text in (outputs or {}).items():
        z.set_comment(ctx, "O", num, text)
