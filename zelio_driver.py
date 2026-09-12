"""Drive ZelioSoft2 V5.4.3's ladder-list editor to build a program from a spec.

Safety note: ZelioSoft2 is a 32-bit MFC app. Do NOT drive it with pywinauto's
win32 backend from 64-bit Python — sending native window messages/clicks
across that bitness boundary crashed the app during development. pywinauto
is used here ONLY to locate the window rect (read-only, no messages sent to
its controls). All actual input goes through pyautogui, which injects input
at the OS level (SendInput) instead of messaging the target process
directly — this is what worked without crashing anything all session.

Coordinates throughout are relative to the ZelioSoft2 client area, so this
keeps working if the window moves. Re-run `locate()` if the window moves
after you already have a `Ctx`.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import pyautogui
import win32api
import win32gui
from pywinauto import Desktop

pyautogui.PAUSE = 0.05
pyautogui.FAILSAFE = False


# --- window location -------------------------------------------------------

# Every pixel constant in this file (ROW0_Y, COL_X, TOOLBAR_Y, ...) was
# measured off computer-use screenshots, which render at a logical
# 1456x819 canvas regardless of the real screen resolution. pyautogui
# operates in real screen pixels. Scale factor found by comparing
# pyautogui.size() (1920x1080 here) to that logical canvas — recompute if
# the real screen resolution ever differs from 1920x1080.
SCALE = 1920 / 1456


@dataclass
class Ctx:
    left: int
    top: int

    def to_screen(self, x: int, y: int) -> tuple[int, int]:
        return round(self.left + x * SCALE), round(self.top + y * SCALE)


def locate() -> Ctx:
    """Find the running ZelioSoft2 window and return its client-area origin."""
    wins = [w for w in Desktop(backend="win32").windows() if w.window_text().startswith("ZelioSoft 2")]
    if not wins:
        raise RuntimeError("ZelioSoft 2 window not found — open it first")
    w = max(wins, key=lambda w: (w.rectangle().right - w.rectangle().left))
    # GetWindowRect() on a maximized window reports an invisible ~8px resize
    # border outside the visible frame (e.g. (-8,-8,1928,1040) on a
    # 1920x1080 screen) — the ROW0_Y/COL_X/TOOLBAR_Y constants below were
    # measured directly off full-screen screenshots (visible frame origin,
    # i.e. (0,0) for a maximized window), NOT the true client area (which
    # starts lower, past the title bar/menu/toolbar). So: clamp the raw
    # rect to the visible frame, don't use client_rect/client_to_screen
    # here (those measure past the chrome and double-subtract it).
    left, top, *_ = win32gui.GetWindowRect(w.handle)
    try:
        # popups only appear on hover when the window actually has focus;
        # Windows sometimes refuses this call from a background process
        # (foreground-lock) even though the window already is focused, in
        # which case there's nothing to fix — don't let it kill the script.
        win32gui.SetForegroundWindow(w.handle)
        time.sleep(0.3)
    except Exception:
        pass
    return Ctx(left=max(left, 0), top=max(top, 0))


# --- low level input --------------------------------------------------------

def click(ctx: Ctx, x: int, y: int) -> None:
    pyautogui.click(*ctx.to_screen(x, y))
    time.sleep(0.2)


def right_click(ctx: Ctx, x: int, y: int) -> None:
    pyautogui.rightClick(*ctx.to_screen(x, y))
    time.sleep(0.3)


def drag(ctx: Ctx, x1: int, y1: int, x2: int, y2: int, hold: float = 0.3) -> None:
    sx1, sy1 = ctx.to_screen(x1, y1)
    sx2, sy2 = ctx.to_screen(x2, y2)
    pyautogui.moveTo(sx1, sy1)
    time.sleep(0.15)
    pyautogui.mouseDown()
    time.sleep(hold)
    pyautogui.moveTo(sx2, sy2, duration=0.2)
    time.sleep(0.15)
    pyautogui.mouseUp()
    time.sleep(0.3)


def hold_click(ctx: Ctx, x: int, y: int, hold: float = 1.2) -> None:
    """Click-and-hold in place then release — used for the parallel-branch
    link toggle, which needs a real pause between down and up or it doesn't
    register (a plain instant click does not reliably trigger it)."""
    sx, sy = ctx.to_screen(x, y)
    pyautogui.moveTo(sx, sy)
    time.sleep(0.1)
    pyautogui.mouseDown()
    time.sleep(hold)
    pyautogui.mouseUp()
    time.sleep(0.3)


def ensure_capslock_off() -> None:
    if win32api.GetKeyState(0x14) & 1:  # VK_CAPITAL
        pyautogui.press("capslock")
        time.sleep(0.1)


def type_text(text: str) -> None:
    # long strings with spaces sometimes get swallowed by the grid's paste
    # path; typing short chunks is what worked reliably during development.
    # CapsLock state is whatever the user last left it at (seen ON mid-
    # session with no action of ours toggling it) — always normalize it
    # before typing, comments must not come out case-inverted.
    ensure_capslock_off()
    for chunk in text.split(" "):
        pyautogui.typewrite(chunk, interval=0.01)
        pyautogui.press("space")
    pyautogui.press("backspace")  # drop the trailing space we just typed


# --- grid geometry -----------------------------------------------------------
# Measured on a maximized ZelioSoft2 window, "Introducción Ladder" tab,
# SR2A101BD/FU module (5 contact columns + coil column). Re-measure via a
# screenshot if the window isn't maximized or the module type changes the
# column count.

ROW0_Y = 130          # y of row 001's contact line
ROW_H = 53            # px between consecutive row numbers
COL_X = {1: 118, 2: 293, 3: 467, 4: 642, 5: 817}  # Contacto1..5 centers
COL_BORDER_X = {0: 33, 1: 207, 2: 381, 3: 556, 4: 731, 5: 906}  # right border of col N (for links); 0 = left edge of Contacto1
COIL_X = 990

TOOLBAR_Y = 727
TOOLBAR_ICON_X = {"I": 27, "O": 172, "M": 124, "T": 217}  # inputs, outputs, memory, timers


def row_y(row: int) -> int:
    return ROW0_Y + (row - 1) * ROW_H


# --- popup list handling -----------------------------------------------------
# Hovering a toolbar icon opens a floating list (e.g. "Entradas DIG": I1..I6)
# anchored near the cursor. Row spacing inside it is ~10.7px, but the anchor
# position isn't perfectly fixed — for reliability these are the absolute Y
# coordinates found empirically at TOOLBAR_Y=727; re-derive with a
# screenshot+zoom if the window size/DPI differs.
INPUT_POPUP_Y = {1: 660, 2: 671, 3: 682, 4: 693, 5: 704, 6: 714}   # I1..I6
OUTPUT_POPUP_ROW_Y = {1: 681, 2: 692, 3: 703, 4: 714}               # Q1..Q4 rows
OUTPUT_POPUP_COL_X = {"label": 186, "direct": 210, "set": 234, "reset": 249}


def hover_toolbar(ctx: Ctx, icon: str) -> None:
    x = TOOLBAR_ICON_X[icon]
    sx, sy = ctx.to_screen(x, TOOLBAR_Y)
    # An instant cursor teleport to a coordinate the cursor is already
    # logically "at" doesn't always generate a fresh WM_MOUSEMOVE the app's
    # hover-popup logic notices (bit the very first call in a script, when
    # the cursor starts somewhere unrelated, this was fine — but calling
    # this twice in a row from the same spot silently no-oped once). Always
    # approach from a different point and move gradually, not teleport.
    pyautogui.moveTo(sx - 50, sy - 50, duration=0.1)
    pyautogui.moveTo(sx, sy, duration=0.15)
    time.sleep(0.7)  # popup needs a beat to render


def place_input(ctx: Ctx, input_no: int, row: int, col: int) -> None:
    """Drag Ix from the Entradas DIG popup into Contacto{col} of `row`."""
    hover_toolbar(ctx, "I")
    drag(ctx, 40, INPUT_POPUP_Y[input_no], COL_X[col], row_y(row))


def place_output_contact(ctx: Ctx, output_no: int, row: int, col: int) -> None:
    """Drag Qx (as a plain contact, not a coil) from the Salidas DIG popup."""
    hover_toolbar(ctx, "O")
    y = OUTPUT_POPUP_ROW_Y[output_no]
    drag(ctx, OUTPUT_POPUP_COL_X["label"], y, COL_X[col], row_y(row))


def place_coil(ctx: Ctx, output_no: int, row: int, kind: str = "direct") -> None:
    """kind: 'direct' ('[' plain coil), 'set' (S), or 'reset' (R).
    Zelio allows at most one direct coil OR one set+one reset per output —
    a second one of the same kind for the same address is silently
    rejected (the drag just does nothing, no error)."""
    hover_toolbar(ctx, "O")
    y = OUTPUT_POPUP_ROW_Y[output_no]
    x = OUTPUT_POPUP_COL_X[kind]
    drag(ctx, x, y, COIL_X, row_y(row))


def _set_contact_state(ctx: Ctx, row: int, col: int, want_nc: bool) -> None:
    """Right-click a placed contact -> 'Normalmente abierto' (NA, +10y) or
    'Normalmente cerrado' (NC, +27y) — this is NOT a toggle, each call
    picks an absolute state (verified live: the menu always lists both
    options with a checkmark on whichever is current, at these fixed
    offsets regardless of current state). Coils have a different, shorter
    context menu without NA/NC entries — don't call this on a coil."""
    x, y = COL_X[col], row_y(row)
    right_click(ctx, x, y)
    click(ctx, x + 27, y + (27 if want_nc else 10))


