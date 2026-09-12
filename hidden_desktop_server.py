"""MCP server: drive ZelioSoft2 V5.4.3 on an isolated hidden Windows desktop
— the same capabilities as desktop_server.py (open a program, run its
simulation, read every I/O, screenshot) but the automated instance NEVER
touches the real screen, mouse, or keyboard. Use this instead of
desktop_server.py when the user is actively using their PC and an agent
needs to debug a ZelioSoft2 program without interrupting them.

Mechanism (see hidden_desktop.py for the full story): a real Win32
CreateDesktop object gives the launched ZelioSoft2 its own input queue and
render surface. Windows' normal SendInput cannot target a hidden desktop at
all (confirmed empirically, not documented) — all clicks/typing go through
PostMessage/WM_COMMAND directly to specific window handles instead, which
works regardless of visibility. Screenshots use PrintWindow per-window
rather than a desktop-wide BitBlt, which also failed silently against a
hidden desktop for reasons never fully pinned down.

Stateful: one hidden-desktop session (one ZelioSoft2 process) lives across
tool calls in this server process until zelio_hidden_close() is called or
the server exits (which also tears down the desktop and kills the process).

Run standalone for a quick manual check:
    python hidden_desktop_server.py
"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Optional

from mcp.server.fastmcp import FastMCP

from hidden_desktop import HiddenDesktopSession

mcp = FastMCP(
    name="zelio-hidden-desktop",
    instructions=(
        "Drive ZelioSoft2 V5.4.3 on an isolated hidden desktop — the user's "
        "real mouse, keyboard, and screen are never touched. Typical flow: "
        "zelio_hidden_open(file_path) -> zelio_hidden_enter_simulation() -> "
        "zelio_hidden_press_run() -> zelio_hidden_set_input('I1', true) -> "
        "zelio_hidden_read_io() to see what happened -> "
        "zelio_hidden_screenshot() to look at the ladder grid itself. Call "
        "zelio_hidden_close() when done to free the desktop and process — "
        "it does not clean up on its own between unrelated tasks."
    ),
)

_session: Optional[HiddenDesktopSession] = None


def _require_session() -> HiddenDesktopSession:
    if _session is None:
        raise RuntimeError("No hidden-desktop session open — call zelio_hidden_open() first")
    return _session


@mcp.tool()
def zelio_hidden_open(file_path: Optional[str] = None, exe_path: Optional[str] = None) -> dict:
    """Launch ZelioSoft2 on a fresh hidden desktop, optionally with a .zm2
    file already loaded. Closes any previous session first. Returns the
    main window's HWND as confirmation."""
    global _session
    if _session is not None:
        _session.close()
    _session = HiddenDesktopSession()
    hwnd = _session.open_zelio(file_path=file_path, exe_path=exe_path)
    return {"main_hwnd": hwnd, "file": file_path}


@mcp.tool()
def zelio_hidden_enter_simulation() -> dict:
    """Modo -> Simulación. Does not press Run — call
    zelio_hidden_press_run() next."""
    _require_session().enter_simulation()
    return {"mode": "simulacion"}


@mcp.tool()
def zelio_hidden_press_run() -> dict:
    """Simulación -> Inic y Run. Required before any input toggle has an
    effect or the DIG panels can be read."""
    _require_session().press_run()
    time.sleep(0.5)
    return {"running": True}


@mcp.tool()
def zelio_hidden_stop_simulation() -> dict:
    """Simulación -> Stop. Resets every input/output/timer/counter."""
    _require_session().stop_simulation()
    return {"running": False}


@mcp.tool()
def zelio_hidden_exit_simulation() -> dict:
    """Modo -> Edición."""
    _require_session().exit_simulation()
    return {"mode": "edicion"}


@mcp.tool()
def zelio_hidden_read_io() -> dict:
    """Read every digital input switch and output lamp's current state,
    e.g. {"inputs": {"I1": false, ...}, "outputs": {"Q1": true, ...}}."""
    sess = _require_session()
    return {"inputs": sess.read_inputs(), "outputs": sess.read_outputs()}


@mcp.tool()
def zelio_hidden_set_input(name: str, on: bool) -> dict:
    """Set input switch `name` (e.g. "I1", "IB") on/off. Idempotent."""
    sess = _require_session()
    sess.set_input(name, on)
    return {"inputs": sess.read_inputs()}


@mcp.tool()
def zelio_hidden_screenshot(save_path: Optional[str] = None) -> dict:
    """Save a PNG of the ZelioSoft2 main window's current content (ladder
    grid, whatever's showing) and return its path. This never touched the
    real display — the process this captures is not visible anywhere."""
    sess = _require_session()
    if save_path is None:
        save_path = str(Path(tempfile.gettempdir()) / f"zelio_hidden_screenshot_{int(time.time())}.png")
    path = sess.screenshot(sess.main_hwnd, save_path)
    return {"path": path}


@mcp.tool()
def zelio_hidden_close() -> dict:
    """Terminate the hidden ZelioSoft2 process and destroy its desktop.
    Always call this when finished — nothing else does."""
    global _session
    if _session is not None:
        _session.close()
        _session = None
    return {"closed": True}


if __name__ == "__main__":
    mcp.run()

# --- Wiring this into an MCP client (Claude Code, Antigravity, etc) --------
# "zelio-hidden-desktop": {
#   "command": "python",
#   "args": ["C:\\Users\\martinchu\\Desktop\\claud test\\zelio_mcp\\hidden_desktop_server.py"]
# }
