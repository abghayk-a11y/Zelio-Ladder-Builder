"""Direct .zm2 ladder program generator for Schneider ZelioSoft2 V5.4.3.

Builds valid .zm2 files directly from a declarative row specification without
requiring GUI automation, using the verified P-pin matrix table encoding and
zm2codec container encoder. Supports all Zelio Logic module models (10, 12, 20 E/S).
"""
from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple, Union

import zm2codec

# Base opcode definitions reversed from Zelio2.exe P-pin table (P1443..P1554)
ROUTING_NORTH = 0x8000  # Upward connection
ROUTING_SOUTH = 0x4000  # Downward connection
ROUTING_WEST  = 0x2000  # Left connection
ROUTING_EAST  = 0x1000  # Right connection

FLAG_NC = 0x0400        # Normally Closed (NC) inverted contact
WIRE_PASS = 0x0001      # Horizontal pass-through wire
CELL_EMPTY = 0x0000     # Empty unassigned cell

DEFAULT_TEMPLATE_PATH = Path(__file__).parent / "templates" / "SR2B121BD_motor.zm2"
if not DEFAULT_TEMPLATE_PATH.exists():
    DEFAULT_TEMPLATE_PATH = Path(__file__).parent / "sample_motor.zm2"


@dataclass
class Contact:
    col: int                        # 0..4 (0-based) or 1..5 (1-based)
    kind: str                       # "I", "IB", "Z", "M", "N", "Q", "O", "T", "C"
    number: Union[int, str]         # 1-based index or letter (e.g. 1 for I1, 'B' for IB)
    nc: bool = False                # True = NC, False = NA

    def __post_init__(self):
        if self.col >= 1 and self.col <= 5:
            self.col = self.col - 1
        self.kind = self.kind.upper()
        if self.kind == "O":
            self.kind = "Q"


@dataclass
class Coil:
    kind: str                       # "Q", "O", "M", "T", "C"
    number: int                     # 1-based index (e.g. 1 for Q1)
    func: Literal["direct", "impulse", "pulse", "set", "reset", "run", "command", "inc", "count", "dir", "direction"] = "direct"

    def __post_init__(self):
        self.kind = self.kind.upper()
        if self.kind == "O":
            self.kind = "Q"
        self.func = self.func.lower()


@dataclass
class Row:
    contacts: list[Contact] = field(default_factory=list)
    coil: Optional[Coil] = None
    branch_of: Optional[tuple[int, int]] = None  # (top_row_1_based, target_col_1_based)