def toggle_nc(ctx: Ctx, row: int, col: int) -> None:
    _set_contact_state(ctx, row, col, want_nc=True)


def toggle_na(ctx: Ctx, row: int, col: int) -> None:
    _set_contact_state(ctx, row, col, want_nc=False)


def delete_element(ctx: Ctx, x: int, y: int, menu_dy: int = 124) -> None:
    """Right-click -> Eliminar. menu_dy varies with menu length (contacts
    have NA/NC + Ventana de parámetros above Eliminar => ~124; coils have
    a shorter menu => different offset). Prefer verifying with a screenshot
    over trusting a hardcoded offset when in doubt."""
    right_click(ctx, x, y)
    click(ctx, x, y + menu_dy)


def wire_through(ctx: Ctx, row: int, col: int) -> None:
    """A single click on an empty cell places a bare unassigned-contact
    symbol, which reads visually as 'wired through' with no logic
    attached. Toggles on a second click, so only call this once per cell."""
    click(ctx, COL_X[col], row_y(row))


def link_parallel(ctx: Ctx, col: int, row_top: int, row_bottom: int, side: str = "left") -> None:
    """Create the vertical link that makes a contact in `row_bottom` a
    parallel branch of the contact in the same `col` of `row_top` (seal-in
    / self-latch topology). Call twice per branch — side='left' AND
    side='right' — to close the loop on both edges of the column.

    This is a hard TOGGLE tied to click parity on that exact segment: if
    you're unsure whether a link already exists here, screenshot and zoom
    first rather than calling this again blindly.
    """
    x = COL_BORDER_X[col - 1] if side == "left" else COL_BORDER_X[col]
    y = row_y(row_top) + 31  # the row-to-row seam sits ~31px below a row's contact line
    hold_click(ctx, x, y, hold=1.5)


