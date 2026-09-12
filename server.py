"""MCP server exposing ZM2Builder as tools: generate valid ZelioSoft2 V5.4.3
.zm2 ladder programs directly from a JSON spec, no GUI automation required.

Run standalone for a quick manual check:
    python server.py
Wire into Claude Code / any MCP client via stdio transport (see README notes
at the bottom of this file for the settings.json snippet).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from zm2builder import ZM2Builder, list_templates, pick_template

mcp = FastMCP(
    name="zelio-ladder-builder",
    instructions=(
        "Build Schneider ZelioSoft2 V5.4.3 ladder-logic (.zm2) programs directly "
        "from a declarative row spec, without driving the GUI. Call "
        "describe_addressing() first if you don't already know the row/contact/coil "
        "DSL, then list_hardware_modules() to see what I/O each template supports, "
        "then validate_program() before build_ladder_program() for anything nontrivial."
    ),
)


ADDRESSING_REFERENCE = """\
## Row spec DSL

Each row is one ladder network: up to 5 contacts (columns 1..5) in series/branch,
then one coil (column 6, "Bobina"). Empty contact columns auto-fill with a
pass-through wire — you never need to fill them yourself.

rows = [
    {
        "contacts": [[col, kind, number, nc?], ...],   # nc is optional, default False
        "coil": [kind, number, func?],                  # func is optional, default "direct"
    },
    ...
]

### Contact kinds
- "I" + number 1..N            : digital input I1, I2, ...
- "I" + letter "B".."G"         : lettered digital inputs IB..IG (only on modules that have them)
- "Q" (or "O")  + number        : relay output, read as a contact (its current state)
- "M" + number                  : auxiliary memory relay
- "T" + number                  : timer's own done-bit, read as a contact
- "C" + number                  : counter's own done-bit ("reached preset"), read as a contact
- "Z" + number                  : front-panel button
- `nc: true`                    : Normally-Closed (inverted) contact instead of Normally-Open

### Coil kinds and functions
- ("Q"|"O", n, "direct")        : output ON exactly while the rung is true (most common)
- ("Q"|"O"|"M", n, "set")       : latch ON when rung goes true, stays ON until Reset
- ("Q"|"O"|"M", n, "reset")     : latch OFF when rung goes true
- ("Q"|"O"|"M", n, "pulse")     : one-scan pulse ("impulse")
- ("T", n, "command")           : run/enable the timer while the rung is true (aliases: "run", "direct")
- ("T", n, "reset")             : force the timer's elapsed time back to 0
- ("C", n, "inc")               : count one pulse on each rising edge of the rung (aliases: "count", "direct")
- ("C", n, "dir")               : set count direction (rung true = count down) (alias: "direction")
- ("C", n, "reset")             : reset the counter to 0

### Timers and counters
- set_timer_preset(idx, seconds) — seconds may be fractional (0.1s resolution), 0 < seconds <= 999.9
- set_counter_preset(idx, value) — 0 < value <= 99999

### Known real-hardware constraints (from GUI testing, see HANDOFF.md)
- Placing a second direct/impulse coil for an address the GUI already has one
  for is silently rejected there. This builder only *warns* about that
  (check_coil_conflicts()) rather than blocking the build, because writing the
  P-pin table directly bypasses that GUI-only guard and the reference parking
  program (multiple Reset rows per output, for normal + emergency-stop) builds
  and runs fine with it.
- Multiple Set or multiple Reset rows for the *same* output are completely
  normal (OR independent trigger conditions) and are never flagged.
- `branch_of` (parallel branch / seal-in wiring) is implemented but was never
  verified by opening a branch-using file in the real app — treat it as
  best-effort, and prefer a plain contact-chain-in-one-row when possible.
"""


@mcp.tool()
def describe_addressing() -> str:
    """Return the row/contact/coil spec DSL reference — call this first if you
    don't already know how to describe a ladder program as JSON rows."""
    return ADDRESSING_REFERENCE