class ZM2Builder:
    """Constructs valid .zm2 ladder program files directly for any Zelio Logic module."""

    def __init__(self, template_path: Optional[Union[str, Path]] = None):
        if template_path is None:
            template_path = DEFAULT_TEMPLATE_PATH
        self.template_path = Path(template_path)
        if not self.template_path.exists():
            raise FileNotFoundError(f"Template .zm2 not found at {self.template_path}")

        raw_template = self.template_path.read_bytes()
        self.header, _ = zm2codec.split(raw_template)
        self.base_plain = bytearray(zm2codec.decode(raw_template))
        self.rows: list[Row] = []
        self.timer_presets: Dict[int, int] = {}
        self.counter_presets: Dict[int, int] = {}

        # Parse and locate the P-pin table in the template plaintext
        pos = self.base_plain.find(b"P1\x00")
        if pos == -1:
            raise ValueError("Invalid template: P1 pin marker not found")
        count_pos = pos - 8
        self.pin_count = struct.unpack("<I", self.base_plain[count_pos:count_pos + 4])[0]

        self.pin_offsets: Dict[str, int] = {}
        p_pos = count_pos + 4
        for _ in range(self.pin_count):
            slen = struct.unpack("<I", self.base_plain[p_pos:p_pos + 4])[0]
            p_pos += 4
            name = self.base_plain[p_pos:p_pos + slen + 1].decode("latin1").rstrip("\x00")
            p_pos += slen + 1
            self.pin_offsets[name] = p_pos
            p_pos += 4

        # Parse dynamic module symbol descriptors starting at P1443
        self.symbols: Dict[Tuple[str, str], dict] = {}
        p_idx = 1443
        while p_idx <= self.pin_count:
            p_name = f"P{p_idx}"
            if p_name not in self.pin_offsets:
                break
            v0 = struct.unpack("<I", self.base_plain[self.pin_offsets[p_name] : self.pin_offsets[p_name] + 4])[0]
            v1 = struct.unpack("<I", self.base_plain[self.pin_offsets[f"P{p_idx+1}"] : self.pin_offsets[f"P{p_idx+1}"] + 4])[0]
            cnt = struct.unpack("<I", self.base_plain[self.pin_offsets[f"P{p_idx+2}"] : self.pin_offsets[f"P{p_idx+2}"] + 4])[0]
            v3 = struct.unpack("<I", self.base_plain[self.pin_offsets[f"P{p_idx+3}"] : self.pin_offsets[f"P{p_idx+3}"] + 4])[0]
            base_op = struct.unpack("<I", self.base_plain[self.pin_offsets[f"P{p_idx+4}"] : self.pin_offsets[f"P{p_idx+4}"] + 4])[0]
            coils = struct.unpack("<I", self.base_plain[self.pin_offsets[f"P{p_idx+5}"] : self.pin_offsets[f"P{p_idx+5}"] + 4])[0]

            ch = chr(v0) if 32 <= v0 <= 126 else "?"
            start_ch = chr(v3) if 32 <= v3 <= 126 else "?"

            self.symbols[(ch, start_ch)] = {
                "cnt": cnt,
                "base": base_op,
                "coils": coils,
                "stride": 1 + coils,
            }
            p_idx += 6 + coils

    def _capacity(self, kind: str) -> int:
        """Number of instances of `kind` (I, IB, Q, M, T, C, ...) this module supports."""
        k = "Q" if kind.upper() == "O" else kind.upper()
        if k in ("IB", "I"):
            sym = self.symbols.get(("I", "B")) if k == "IB" else self.symbols.get(("I", "1"))
            return sym["cnt"] if sym else 0
        sym = self.symbols.get((k, "1"))
        return sym["cnt"] if sym else 0

    def get_contact_opcode(self, kind: str, number: Union[int, str], nc: bool = False) -> int:
        """Calculate the 16-bit cell opcode for a contact element dynamically."""
        k = "Q" if kind.upper() == "O" else kind.upper()

        if k == "IB" or (k == "I" and isinstance(number, str) and number.upper() in "BCDEFG"):
            letter = "B" if k == "IB" else str(number).upper()
            sym = self.symbols.get(("I", "B"))
            if not sym:
                raise ValueError("Target hardware module template has no discrete inputs IB..IG")
            idx = ord(letter) - ord("B")
            if idx >= sym["cnt"]:
                raise ValueError(
                    f"I{letter} not available: this module only has {sym['cnt']} lettered inputs "
                    f"(IB..I{chr(ord('B') + sym['cnt'] - 1)})"
                )
            op = sym["base"] + idx
        elif k == "I":
            num = int(number)
            sym = self.symbols.get(("I", "1"))
            if not sym:
                raise ValueError("Target hardware module template has no numbered inputs")
            if not (1 <= num <= sym["cnt"]):
                raise ValueError(f"I{num} not available: this module only has I1..I{sym['cnt']}")
            op = sym["base"] + (num - 1)
        elif k in ("Q", "M", "T", "C", "Z", "N"):
            num = int(number)
            sym = self.symbols.get((k, "1"))
            if not sym:
                raise ValueError(f"Symbol kind {k} not supported in module template")
            if not (1 <= num <= sym["cnt"]):
                raise ValueError(f"{k}{num} not available: this module only has {k}1..{k}{sym['cnt']}")
            op = sym["base"] + (num - 1) * sym["stride"]
        else:
            raise ValueError(f"Unknown contact kind: {kind!r}")

        if nc:
            op |= FLAG_NC
        return op

    def get_coil_opcode(self, kind: str, number: int, func: str = "direct") -> int:
        """Calculate the 16-bit cell opcode for a coil element dynamically."""
        k = "Q" if kind.upper() == "O" else kind.upper()
        f = func.lower()
        num = int(number)
        sym = self.symbols.get((k, "1"))
        if not sym:
            raise ValueError(f"Symbol kind {k} not found for coil in template")
        if not (1 <= num <= sym["cnt"]):
            raise ValueError(f"{k}{num} not available: this module only has {k}1..{k}{sym['cnt']}")

        base = sym["base"] + (num - 1) * sym["stride"]

        if k in ("Q", "M", "N"):
            if f == "direct":
                return base + 1
            elif f in ("pulse", "impulse"):
                return base + 2
            elif f == "set":
                return base + 3
            elif f == "reset":
                return base + 4
            else:
                raise ValueError(f"Invalid coil func {func!r} for {k}")
        elif k == "T":
            if f in ("run", "command", "direct"):
                return base + 1
            elif f == "reset":
                return base + 2
            else:
                raise ValueError(f"Invalid timer coil func {func!r}")
        elif k == "C":
            if f in ("inc", "count", "direct"):
                return base + 1
            elif f in ("dir", "direction"):
                return base + 2
            elif f == "reset":
                return base + 3
            else:
                raise ValueError(f"Invalid counter coil func {func!r}")
        else:
            raise ValueError(f"Unknown coil kind {kind!r}")

    def add_row(
        self,
        contacts: list[tuple] | list[Contact],
        coil: Optional[tuple | Coil] = None,
        branch_of: Optional[tuple[int, int]] = None,
    ) -> ZM2Builder:
        """Add a ladder row using Contact/Coil dataclasses or tuples."""
        parsed_contacts: list[Contact] = []
        for c in contacts:
            if isinstance(c, Contact):
                parsed_contacts.append(c)
            elif len(c) == 3:
                parsed_contacts.append(Contact(col=c[0], kind=c[1], number=c[2], nc=False))
            elif len(c) == 4:
                parsed_contacts.append(Contact(col=c[0], kind=c[1], number=c[2], nc=bool(c[3])))
            else:
                raise ValueError(f"Invalid contact tuple: {c}")

        parsed_coil: Optional[Coil] = None
        if coil is not None:
            if isinstance(coil, Coil):
                parsed_coil = coil
            elif len(coil) == 2:
                parsed_coil = Coil(kind=coil[0], number=coil[1], func="direct")
            elif len(coil) == 3:
                parsed_coil = Coil(kind=coil[0], number=coil[1], func=coil[2])
            else:
                raise ValueError(f"Invalid coil tuple: {coil}")

        self.rows.append(Row(contacts=parsed_contacts, coil=parsed_coil, branch_of=branch_of))
        return self

    def set_timer_preset(self, timer_idx: int, seconds: float) -> ZM2Builder:
        """Configure preset time in seconds (fractional, 0.1s resolution) for timer T<timer_idx>."""
        cap = self._capacity("T")
        if not (1 <= timer_idx <= cap):
            raise ValueError(f"T{timer_idx} not available: this module only has T1..T{cap}")
        if not (0 < seconds <= 999.9):
            raise ValueError(f"T{timer_idx} preset {seconds}s out of range (0 < seconds <= 999.9)")
        self.timer_presets[timer_idx] = seconds
        return self

    def set_counter_preset(self, counter_idx: int, preset: int) -> ZM2Builder:
        """Configure preset value for counter C<counter_idx>."""
        cap = self._capacity("C")
        if not (1 <= counter_idx <= cap):
            raise ValueError(f"C{counter_idx} not available: this module only has C1..C{cap}")
        if not (0 < preset <= 99999):
            raise ValueError(f"C{counter_idx} preset {preset} out of range (0 < preset <= 99999)")
        self.counter_presets[counter_idx] = preset
        return self

    def find_duplicate_coils(self) -> List[str]:
        """Rows that drive the same address with the same coil function more
        than once. This is an error, not a style nit: **ZelioSoft2 honours only
        the LAST such row and silently ignores the earlier ones.**

        Verified in the real simulator (`diag_doble_reset.py`): a program with
        `I2 -> Set Q1`, `I1 -> Reset Q1`, `I3 -> Reset Q1` drops Q1 for I3 but
        not for I1. Nothing in the file or the editor hints at it — the ignored
        rung still draws as live, right up to its coil.

        So the usual ladder habit of OR-ing independent triggers by repeating a
        coil row does NOT work here. OR them through one auxiliary instead:
        put the negated terms in a single direct-coil row
        (`/I1 . /I4 -> M1`), then use `/M1` as "I1 OR I4" in the one coil row
        that address is allowed."""
        seen: Dict[Tuple[str, int, str], List[int]] = {}
        for r_idx, row in enumerate(self.rows):
            if row.coil is None:
                continue
            key = (row.coil.kind, row.coil.number, row.coil.func)
            seen.setdefault(key, []).append(r_idx + 1)
        return [
            f"{kind}{num} has {len(rows)} '{func}' coil rows ({rows}) — ZelioSoft2 will "
            f"only honour row {rows[-1]} and silently ignore {rows[:-1]}; OR the "
            f"conditions through one auxiliary marker instead"
            for (kind, num, func), rows in seen.items()
            if len(rows) > 1
        ]

    def check_coil_conflicts(self) -> List[str]:
        """Advisory warnings about Q/M coils sharing an address in a way the
        real ZelioSoft2 GUI refuses when placing elements by hand (see
        HANDOFF.md, "One coil driver per output"): two direct/impulse coils, or
        a direct coil mixed with Set/Reset.

        For the separate, build-blocking case of one address driven twice with
        the *same* function, see `find_duplicate_coils()`."""
        SOLE = {"direct", "pulse", "impulse"}
        writers: Dict[Tuple[str, int], List[Tuple[int, str]]] = {}
        for r_idx, row in enumerate(self.rows):
            if row.coil is None:
                continue
            k = row.coil.kind
            if k not in ("Q", "M", "N"):
                continue
            writers.setdefault((k, row.coil.number), []).append((r_idx + 1, row.coil.func))

        warnings: List[str] = []
        for (k, num), entries in writers.items():
            sole_rows = [r for r, f in entries if f in SOLE]
            set_rows = [r for r, f in entries if f == "set"]
            reset_rows = [r for r, f in entries if f == "reset"]
            if len(sole_rows) > 1:
                warnings.append(
                    f"{k}{num} has {len(sole_rows)} direct/impulse coils (rows {sole_rows}) — "
                    f"the GUI only allows placing one; untested whether a directly-written file "
                    f"like this one runs correctly with more."
                )
            if sole_rows and (set_rows or reset_rows):
                warnings.append(
                    f"{k}{num} mixes a direct/impulse coil (row {sole_rows[0]}) with Set/Reset "
                    f"coils (rows {set_rows + reset_rows}) — the GUI refuses this combination."
                )
        return warnings

    def _compile_matrix(self) -> list[list[int]]:
        """Compile configured rows into a 240-row x 6-column integer opcode matrix."""
        if len(self.rows) > 240:
            raise ValueError(f"{len(self.rows)} rows configured, but this module's ladder grid holds only 240")
        matrix = [[CELL_EMPTY for _ in range(6)] for _ in range(240)]

        for r_idx, row in enumerate(self.rows):
            if r_idx >= 240:
                break

            # 1. Place contacts
            for c in row.contacts:
                if 0 <= c.col <= 4:
                    matrix[r_idx][c.col] = self.get_contact_opcode(c.kind, c.number, c.nc)

            # 2. Place coil
            if row.coil is not None:
                matrix[r_idx][5] = self.get_coil_opcode(row.coil.kind, row.coil.number, row.coil.func)

                # Fill unassigned contact columns with pass-through wires
                for col in range(5):
                    if matrix[r_idx][col] == CELL_EMPTY:
                        matrix[r_idx][col] = WIRE_PASS

        # 3. Apply parallel branch topology routing
        for r_idx, row in enumerate(self.rows):
            if row.branch_of is not None:
                top_row_1b, target_col_1b = row.branch_of
                top_r = top_row_1b - 1
                branch_r = r_idx
                t_col = target_col_1b - 1

                if 0 <= top_r < 240 and 0 <= branch_r < 240 and 0 <= t_col <= 4:
                    if t_col > 0:
                        if matrix[top_r][t_col - 1] != CELL_EMPTY:
                            matrix[top_r][t_col - 1] |= 0x7000
                        if matrix[top_r][t_col] != CELL_EMPTY:
                            matrix[top_r][t_col] |= 0x6000
                        matrix[branch_r][t_col - 1] = 0x9000
                        if matrix[branch_r][t_col] != CELL_EMPTY:
                            matrix[branch_r][t_col] |= 0xa000
                    else:
                        if matrix[top_r][0] != CELL_EMPTY:
                            matrix[top_r][0] |= ROUTING_SOUTH
                        if matrix[branch_r][0] != CELL_EMPTY:
                            matrix[branch_r][0] |= ROUTING_NORTH

        return matrix

    def build_bytes(self) -> bytes:
        """Generate complete .zm2 container bytes."""
        duplicates = self.find_duplicate_coils()
        if duplicates:
            raise ValueError(
                "This program would not run as written:\n  " + "\n  ".join(duplicates)
            )
        plain = bytearray(self.base_plain)
        matrix = self._compile_matrix()

        # Zero out all ladder rungs P3..P1442
        for num in range(3, 1443):
            pin_name = f"P{num}"
            if pin_name in self.pin_offsets:
                struct.pack_into("<I", plain, self.pin_offsets[pin_name], 0)

        # Write compiled cell matrix into P-pin table
        for r in range(240):
            for c in range(6):
                pin_num = r * 6 + 3 + c
                pin_name = f"P{pin_num}"
                val = matrix[r][c]
                if pin_name in self.pin_offsets:
                    struct.pack_into("<I", plain, self.pin_offsets[pin_name], val)

        # Patch timer presets
        t_tag = b"O2R_VALEUR CONSIGNE_T\x00"
        pos = 0
        t_idx = 1
        while True:
            pos = plain.find(t_tag, pos)
            if pos == -1:
                break
            if t_idx in self.timer_presets:
                # Field is in deciseconds (0.1s units), not whole seconds.
                struct.pack_into("<I", plain, pos + len(t_tag), round(self.timer_presets[t_idx] * 10))
            pos += len(t_tag)
            t_idx += 1

        # Patch counter presets
        c_tag = b"O2R_VALEUR DE PRESELECTION\x00"
        pos = 0
        c_idx = 1
        while True:
            pos = plain.find(c_tag, pos)
            if pos == -1:
                break
            if c_idx in self.counter_presets:
                struct.pack_into("<I", plain, pos + len(c_tag), self.counter_presets[c_idx])
            pos += len(c_tag)
            c_idx += 1

        # Repackage container (LZMA + Blake2b MAC + XOR)
        return zm2codec.encode(bytes(plain), self.header)

    def save(self, output_path: Union[str, Path]) -> Path:
        """Compile and save .zm2 program to disk."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        data = self.build_bytes()
        out.write_bytes(data)
        return out

    def module_name(self) -> Optional[str]:
        """The module part number the template really targets (e.g. 'SR2A101FU').
        Read from the file, because the template *filenames* in `templates/`
        don't all match their contents."""
        m = re.search(rb"SR2[A-Z0-9]{6,8}", self.base_plain)
        return m.group().decode("ascii") if m else None

    _COMMENT_TAG = re.compile(rb"P(\d+)_N0_SORTIE_PHYSIQUE\x00")
    _COMMENT_OFFSET = 17  # bytes from the end of the tag to the NUL-terminated text

    def _comment_slots(self) -> Dict[str, Tuple[int, int]]:
        """Map each I/O address to its comment slot as (start, capacity).

        The slots live in the still-unsolved object-graph section, but each one
        is a NUL-terminated string at a fixed offset after its
        `P<g>_N0_SORTIE_PHYSIQUE` record, where group 1 is the inputs and group
        2 the outputs, and the DWORD right after the tag is the 1-based address
        number. Capacity is whatever the template already had there, because
        growing a string would shift every offset after it."""
        slots: Dict[str, Tuple[int, int]] = {}
        for m in self._COMMENT_TAG.finditer(self.base_plain):
            prefix = "I" if m.group(1) == b"1" else "Q" if m.group(1) == b"2" else None
            if prefix is None:
                continue
            num = struct.unpack("<I", self.base_plain[m.end():m.end() + 4])[0]
            start = m.end() + self._COMMENT_OFFSET
            end = self.base_plain.find(b"\x00", start)
            slots[f"{prefix}{num}"] = (start, end - start)
        return slots

    def set_io_comments(self, comments: Dict[str, str]) -> Dict[str, str]:
        """Write the per-symbol "Comentario" shown beside each contact/coil.

        Every slot is fixed-length, so text is truncated to fit and the address
        is skipped entirely when the template left it empty (capacity 0, with
        nowhere to write). Returns what actually landed, per address, so the
        caller can see what got cut."""
        slots = self._comment_slots()
        written: Dict[str, str] = {}
        for addr, text in comments.items():
            slot = slots.get(addr.upper())
            if not slot:
                continue
            start, capacity = slot
            if capacity == 0:
                continue
            recortado = text[:capacity]
            self.base_plain[start:start + capacity] = recortado.ljust(capacity).encode("latin1")
            written[addr.upper()] = recortado
        return written

    def clear_io_comments(self) -> int:
        """Blank every per-symbol "Comentario" the template carries over, and
        return how many were cleared.

        A template captured from a real program keeps that program's I/O
        comments, and they survive into anything built from it — so a new
        program silently ships labels describing a different machine. The
        comment strings can't be *rewritten* (they're NUL-terminated in the
        still-unsolved object-graph section, and several slots are zero-length,
        so there's no room to write into them), but overwriting each one with
        spaces of the identical length leaves every offset intact and displays
        blank in ZelioSoft2."""
        cleared = 0
        for m in re.finditer(rb"P\d+_N0_SORTIE_PHYSIQUE\x00", self.base_plain):
            start = m.end() + 17
            end = self.base_plain.find(b"\x00", start)
            if end > start:
                self.base_plain[start:end] = b" " * (end - start)
                cleared += 1
        return cleared

    def describe_module(self) -> Dict[str, int]:
        """Capacity summary for this template's hardware module, e.g.
        {'I': 6, 'IB': 0, 'Q': 4, 'M': 28, 'T': 28, 'C': 28, ...}."""
        out: Dict[str, int] = {}
        for (kind, start), sym in self.symbols.items():
            label = "IB" if (kind, start) == ("I", "B") else kind
            out[label] = sym["cnt"]
        return out