def set_comment(ctx: Ctx, kind: str, number: int, text: str) -> None:
    """kind: 'I' or 'O'. Opens the same popup used for placing elements and
    edits its Comentario column in place. The Salidas popup has extra
    columns ('[', 'S', 'R' — direct/set/reset coil pickers) before its own
    Comentario column, so that column sits further right than in the
    Entradas popup — 93 vs 255, verified by zooming into each popup."""
    hover_toolbar(ctx, kind)
    rows = INPUT_POPUP_Y if kind == "I" else OUTPUT_POPUP_ROW_Y
    comment_x = 93 if kind == "I" else 270
    y = rows[number]
    click(ctx, comment_x, y)
    time.sleep(0.2)
    type_text(text)
    pyautogui.press("enter")
    time.sleep(0.3)


# --- counters -------------------------------------------------------------------
# Counter popup ("Contadores", hover icon at TOOLBAR_ICON_X["Counter"]) lists
# C1..CV, same two-block layout as timers. Each row: label (drag to Contacto
# -> contact reading "preset reached" bit) + C (increment coil) + D
# (decrement coil) + R (reset coil, forces count back to 0).
_COUNTER_POPUP_Y = {1: 575, 2: 585, 3: 595}
_COUNTER_LABEL_X = 265
_COUNTER_CCOIL_X = 291
_COUNTER_RCOIL_X = 330
TOOLBAR_ICON_X["Counter"] = 262


