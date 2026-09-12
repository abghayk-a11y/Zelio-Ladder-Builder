"""MCP server exposing live control of the real ZelioSoft2 V5.4.3 desktop
app: open a program, run its simulation, read every input/output, take a
screenshot. This is for an agent that can run Python but has NO
computer-use/screen-control capability of its own — everything here is
plain OS-level automation (pyautogui + pywinauto + win32 APIs) wrapped as
MCP tools, not a request for screen-control consent.

Use this together with server.py (build_ladder_program etc.): build a file
there, then open + simulate + verify it here — the debugging loop for
whatever program *any* session built, not tied to one exercise.

Run standalone for a quick manual check:
    python desktop_server.py
"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Optional

from mcp.server.fastmcp import FastMCP

import zelio_driver as z

mcp = FastMCP(
    name="zelio-desktop-control",
    instructions=(
        "Drive the real ZelioSoft2 V5.4.3 desktop app to open and debug a "
        ".zm2 ladder program, without needing computer-use/screen-control "
        "access. Typical flow: zelio_launch_and_open(path) -> "
        "zelio_enter_simulation() -> zelio_press_run() -> "
        "zelio_set_input('I1', True) -> zelio_read_io() to see what "
        "happened -> zelio_screenshot() if you also want to look at the "
        "ladder grid itself (coil colors, wiring) rather than just "
        "input/output booleans. Call zelio_force_repaint() before any read "
        "if a value looks like it didn't update — the app's simulation "
        "panels cache stale frames, a real, confirmed bug in ZelioSoft2 "
        "itself, not a fluke."
    ),
)


@mcp.tool()
def zelio_is_running() -> bool:
    """True if a ZelioSoft2 window is already open."""
    return z.is_running()


@mcp.tool()
def zelio_launch_and_open(path: str, wait_seconds: float = 4.0) -> dict:
    """Open a .zm2 file the same way double-clicking it in Explorer would:
    launches ZelioSoft2 if it isn't running, with that file loaded. If
    ZelioSoft2 is ALREADY open with a different file, this starts a SECOND
    instance rather than reusing the first — check zelio_is_running() and
    prefer zelio_open_file() if you want to reuse the current window (e.g.
    to avoid a duplicate-instance mess). Returns the window position found
    afterward, as confirmation it actually opened."""
    ctx = z.launch_and_open(path, wait=wait_seconds)
    return {"opened": True, "window_left": ctx.left, "window_top": ctx.top}


@mcp.tool()
def zelio_open_file(path: str) -> dict:
    """Open `path` in the ALREADY-RUNNING ZelioSoft2 window via File > Open
    (Ctrl+O), reusing that window instead of starting a new instance. If
    the current document has unsaved changes, ZelioSoft2 will prompt to
    save first — this tool does NOT dismiss that prompt (won't silently
    discard someone's edits), so check zelio_screenshot() if this seems to
    hang. Requires ZelioSoft2 to already be open — call
    zelio_launch_and_open() instead if you're not sure."""
    z.open_file(path)
    return {"opened": path}


@mcp.tool()
def zelio_force_repaint() -> dict:
    """Force the main window to fully redraw (restore-then-maximize cycle).
    ZelioSoft2's simulation panels genuinely cache stale bitmaps — a value
    that looks unchanged right after a click is often just an unrefreshed
    frame, not reality. Call this before any read you're about to trust,
    if you haven't already read something else (which itself repaints by
    default) in the last moment."""
    z.force_repaint()
    return {"ok": True}


@mcp.tool()
def zelio_enter_simulation() -> dict:
    """Modo -> Simulación. Does not press Run by itself — call
    zelio_press_run() next, inputs do nothing and the DIG panels don't even
    exist until Run has been pressed."""
    ctx = z.locate()
    z.enter_simulation(ctx)
    return {"mode": "simulacion"}


@mcp.tool()
def zelio_press_run() -> dict:
    """Simulación -> Inic y Run. Required once after entering simulation
    mode before any input toggle has an effect."""
    ctx = z.locate()
    z.press_run(ctx)
    return {"running": True}


@mcp.tool()
def zelio_stop_simulation() -> dict:
    """Simulación -> Stop. Resets every input/output/timer/counter back to
    its power-on default — the clean way to start a fresh test scenario
    rather than trusting whatever state a previous run left behind."""
    ctx = z.locate()
    z.stop_simulation(ctx)
    return {"running": False}


@mcp.tool()
def zelio_exit_simulation() -> dict:
    """Modo -> Edición. Returns to the ladder editor. Doesn't touch the
    program itself — any edits made before simulating are untouched."""
    ctx = z.locate()
    z.exit_simulation(ctx)
    return {"mode": "edicion"}


@mcp.tool()
def zelio_read_io() -> dict:
    """Read every digital input switch and output lamp's current state,
    e.g. {"inputs": {"I1": false, "I2": true, ...}, "outputs": {"Q1": true,
    ...}}. Names adapt to whatever module is actually loaded (I1..I6 only,
    or I1..I6 + IB..IG, etc — read the keys, don't assume a fixed set).
    Raises if the Entradas/Salidas DIG panels aren't open (enter simulation
    and press Run first)."""
    return {"inputs": z.read_inputs(), "outputs": z.read_outputs(repaint=False)}


@mcp.tool()
def zelio_set_input(name: str, on: bool) -> dict:
    """Set input switch `name` (e.g. "I1", "IB") to `on`/off in the
    Entradas DIG panel. Idempotent — a no-op if it's already in that state.
    Requires simulation Run to already be active."""
    z.set_input(name, on)
    return {"inputs": z.read_inputs(repaint=False)}


@mcp.tool()
def zelio_screenshot(save_path: Optional[str] = None) -> dict:
    """Save a PNG of just the ZelioSoft2 window (ladder grid, simulation
    panels, whatever's currently showing) and return its path. This is the
    main way to actually *see* the app without computer-use access — read
    the returned file with whatever image-capable tool you have. Defaults
    to a fresh temp-file path if `save_path` isn't given."""
    if save_path is None:
        save_path = str(Path(tempfile.gettempdir()) / f"zelio_screenshot_{int(time.time())}.png")
    path = z.screenshot(save_path)
    return {"path": path}


if __name__ == "__main__":
    mcp.run()

# --- Wiring this into an MCP client (Claude Code, Antigravity, etc) --------
# Add to the client's mcpServers config (see server.py's own trailer for the
# exact file per client), e.g.:
#
# "zelio-desktop-control": {
#   "command": "python",
#   "args": ["C:\\Users\\martinchu\\Desktop\\claud test\\zelio_mcp\\desktop_server.py"]
# }
#
# This spawns a plain Python process — no OS-level screen-control consent
# dialog is involved, unlike a computer-use-style integration.