TEMPLATES_DIR = Path(__file__).parent / "templates"


def list_templates(templates_dir: Union[str, Path] = TEMPLATES_DIR) -> Dict[str, Dict[str, int]]:
    """Map every .zm2 template file in `templates_dir` to its hardware I/O capacity."""
    out: Dict[str, Dict[str, int]] = {}
    for p in sorted(Path(templates_dir).glob("*.zm2")):
        try:
            out[str(p)] = ZM2Builder(p).describe_module()
        except Exception as exc:  # noqa: BLE001 - surface bad templates without killing the scan
            out[str(p)] = {"error": str(exc)}
    return out


def pick_template(
    need: Dict[str, int],
    templates_dir: Union[str, Path] = TEMPLATES_DIR,
) -> Path:
    """Pick the smallest available module template that satisfies `need`
    (e.g. {'I': 6, 'IB': 4, 'Q': 6}). Smallest = fewest total I/O, so a spec
    that fits a compact module doesn't get built against an oversized one.
    Raises ValueError listing every template's shortfall if none qualify."""
    candidates = []
    shortfalls = []
    for p in sorted(Path(templates_dir).glob("*.zm2")):
        cap = ZM2Builder(p).describe_module()
        missing = {k: v for k, v in need.items() if cap.get(k, 0) < v}
        if missing:
            have = {k: cap.get(k, 0) for k in missing}
            shortfalls.append(f"{p.name}: needs {missing}, has {have}")
            continue
        total_io = cap.get("I", 0) + cap.get("IB", 0) + cap.get("Q", 0)
        candidates.append((total_io, p))
    if not candidates:
        raise ValueError(
            f"No template in {templates_dir} satisfies {need}. Shortfalls: " + "; ".join(shortfalls)
        )
    candidates.sort(key=lambda t: t[0])
    return candidates[0][1]


def build_program_zm2(
    rows: list[dict],
    output_path: Union[str, Path],
    template_path: Optional[Union[str, Path]] = None,
    timers: Optional[dict[int, int]] = None,
    counters: Optional[dict[int, int]] = None,
    need_io: Optional[dict[str, int]] = None,
) -> Path:
    """Declarative helper to compile and save .zm2 program.

    Pass `template_path` to target a specific hardware module, or `need_io`
    (e.g. {'I': 6, 'Q': 4}) to auto-pick the smallest module that fits via
    `pick_template()`. If neither is given, the default template is used."""
    if template_path is None and need_io is not None:
        template_path = pick_template(need_io)
    builder = ZM2Builder(template_path)
    for r in rows:
        builder.add_row(
            contacts=r.get("contacts", []),
            coil=r.get("coil"),
            branch_of=r.get("branch_of"),
        )
    if timers:
        for t_num, val in timers.items():
            builder.set_timer_preset(t_num, val)
    if counters:
        for c_num, val in counters.items():
            builder.set_counter_preset(c_num, val)
    return builder.save(output_path)