def place_counter_contact(ctx: Ctx, counter_no: int, row: int, col: int) -> None:
    hover_toolbar(ctx, "Counter")
    drag(ctx, _COUNTER_LABEL_X, _COUNTER_POPUP_Y[counter_no], COL_X[col], row_y(row))


def place_counter_increment_coil(ctx: Ctx, counter_no: int, row: int) -> None:
    hover_toolbar(ctx, "Counter")
    drag(ctx, _COUNTER_CCOIL_X, _COUNTER_POPUP_Y[counter_no], COIL_X, row_y(row))


def place_counter_reset_coil(ctx: Ctx, counter_no: int, row: int) -> None:
    hover_toolbar(ctx, "Counter")
    drag(ctx, _COUNTER_RCOIL_X, _COUNTER_POPUP_Y[counter_no], COIL_X, row_y(row))


def set_counter_preset(ctx: Ctx, row: int, value: int) -> None:
    """Right-click the counter coil -> Ventana de parametros -> set preset
    count -> OK. The 'Contadores' dialog is laid out differently from the
    'Temporizador' one (no Duracion/Unidad -- instead a single 'Valor que
    se desea alcanzar' spinbox labeled 'Impulsos', defaulting to the
    'Salida ON cuando el valor alcanza la preseleccion' radio already
    selected). Field coordinates verified live; dialog is centered on the
    window regardless of which coil was right-clicked, same as timers."""
    x, y = COIL_X, row_y(row)
    right_click(ctx, x, y)
    click(ctx, x + 73, y + 10)  # "Ventana de parametros"
    time.sleep(0.5)
    pyautogui.tripleClick(*ctx.to_screen(610, 345))  # Impulsos field
    pyautogui.typewrite(str(value), interval=0.02)
    click(ctx, 866, 298)  # OK


# --- app-level actions --------------------------------------------------------

# --- timers -------------------------------------------------------------------
# Timer popup ("Temporizadores", hover icon "T") lists T1..TV split into two
# side-by-side blocks (T1-TE on the left, TF-TV on the right) unlike the
# single-column I/O popups. Coordinates below are for the left block only
# (T1-T3), row height ~10px starting at y=575 for T1. Each row has: label
# (drag to a Contacto column -> places a contact reading the timer's DONE
# bit) and a "T" column (drag to Bobina -> places the "Comando"/enable coil,
# i.e. the timer counts while this coil's rung is energized). There's also
# an "R" column (Reset coil, forces accumulated time to 0) not used here.
_TIMER_POPUP_Y = {1: 575, 2: 585, 3: 595}
_TIMER_LABEL_X = 228
_TIMER_TCOIL_X = 250


def place_timer_contact(ctx: Ctx, timer_no: int, row: int, col: int) -> None:
    hover_toolbar(ctx, "T")
    drag(ctx, _TIMER_LABEL_X, _TIMER_POPUP_Y[timer_no], COL_X[col], row_y(row))


def place_timer_coil(ctx: Ctx, timer_no: int, row: int) -> None:
    hover_toolbar(ctx, "T")
    drag(ctx, _TIMER_TCOIL_X, _TIMER_POPUP_Y[timer_no], COIL_X, row_y(row))