@mcp.tool()
def list_hardware_modules() -> dict[str, dict[str, int]]:
    """List every available .zm2 hardware template and the I/O it supports
    (e.g. {'I': 6, 'IB': 6, 'Q': 8, 'M': 28, 'T': 28, 'C': 28, ...}). Use this
    to pick `template_path`, or pass `need_io` to build_ladder_program/
    validate_program and let it auto-pick the smallest module that fits."""
    return list_templates()


@mcp.tool()
def validate_program(
    rows: list[dict[str, Any]],
    template_path: Optional[str] = None,
    need_io: Optional[dict[str, int]] = None,
    timers: Optional[dict[int, float]] = None,
    counters: Optional[dict[int, int]] = None,
) -> dict[str, Any]:
    """Dry-run a program spec without writing a file: checks every contact/coil
    address exists on the target module, every timer/counter preset is in
    range, and reports any coil-address warnings. Returns
    {"ok": bool, "errors": [...], "warnings": [...]}. Always call this before
    build_ladder_program() for anything beyond a trivial spec — errors here are
    exactly the errors build_ladder_program() would raise, but without leaving
    a half-built file behind."""
    errors: list[str] = []
    warnings: list[str] = []
    try:
        if template_path is None and need_io is not None:
            template_path = str(pick_template(need_io))
        builder = ZM2Builder(template_path)
        for r in rows:
            builder.add_row(contacts=r.get("contacts", []), coil=r.get("coil"), branch_of=r.get("branch_of"))
        for t_num, val in (timers or {}).items():
            builder.set_timer_preset(int(t_num), val)
        for c_num, val in (counters or {}).items():
            builder.set_counter_preset(int(c_num), val)
        builder.build_bytes()  # raises on real errors (bad address, range, row overflow)
        warnings = builder.check_coil_conflicts()
    except Exception as exc:  # noqa: BLE001 - report to the caller, don't crash the server
        errors.append(str(exc))

    return {"ok": not errors, "errors": errors, "warnings": warnings}


@mcp.tool()
def build_ladder_program(
    rows: list[dict[str, Any]],
    output_path: str,
    template_path: Optional[str] = None,
    need_io: Optional[dict[str, int]] = None,
    timers: Optional[dict[int, float]] = None,
    counters: Optional[dict[int, int]] = None,
) -> dict[str, Any]:
    """Compile a row spec into a real .zm2 file ZelioSoft2 V5.4.3 can open
    directly (File > Open), no GUI automation involved. Pass either
    `template_path` (an exact .zm2 from list_hardware_modules()) or `need_io`
    (e.g. {"I": 6, "Q": 4}) to auto-pick the smallest module that fits.
    Raises with a clear message on any invalid address, out-of-range preset,
    or a spec with more than 240 rows. Call validate_program() first if you
    want errors reported instead of raised."""
    if template_path is None and need_io is not None:
        template_path = str(pick_template(need_io))
    builder = ZM2Builder(template_path)
    for r in rows:
        builder.add_row(contacts=r.get("contacts", []), coil=r.get("coil"), branch_of=r.get("branch_of"))
    for t_num, val in (timers or {}).items():
        builder.set_timer_preset(int(t_num), val)
    for c_num, val in (counters or {}).items():
        builder.set_counter_preset(int(c_num), val)

    warnings = builder.check_coil_conflicts()
    out = builder.save(output_path)
    return {
        "path": str(out.resolve()),
        "size_bytes": out.stat().st_size,
        "template_used": str(builder.template_path),
        "rows_used": len(rows),
        "warnings": warnings,
    }


if __name__ == "__main__":
    mcp.run()

# --- Wiring this into Claude Code -------------------------------------------
# Add to .mcp.json (project) or ~/.claude.json (user), under "mcpServers":
#
# "zelio-ladder-builder": {
#   "command": "python",
#   "args": ["C:\\Users\\martinchu\\Desktop\\claud test\\zelio_mcp\\server.py"]
# }
#
# Then restart Claude Code / reconnect MCP servers. Tools appear as
# mcp__zelio-ladder-builder__<tool_name>.