def set_timer_duration(ctx: Ctx, row: int, seconds: float) -> None:
    """Right-click the timer coil -> Ventana de parametros -> set Duracion
    (default Funcion A = on-delay, unit S already selected by default) ->
    OK. The 'Ventana de parametros' context-menu entry is relative to the
    right-click point, but the dialog itself opens CENTERED ON THE WINDOW
    regardless of which coil was clicked -- its field coordinates below are
    therefore absolute (measured live), not offsets from (x, y).

    The Duracion field is a masked "XXX.X" numeric input, NOT a normal text
    box: it silently drops any "." you type and just shifts digits through
    a fixed 4-digit window (typing "10.0" via typewrite produced "100.0" ->
    garbled, and a naive select-all+retype of "10.0" landed on "000.1" then
    "100_" -- the dot is discarded, so "10.0" and "100" type identically).
    The reliable way: Ctrl+A, Delete, then type exactly 4 digits with no
    dot, computed as tenths of a second zero-padded to 4 digits (10.0s ->
    "0100", 5.0s -> "0050") -- verified live against the field's own
    "XXX.X" display. Always verify a changed duration by reopening this
    dialog once per file if anything about the flow seems off; a value
    that silently failed to commit (stayed at a stale residual like
    "001.0" from a previous edit in the same session) is the single
    biggest time-sink hit while building these ladder programs."""
    x, y = COIL_X, row_y(row)
    right_click(ctx, x, y)
    click(ctx, x + 73, y + 10)  # "Ventana de parametros"
    time.sleep(0.5)
    field = ctx.to_screen(543, 538)
    pyautogui.click(*field)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press("delete")
    tenths = round(seconds * 10)
    pyautogui.typewrite(f"{tenths:04d}", interval=0.05)
    click(ctx, 987, 267)  # OK


def save(ctx: Ctx) -> None:
    pyautogui.hotkey("ctrl", "s")
    time.sleep(1.5)


def save_as(ctx: Ctx, path: str) -> None:
    pyautogui.hotkey("ctrl", "s")
    time.sleep(1.5)
    pyautogui.hotkey("ctrl", "a")  # select whatever's in the filename box
    pyautogui.typewrite(path, interval=0.01)
    pyautogui.press("enter")
    time.sleep(1.5)


def enter_simulation(ctx: Ctx) -> None:
    """Modo menu -> Simulación. Does NOT press Run — the panels only appear,
    and inputs only do anything, after that (see press_run()). Menu bar
    coordinates are for a maximized window; re-locate with a screenshot if
    not maximized."""
    click(ctx, 116, 25)
    time.sleep(0.3)
    click(ctx, 149, 59)
    time.sleep(1.5)


def press_run(ctx: Ctx) -> None:
    """Simulación menu -> Inic y Run. Required before toggling any input has
    an effect, and before the Entradas/Salidas DIG panels can be read —
    switches visibly move even without this but the PLC scan isn't
    actually running, so nothing propagates. Safe to call again if
    already running (menu item is a no-op re-click, not a toggle)."""
    click(ctx, 121, 25)
    time.sleep(0.3)
    click(ctx, 142, 42)
    time.sleep(1.0)


def stop_simulation(ctx: Ctx) -> None:
    """Simulación menu -> Stop. Resets every input/output/timer/counter to
    its power-on default — use this to get a clean slate between test runs
    rather than trusting leftover state from a previous scenario."""
    click(ctx, 121, 25)
    time.sleep(0.3)
    click(ctx, 131, 76)
    time.sleep(0.5)


def exit_simulation(ctx: Ctx) -> None:
    """Modo menu -> Edición. Returns to the ladder editor; any unsaved
    ladder edits from before entering simulation are untouched (simulation
    mode doesn't modify the program, only runs it)."""
    click(ctx, 76, 25)
    time.sleep(0.3)
    click(ctx, 102, 42)
    time.sleep(0.5)


def get_hwnd():
    """Raw win32 handle of the main ZelioSoft2 window, for the handful of
    operations pyautogui/UIA can't do cleanly (force_repaint)."""
    wins = [w for w in Desktop(backend="win32").windows() if w.window_text().startswith("ZelioSoft 2")]
    if not wins:
        raise RuntimeError("ZelioSoft 2 window not found — open it first")
    return max(wins, key=lambda w: (w.rectangle().right - w.rectangle().left)).handle


def force_repaint() -> None:
    """The floating Entradas/Salidas DIG panels (and sometimes the ladder
    grid's coil-fill rendering) cache a stale bitmap and do NOT reliably
    repaint on their own after a state change — reading them right after a
    click frequently returns the *previous* value, not the current one.
    The only fix found that works every time is a real restore-then-
    maximize cycle, done here via ShowWindow (not by clicking the window's
    control-box icons — clicking those by hardcoded pixel coordinates cost
    an accidental full app close mid-session once, because the icon
    positions shift between maximized/restored layouts). Call this
    immediately before any read_inputs()/read_outputs()/screenshot() call
    whose result actually matters."""
    import win32con

    hwnd = get_hwnd()
    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    time.sleep(0.15)
    win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
    time.sleep(0.3)


def window_rect() -> tuple[int, int, int, int]:
    """Current (left, top, right, bottom) of the main window in real screen
    pixels, clamped to the visible frame (see the note in locate())."""
    hwnd = get_hwnd()
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    return max(left, 0), max(top, 0), right, bottom


def screenshot(save_path: str, repaint: bool = True) -> str:
    """Save a PNG of just the ZelioSoft2 window (not the whole screen) to
    `save_path` and return that path. This is the primary way an agent
    WITHOUT desktop/vision-computer-use access gets to 'see' the app —
    read the saved file with whatever image-reading tool is available.
    `repaint=True` (default) calls force_repaint() first so the capture
    reflects real current state rather than a stale cached frame."""
    from PIL import ImageGrab

    if repaint:
        force_repaint()
    img = ImageGrab.grab(bbox=window_rect())
    img.save(save_path)
    return save_path


def open_file(path: str) -> None:
    """Archivo -> Abrir un programa existente, type the full path into the
    native Open dialog's filename field, Enter. Requires ZelioSoft2 to
    already be running — use launch_and_open() instead if it might not be.
    If the current document has unsaved changes ZelioSoft2 will prompt to
    save first — that dialog is NOT handled here (deliberately: don't
    silently discard someone's unsaved ladder edits), it will just sit
    there waiting; check for it if this call seems to hang."""
    pyautogui.hotkey("ctrl", "o")
    time.sleep(1.0)
    pyautogui.typewrite(path, interval=0.01)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(1.5)


def is_running() -> bool:
    """True if a ZelioSoft2 window is currently open."""
    try:
        get_hwnd()
        return True
    except RuntimeError:
        return False


def launch_and_open(path: str, wait: float = 4.0) -> Ctx:
    """Open a .zm2 file the simplest, most robust way there is: hand it to
    Windows' own file association (`os.startfile`), exactly like
    double-clicking the file in Explorer — this launches ZelioSoft2 (if not
    already running) with that file loaded directly, no menu automation or
    Open-dialog typing involved at all. If ZelioSoft2 is ALREADY running
    with a DIFFERENT file open, this opens a second instance rather than
    reusing the first (ZelioSoft2 does not appear to support reusing an
    existing instance for a second file) — check is_running() first and use
    open_file() instead if you specifically want to reuse the current
    window. Returns the new window's Ctx once it's up."""
    import os

    p = Path(path).resolve()
    if not p.exists():
        raise FileNotFoundError(p)
    os.startfile(str(p))
    time.sleep(wait)
    return locate()


# --- simulation verification (UIA-assisted, no eyeballing screenshots) ------
# The "Coherencia del programa" result panel draws its content with raw GDI
# (verified live: its UIA subtree is just a TitleBar + Cerrar button, no
# text/list control exposed) -- there's no way to read pass/fail
# programmatically there, screenshot+zoom is still required for that one.
#
# The "Entradas DIG"/"Salidas DIG" simulation panels are DIFFERENT: each
# I1..I6 / Q1..Q4 cell is a real (if unnamed) UIA Pane control, so pywinauto
# UIA (read-only, safe -- distinct from the win32-backend click risk noted
# at the top of this file) can locate their exact screen rects. Combined
# with a pixel-color read (PIL.ImageGrab) at each rect's center, this gives
# a real boolean read of every input/output LED without Claude looking at
# a screenshot at all. Colors calibrated live on this machine's theme:
#   Salidas (outputs): OFF=(66,140,140) ON=(24,140,206)   -- blue channel decides
#   Entradas (inputs):  OFF=(132,132,132) ON=(255,24,8)    -- red channel decides
# Re-calibrate both if this ever looks wrong (Windows theme/DPI change).

def _panel_led_rects(panel_title: str) -> list[tuple[int, int, int, int]]:
    """Find the Entradas DIG / Salidas DIG floating panel via UIA and return
    every LED's (left, top, right, bottom) in real screen pixels, grouped
    into rows (top-to-bottom) and left-to-right within each row. The panel
    can be ONE row (e.g. a 6-input module: I1..I6) or TWO stacked rows (e.g.
    a 12-input module: I1..I6 then IB..IG) — the labels above each switch
    are drawn with raw GDI, not real UIA text, so there is nothing to read
    except geometry. Raises if the panel isn't open — it only exists in Modo
    Simulacion after Run."""
    from pywinauto import Desktop

    wins = [w for w in Desktop(backend="uia").windows() if w.window_text().startswith("ZelioSoft")]
    if not wins:
        raise RuntimeError("ZelioSoft 2 window not found")
    panels = [c for c in wins[0].descendants() if c.window_text() == panel_title and c.friendly_class_name() == "Dialog"]
    if not panels:
        raise RuntimeError(f"'{panel_title}' panel not found — enter Modo Simulacion and press Run first")
    leds = [c for c in panels[0].descendants() if c.friendly_class_name() == "Pane" and c.window_text() == ""]
    rects = [(r.left, r.top, r.right, r.bottom) for r in (c.rectangle() for c in leds)]

    # Cluster into rows by `top` (tolerance covers sub-pixel/DPI jitter
    # between switches placed in the "same" visual row), then sort each
    # row left-to-right, then rows top-to-bottom.
    rects.sort(key=lambda t: (t[1], t[0]))
    rows: list[list[tuple[int, int, int, int]]] = []
    for rect in rects:
        if rows and abs(rect[1] - rows[-1][0][1]) <= 8:
            rows[-1].append(rect)
        else:
            rows.append([rect])
    for row in rows:
        row.sort(key=lambda t: t[0])
    return [rect for row in rows for rect in row]


def _led_names(panel_title: str, count: int) -> list[str]:
    """Map a flattened, row-major LED list to Zelio address names, for the
    two module layouts this project has actually seen. Falls back to
    positional names ('I_0', 'Q_3', ...) for an unrecognized count rather
    than raising, so a new/untested module still returns *something*
    inspectable instead of crashing the whole read."""
    if panel_title == "Entradas DIG":
        if count <= 6:
            return [f"I{i}" for i in range(1, count + 1)]
        if count <= 12:
            first_row = [f"I{i}" for i in range(1, 7)]
            second_row = [f"I{chr(ord('B') + i)}" for i in range(count - 6)]
            return first_row + second_row
    elif panel_title == "Salidas DIG":
        if count <= 6:
            return [f"Q{i}" for i in range(1, count + 1)]
        if count <= 8:
            first_row = [f"Q{i}" for i in range(1, 7)]
            second_row = [f"Q{i}" for i in range(7, count + 1)]
            return first_row + second_row
    prefix = "I" if panel_title == "Entradas DIG" else "Q"
    return [f"{prefix}_{i}" for i in range(count)]


def read_outputs(repaint: bool = True) -> dict[str, bool]:
    """Read every Q output's lamp state directly from pixel color — no
    screenshot needed, just this function's return value, e.g.
    {'Q1': True, 'Q2': False, ...}. `repaint=True` (default) forces a
    repaint first (see force_repaint()): the panel's cached bitmap goes
    stale even for this pixel-level read, not just for human screenshots —
    skip it only if you already just repainted a moment ago."""
    from PIL import ImageGrab

    if repaint:
        force_repaint()
    img = ImageGrab.grab()
    rects = _panel_led_rects("Salidas DIG")
    names = _led_names("Salidas DIG", len(rects))
    out = {}
    for name, (l, t, r, b) in zip(names, rects):
        px = img.getpixel(((l + r) // 2, (t + b) // 2))
        out[name] = px[2] > 180  # blue channel: ON=206, OFF=140
    return out


def read_inputs(repaint: bool = True) -> dict[str, bool]:
    """Read every input switch's state, e.g. {'I1': False, 'IB': True, ...}.
    `repaint=True` (default) forces a repaint first (see force_repaint())."""
    from PIL import ImageGrab

    if repaint:
        force_repaint()
    img = ImageGrab.grab()
    rects = _panel_led_rects("Entradas DIG")
    names = _led_names("Entradas DIG", len(rects))
    out = {}
    for name, (l, t, r, b) in zip(names, rects):
        px = img.getpixel(((l + r) // 2, (t + b) // 2))
        out[name] = px[0] > 200  # red channel: ON=255, OFF=132
    return out


def set_input(name: str, on: bool) -> None:
    """Click switch `name` (e.g. 'I1', 'IB') in the Entradas DIG panel, but
    only if it isn't already in the requested state (reads first via
    read_inputs, so this is idempotent — safe to call repeatedly with the
    same target state)."""
    rects = _panel_led_rects("Entradas DIG")
    names = _led_names("Entradas DIG", len(rects))
    if name not in names:
        raise ValueError(f"{name!r} not found in Entradas DIG panel (available: {names})")
    l, t, r, b = rects[names.index(name)]
    if read_inputs().get(name) == on:
        return
    pyautogui.click((l + r) // 2, (t + b) // 2)
    time.sleep(0.3)


def assert_outputs(expected: dict[str, bool], msg: str = "") -> None:
    """Read all outputs and raise AssertionError with a clear diff if any
    expected output doesn't match. Only checks keys present in `expected`
    -- pass e.g. {'Q1': True, 'Q2': False} to check just those two."""
    actual = read_outputs()
    mismatches = [(q, want, actual.get(q)) for q, want in expected.items() if actual.get(q) != want]
    if mismatches:
        detail = ", ".join(f"{q}: esperaba {want}, es {got}" for q, want, got in mismatches)
        raise AssertionError(f"{msg + ': ' if msg else ''}{detail} (estado completo: {actual})")


def run_scenario(steps: list[tuple[dict[str, bool], dict[str, bool], str]], settle: float = 1.0) -> None:
    """High-level test harness. `steps` is a list of
    (input_changes, expected_outputs, label) tuples, applied in order:
    for each step, set the given inputs (set_input for each key/value in
    input_changes), wait `settle` seconds, then assert_outputs against
    expected_outputs (label used in the failure message). Stops at the
    first failing step (raises AssertionError) -- run remaining steps
    manually to see how far a fix got if debugging.

    Example:
        z.run_scenario([
            ({'I1': True}, {}, "solo mano izquierda: no debe prender nada"),
            ({'I2': True}, {'Q1': True}, "ambas manos: Q1 prende"),
            ({'I1': False}, {'Q1': False}, "suelta una mano: corta ya"),
        ])
    """
    for input_changes, expected, label in steps:
        for name, val in input_changes.items():
            set_input(name, val)
        time.sleep(settle)
        assert_outputs(expected, msg=label)
    print(f"run_scenario: {len(steps)} pasos OK")


if __name__ == "__main__":
    ctx = locate()
    print("ZelioSoft2 client origin:", ctx)
