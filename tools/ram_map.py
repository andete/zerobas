#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""RAM map: where is the BASIC workspace actually free?

A free-space figure in a comment is an old reading, so the map is walked,
never read. `basic/sysvars.inc` once advertised 376 B spare below the disk WBUF
wall at $E560 when ten bytes were free.

It resolves every `NAME equ <expr>` in a component's source (including
`X equ Y + N*M` chains, iterated to a fixed point), keeps those landing in a
RAM window, parses each cell's declared width out of its own comment, and
prints the unattributed runs: the bytes no declaration covers.

Four blindnesses the tool has to avoid, each pinned by a selftest arm:

(1) Reading only `.inc`. `disk/init.asm` declares about 20 page-3 cells with
`equ` (the `R30_*`/`CALSLT_*` save set, the `RDBLK_*` cells,
`P1_BLIT`, `WA_SEG`, the interrupt stack). Without them those cells read as gaps in the map.
Arm A4 pins it, with the
`.inc`-only glob as the negative control.

(2) Ranking by the delta between names. An address says where a cell starts and
never how long it is (the delta printed "95 B $E761..$E7C0 RRND_CLUSSEC" for a
one-byte cell). So the width is read from the declaration, and an undeclared
width is reported as undeclared, never as 1. A run is printed only when both
ends are pinned by a declared width; everything else stays in the "no trusted
width" list as "go read this".

(3) One namespace for all components. A name declared in two components lost
one address (the per-ROM FAT block at `$E4A0..$E4BF` was shadowed by its
main-ROM twin). Components are therefore resolved in separate namespaces and
reported separately, which is also the only correct arithmetic: a run is a
statement about one machine's map, and merging two mutually exclusive maps
computes a gap that exists in neither. Arm A6 pins it.

(4) Cells derived from assembler labels. Those in the slot bridges (`BR_TGT`, `BR_HL`) parse
but no source-text resolver can evaluate a label difference, so they fell out
of the map. The build's own `.sym` supplies them: it seeds only names the
source resolver could not do, and every name both can do is cross-checked. A
disagreement is printed as a finding, because a stale `.sym` filtering real
cells away would be the failure this introduces (`--no-sym` is arm A7's
negative control).

A run is a candidate, not a guarantee: a declared width can be wrong, and a
cell with no `equ` at all (addressed only as `(SOMETHING + 6)` in code) is
invisible. Treat a run as "go read this"; the OVERLAPS list exists because a
mis-parsed width shows up there first.

Overlap is designed here, not a bug. The tree deliberately aliases windows
between mutually exclusive execution contexts (the standalone disk ROM's
`SECTOR_BUF` over basic-core's string pool; DRAW's frame buffer over PAINT's
span stack), so one address legitimately carries several names and a hole in
one component's map can be solidly occupied in another's. That is the second
reason the components are printed apart.

`--selftest` runs its arms, each with a negative control, and prints every one.
A2 plants a synthetic pair with a known gap and asserts the walk reports that
gap, so "no holes" is a statement about the map and not about a walk that finds
nothing by construction. A1 plants an `X equ Y+N` chain, because a resolver
that silently dropped arithmetic would under-report occupancy, the failure
direction that costs RAM.
USAGE: ram_map.py [lo] [hi] [--basic|--disk] [--inc-only] [--no-sym]
       [--widths] [--check] [--doc] [--selftest]
       --doc writes docs/ram-map.md, one row per ADDRESS with the cell's
       own comment as its purpose; --check verifies that file matches.
       --check is the gate (`make ram-map-check`): a ratchet on the cells
       whose width is not machine-readable, plus the cross-ROM overlay
       table. It never fails on a RUN -- see check()'s own note.
"""
from __future__ import annotations
import glob
import os
import re
import sys

EQU = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s+equ\s+(.+?)\s*(?:;(.*))?$",
                 re.IGNORECASE)

# The BASIC workspace this project owns, below the standard MSX sysvar block.
DEFAULT_LO, DEFAULT_HI = 0xE000, 0xF380
# The document reaches higher than the analysis, on purpose. Above $F380 lies
# the MSX standard work area (LINLEN, CSRY/CSRX, RG0SAV, EXPTBL/SLTTBL, the
# published hook table). This project declares some of those cells because it
# uses them; it does not own them.
# So they belong in the table and not in the arithmetic. A reader asking what is
# at $F3B0 must find LINLEN here, but an unattributed run up there would be a
# statement about bytes the BIOS owns and we merely never named, and the width
# ratchet would demand our comments re-declare extents the MSX standard already
# fixes. Runs and the ratchet stay in [DEFAULT_LO, DEFAULT_HI); the document
# covers DOC_HI and says which half a row is in.
DOC_HI = 0x10000
STD_LO = 0xF380

# The components are separate on purpose (blindness (3), and the aliasing note
# in the module docstring). The standalone MSX1 disk ROM (slot 3-1) runs only
# while booting or driving MSX-DOS, never while the BASIC interpreter is live,
# and this tree already aliases across that boundary deliberately (basic-core's
# string pool sits over disk's SECTOR_BUF; PAINT's span stack sits over disk's
# BDOS scratch). So a hole that exists only in BASIC's own map is a real
# candidate for BASIC-resident state, and merging the two components hides it.
COMPONENTS = {
    "basic": ("basic/*.inc", "basic/*.asm"),
    "disk":  ("disk/*.inc", "disk/*.asm"),
}

# The build's own symbol tables, per component (blindness (4)). Missing files
# are skipped and reported; the tool must run in a tree that has never been
# built.
SYMS = {
    "basic": ("build/basic-reloc.sym",),
    "disk":  ("build/disk.sym",),
}
SYMLINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s+EQU\s+([0-9A-Fa-f]+)H\s*$")


def sym_seed(paths):
    """name -> value, from pasmo `NAME\tEQU 0XXXXH` lines. Also the files
    actually read, so the report can name its own denominator."""
    vals, seen = {}, []
    for p in paths:
        try:
            lines = open(p).readlines()
        except OSError:
            continue
        seen.append(p)
        for ln in lines:
            m = SYMLINE.match(ln.rstrip("\n"))
            if m:
                vals[m.group(1)] = int(m.group(2), 16)
    return vals, seen


def files_for(comp: str, inc_only: bool = False) -> list[str]:
    out: list[str] = []
    for pat in COMPONENTS[comp]:
        if inc_only and not pat.endswith(".inc"):
            continue
        out += sorted(glob.glob(pat))
    return out


# ---------------------------------------------------------------- width parse
# Width rules, tried in this order; the order is load-bearing.
#   R1 an explicit `$LO-$HI` in the comment is the author stating the extent.
#   R2 `word`/`int16` -> 2, ahead of any N-byte figure: `FAT_NAMEPTR equ $E4B9
#      ; -> 11-byte search name (word)` is a pointer (the 11 bytes are what it
#      points at), as is any `; word -> the 512-byte buffer` pointer cell. In
#      this tree `(word)` types the cell and a byte count describes the payload,
#      so `word` wins whenever both appear.
#   R3 `N bytes` / `N-byte` / `N B`. `B` is uppercase-only on purpose: a
#      lowercase alternative makes "24-bit" parse as 24 bytes.
#   R4 `N-bit` (N a multiple of 8).
#   R5 a trailing `(N)`, this tree's own convention: many `equ` comments in
#      basic/sysvars.inc and disk/equates.inc end in a bare parenthesised
#      integer, and it always means the width in bytes. Anchored at the end on
#      purpose: `(0..4)`, `(M19)` and `($F9)` are not widths.
#   R6 `(byte)` -> 1, last, and only parenthesised (see BYTEY).
# Anything else is undeclared, which is not the same as 1 and is never rendered
# as a run. Under-reporting free space is the safe direction; inventing it is
# the one that costs a slice a day.
RANGE = re.compile(r"\$([0-9A-Fa-f]{4})\s*(?:-|\.\.|\bto\b)\s*\$([0-9A-Fa-f]{4})")
# The lookbehind keeps hex literals out: in `TKRTOK ; ... token to emit
# ($0C/$0B)` the `0` of `$0B` followed by `B` has this rule's shape, so the cell
# declared itself zero bytes wide. The hazard is the `$`, not the parentheses.
NBYTES = re.compile(r"(?<!\$)\b(\d+)[\s-]*(?:[Bb]ytes?|B)\b")
NBITS = re.compile(r"\b(\d+)[\s-]*bit\b")
WORDY = re.compile(r"\b(?:word|int16)\b", re.IGNORECASE)
# `byte` counts only as a parenthesised type annotation, never as prose. Matched
# anywhere, "computed VRAM BYTE address ... (2)" and "the media BYTE ($F9)" read
# as one byte: a width too small, which invents an unattributed run that is not
# free. `(word)` stays unanchored because in this tree it is only used as the
# annotation; `byte` is an ordinary noun.
BYTEY = re.compile(r"\(byte\)", re.IGNORECASE)
# R5: a trailing `(N)` is the cell's width in bytes (`HOOK_SLOT ... our slot
# byte for the HPHYD inter-slot hook (1)`, `CLOC ... computed VRAM byte address
# of the current pixel (2)`). It is anchored at the end: `(0..4)`, `(M19)` and
# `($F9)` are not widths, and an unanchored rule would eat them.
PARENN = re.compile(r"\((\d+)\)\s*$")


# A `FREE-RAM` claim is a statement about empty space, not a cell's extent. `;
# FREE-RAM $LO..$HI` is `tools/check_ram_claims.py`'s declared-free-window
# syntax. One starting at a cell's own address outranked the `(2)` the cell
# declares (RANGE is the first rule) and read a 2-byte pointer as 40 bytes wide.
FREERAM = re.compile(r"FREE-RAM\s+\$[0-9A-Fa-f]{4}\s*(?:-|\.\.|\bto\b)\s*"
                     r"\$[0-9A-Fa-f]{4}")


def _declared_width_inner(addr: int, comment: str | None):
    """(width, rule) from the cell's own comment, or (None, None).

    A cell cannot be zero bytes wide; `declared_width` applies that floor as a
    second line of defence independent of any one rule's regex.
    """
    if not comment:
        return None, None
    comment = FREERAM.sub(" ", comment)     # a free-window claim is not an extent
    m = RANGE.search(comment)
    if m:
        lo, hi = int(m.group(1), 16), int(m.group(2), 16)
        if lo == addr and hi >= lo:
            return hi - lo + 1, "range"
    if WORDY.search(comment):
        return 2, "word"
    m = NBYTES.search(comment)
    if m:
        return int(m.group(1)), "bytes"
    m = NBITS.search(comment)
    if m and int(m.group(1)) % 8 == 0 and int(m.group(1)) > 0:
        return int(m.group(1)) // 8, "bits"
    m = PARENN.search(comment)
    if m:
        return int(m.group(1)), "(n)"
    if BYTEY.search(comment):
        return 1, "byte"
    return None, None


def declared_width(addr: int, comment: str | None):          # noqa: F811
    """`_declared_width_inner` with the structural floor applied: a width of 0 (or
    less) is refused, whichever rule produced it."""
    w, r = _declared_width_inner(addr, comment)
    if w is not None and w <= 0:
        return None, None
    return w, r


# ---------------------------------------------------------------- resolve
# A generated ABI file imports another ROM's cells, and a gap between two of
# them is not this ROM's to spend. `disk/basic-resident-abi.inc` publishes about
# 35 of main's addresses so disk.rom can reach them; main has several hundred
# cells, and the ones in between are invisible here. Imported cells carry the
# source comments and so have widths, so their runs are suppressed explicitly:
# an imported cell may terminate a run (it is a real boundary) but never own
# one.
IMPORTED_FILES = ("basic-resident-abi.inc",)


def is_imported(path: str) -> bool:
    return any(path.endswith(s) for s in IMPORTED_FILES)


# Blindness (5): the width is often declared on a continuation line. A comment
# that runs past the column limit continues on the next line as a bare `; ...`,
# and the width often lands there:
#     SH_SRC   equ  SH_LEN + 1   ; SNAPSHOT arg: source descriptor
#                                ; address (2 B)
# Seventeen main cells inside disk's SECTOR_BUF window read as width-undeclared
# for that reason alone (spec-diskcode-eviction.md §6.6ak). A cell is therefore
# read with its full comment block: the `equ` line plus every following
# comment-only line, stopping at the first line that is not one.
# It stops at the next declaration, deliberately. A trailing prose paragraph
# between two cells belongs to neither, and swallowing it would let a number
# from an unrelated sentence become a width, the direction that invents free
# space. Arm A10 is the negative control: the same corpus parsed with
# continuations off must read fewer widths, never more, and a paragraph number
# must not become a width.
CONT = re.compile(r"^\s*;(.*)$")


# A section header ends a cell's comment. `; --- Math float pack ... ---` is
# itself a comment-only line, so without a stop the walk glued the whole next
# section onto `LHS_VARTYPE` (1800+ characters, including "a 26-byte map"
# describing `DEFTBL`) and the cell read 26 bytes wide; it is 1. `purpose()`
# splits on `---` for the same reason; the stop lives here, in the shared walk,
# so both readers get it.
SECTION = re.compile(r"^\s*-{3,}|-{3,}\s*$")


def continuation(lines, i):
    """The comment-only lines immediately following declaration line `i`
    (1-based), stopping at the next section header."""
    out = []
    for ln in lines[i:]:
        m = CONT.match(ln.rstrip("\n"))
        if not m:
            break
        if SECTION.search(m.group(1)):
            break
        out.append(m.group(1))
    return out


# BASIC's notes on the standard cells C-BIOS defines (basic/sysvars.inc): `; NAME: note`, NAME one
# C-BIOS defines, continued on lines `;    ...`; the first note for a name counts. The address is C-BIOS's definition (cbios/src/hardware.asm, systemvars.asm,
# hooks.asm), the purpose and width BASIC's note.
NOTE = re.compile(r"^;\s*([A-Za-z_][A-Za-z0-9_]*):(?:\s+(.*))?$")
NOTE_CONT = re.compile(r"^;\s{4}(.*)$")
CBIOS_DEFS = ("cbios/src/hardware.asm", "cbios/src/systemvars.asm", "cbios/src/hooks.asm")


def cbios_defs() -> dict:
    out = {}
    for p in CBIOS_DEFS:
        try:
            lines = open(p).readlines()
        except OSError:
            continue
        for ln in lines:
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):?\s+equ\s+(\S+)", ln, re.IGNORECASE)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def parse(paths, joint: bool = True):
    """name -> (expr, file, line, comment); plus the intra-component clashes.

    `joint` appends the declaration's continuation comment lines to its comment,
    which is where this tree usually spells the width. False is arm A8's control."""
    raw, clash = {}, {}
    defs = None
    for p in paths:
        try:
            lines = open(p).readlines()
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            note = NOTE.match(ln.rstrip("\n"))
            if note:
                if defs is None:
                    defs = cbios_defs()
                n = note.group(1)
                if n in defs and n not in raw:
                    c = note.group(2) or ""
                    if joint:
                        for nxt in lines[i:]:
                            mc = NOTE_CONT.match(nxt.rstrip("\n"))
                            if not mc:
                                break
                            c += " " + mc.group(1)
                    raw[n] = (defs[n], p, i, c)
                continue
            m = EQU.match(ln.rstrip("\n"))
            if not m:
                continue
            n, e, c = m.group(1), m.group(2).strip(), m.group(3)
            if joint and c is not None:
                c = " ".join([c] + continuation(lines, i))
            if n in raw and raw[n][0] != e:
                clash.setdefault(n, [raw[n]]).append((e, p, i, c))
                continue
            raw.setdefault(n, (e, p, i, c))
    return raw, clash


def resolve(raw):
    """Iterate to a fixed point: `X equ Y+N*M` needs Y resolved first."""
    vals = {}
    expr = dict(raw)
    for _ in range(24):
        progress = False
        for n, rec in expr.items():
            e = rec[0]
            if n in vals:
                continue
            s = e.replace("$", "0x")
            s = re.sub(r"\b([0-9A-Fa-f]+)H\b", r"0x\1", s)
            s = s.replace("&H", "0x").replace("&h", "0x")
            # Strip hex literals before scanning for names: `0xE3E8` yields the
            # identifier `xE3E8` to a bare [A-Za-z_]\w* scan, so every literal
            # would read as an unresolved symbol and the whole map resolve to
            # nothing.
            bare = re.sub(r"0x[0-9A-Fa-f]+", " ", s)
            names = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", bare))
            if names - set(vals):
                continue
            try:
                v = eval(s, {"__builtins__": {}}, dict(vals))  # noqa: S307
            except Exception:
                continue
            if isinstance(v, int):
                vals[n] = v
                progress = True
        if not progress:
            break
    return vals, expr


class Map:
    """One component's resolved RAM map inside [lo, hi)."""

    def __init__(self, comp, lo, hi, inc_only=False, raw=None, files=None,
                 use_sym=True, joint=True):
        self.comp, self.lo, self.hi = comp, lo, hi
        self.files = files if files is not None else files_for(comp, inc_only)
        if raw is None:
            self.raw, self.clash = parse(self.files, joint=joint)
        else:
            self.raw, self.clash = raw, {}
        self.vals, self.expr = resolve(self.raw)
        # The sym is a second source, not a substitute: it fills only what the
        # source resolver could not do and disagrees loudly about the rest, so a
        # stale `.sym` shows up as a finding instead of quietly moving cells.
        self.from_sym, self.symfiles, self.disagree = {}, [], []
        self.crosschecked = 0
        if use_sym:
            sym, self.symfiles = sym_seed(SYMS.get(comp, ()))
            for n in self.raw:
                if n in sym and n in self.vals:
                    self.crosschecked += 1
                    if self.vals[n] != sym[n]:
                        self.disagree.append((n, self.vals[n], sym[n]))
                elif n in sym:
                    self.vals[n] = sym[n]
                    self.from_sym[n] = sym[n]
        # NOT-A-CELL: a constant whose value merely equals a window address
        # (TXTMAX, the text ceiling, equals $E000, the workspace floor) is not a
        # cell of this component. It says so on its own equ line (`NOT-A-CELL`,
        # explicit and greppable, never inferred) and is left out of the cell
        # set. It still resolves (other expressions may use it); only its claim
        # to occupy RAM is dropped. Selftest A-NAC plants one each way.
        inwin = sorted((v, n) for n, v in self.vals.items() if lo <= v < hi
                       and not self.not_a_cell(n))
        self.byaddr: dict[int, list[str]] = {}
        for v, n in inwin:
            self.byaddr.setdefault(v, []).append(n)
        self.addrs = sorted(self.byaddr)
        # Per-address width is a consensus, not a maximum. Taking the widest
        # declaration among aliased names lets a stack's top ("48-byte stack grows
        # down", the 48 bytes are below it) override a word at the same address
        # and run 46 B into the next cell. When
        # aliased names disagree about their own extent nobody knows it: the
        # address becomes disputed and produces no run. An explicit `$LO-$HI`
        # range is the one declaration authoritative enough to settle it.
        self.width: dict[int, int] = {}
        self.rule: dict[int, str] = {}
        self.disputed: dict[int, list] = {}
        # The declaration line is tried first, the joined block second. Joining
        # continuation lines is why a width on a continuation line resolves at
        # all (A10), but rule R5 `(n)` is anchored at the end on purpose, and
        # joining breaks that anchor: `; element address (2)` ends its line with
        # a width and then has the next section's paragraph glued after it, so
        # the `(2)` is no longer final and the cell reads undeclared. Measured:
        # 19 cells were pinned undeclared whose own line declares a width.
        # `purpose()` reads the declaration line for the same reason. Line
        # first, joined as the fallback, keeps both: the anchor works as
        # designed and a continuation-line extent still resolves.
        line_raw, _ = parse(self.files, joint=False)
        for a in self.addrs:
            cand = []
            for n in self.byaddr[a]:
                own = line_raw.get(n, (None, None, None, None))[3]
                w, r = declared_width(a, own)
                if w is None:
                    w, r = declared_width(a, self.expr[n][3])
                if w is not None:
                    cand.append((w, r, n))
            if not cand:
                continue
            rng = [c for c in cand if c[1] == "range"]
            if rng:
                self.width[a], self.rule[a] = rng[0][0], rng[0][1]
            elif len({c[0] for c in cand}) == 1:
                self.width[a], self.rule[a] = cand[0][0], cand[0][1]
            else:
                self.disputed[a] = cand
        # A width that overruns its neighbour is not trusted. `BDOS_RECIDX ;
        # next 128-byte record within SECTOR_BUF (0..4)` is a one-byte index
        # whose comment names the record size; `ZTRAP`'s range `($E1D1..$E207)`
        # is end-exclusive where an R1 range such as `($E800-$E813)` is inclusive.
        # Both parse to a plausible number and both are wrong, so the overlap
        # demotes the width instead of reporting a run from it. Suppressing a
        # run is the safe direction; a wrong run costs a day.
        # An explicit `$LO..$HI` range is exempt: it is a claim about a span,
        # not about the next name, and as authoritative here as in the consensus
        # rule above. This tree hosts cells inside big buffers on purpose, each
        # saying so in its own comment; demoting on overrun deleted the widths of the biggest buffers and
        # reported their insides as unattributed runs (§6.6ar's four false
        # candidates). A derived width (`(n B)`, `* N`) keeps the demotion,
        # because those are guesses about extent.
        self.overrun: dict[int, tuple] = {}
        for a, b in zip(self.addrs, self.addrs[1:]):
            w = self.width.get(a)
            if w is not None and a + w > b and self.rule.get(a) != "range":
                self.overrun[a] = (w, b)
        for a in self.overrun:
            del self.width[a]
        # The spans those ranges cover are what make a gap attributed: a gap
        # between two cells that both sit inside one declared buffer is not
        # free. Every address a declared span covers is recorded here once, and
        # a candidate run must clear all of them.
        self.spans: list[tuple] = [(a, a + self.width[a]) for a in self.width
                                   if self.width[a] > 1]
        self.spans.sort()

    def covering(self, lo: int, hi: int):
        """The declared span that contains [lo, hi), or None.

        A gap inside a buffer is that buffer's, not free space. Returns the
        enclosing span's start so the report can name who owns the bytes.
        """
        for a, b in self.spans:
            if a <= lo and hi <= b:
                return a
        return None

    def site(self, a):
        _, f, i, _ = self.expr[self.byaddr[a][0]]
        return f"{f}:{i}"

    def not_a_cell(self, n) -> bool:
        """True iff n's OWN equ-line comment carries the NOT-A-CELL marker."""
        rec = self.raw.get(n)
        return bool(rec and rec[3] and "NOT-A-CELL" in rec[3].split(";")[0][:120])

    def imported(self, a) -> bool:
        """True when every name at this address came from a generated ABI
        import -- i.e. the cell belongs to another ROM's map, not this one's."""
        return all(is_imported(self.expr[n][1]) for n in self.byaddr[a])

    def runs(self):
        """(size, from, after_name) for gaps NO declaration covers."""
        out = []
        for a, b in zip(self.addrs, self.addrs[1:]):
            w = self.width.get(a)
            if w is None:
                continue
            if self.imported(a):
                continue        # see IMPORTED_FILES: not this ROM's gap to claim
            gap = b - (a + w)
            if gap > 0 and self.covering(a + w, b) is None:
                out.append((gap, a + w, b, a))
        tail = self.hi - (self.addrs[-1] + self.width[self.addrs[-1]]) \
            if (self.addrs and self.addrs[-1] in self.width
                and not self.imported(self.addrs[-1])) else None
        return out, tail

    def undeclared(self):
        """(delta, addr, next, why) where no width can be trusted."""
        out = []
        for a, b in zip(self.addrs, self.addrs[1:]):
            if a in self.width:
                continue
            why = ("overruns" if a in self.overrun else
                   "disputed" if a in self.disputed else "undeclared")
            out.append((b - a, a, b, why))
        return out

    def overlaps(self):
        out = []
        for a, (w, b) in self.overrun.items():
            out.append((a + w - b, a, b, w))
        return out


def report(m: Map) -> None:
    nin = sum(1 for p in m.files if p.endswith(".inc"))
    print(f"\n=== component {m.comp} -- {len(m.files)} files "
          f"({nin} .inc, {len(m.files) - nin} .asm) ===")
    print(f"  denominator: {len(m.raw)} equ definitions; "
          f"{len(m.vals)} resolved; {len(m.addrs)} distinct addresses in "
          f"[{m.lo:04X},{m.hi:04X}); "
          f"{sum(1 for a in m.addrs if len(m.byaddr[a]) > 1)} carrying more "
          f"than one name (deliberate aliasing is normal -- see the header)")
    if m.clash:
        print(f"  ⚠️ {len(m.clash)} name(s) declared twice WITHIN this "
              f"component with different expressions -- first wins: "
              f"{', '.join(sorted(m.clash)[:6])}")
    if m.symfiles:
        insym = sum(1 for n in m.from_sym
                    if m.lo <= m.from_sym[n] < m.hi)
        print(f"  🔬 SYM: {', '.join(m.symfiles)} supplied {len(m.from_sym)} "
              f"name(s) the source alone could not resolve ({insym} in "
              f"window), and cross-checked {m.crosschecked} it could -- "
              f"{len(m.disagree)} disagree.")
        for n, a, b in m.disagree[:10]:
            print(f"     🔴 {n}: source says ${a:04X}, sym says ${b:04X} "
                  f"(stale build, or the expression is mis-parsed)")
    else:
        print("  ⚠️ SYM: no symbol table read -- every cell whose `equ` is "
              "derived from an assembler label is MISSING from this map. "
              "Build first, or expect holes that are really cells.")
    cov = len(m.width)
    pct = (100.0 * cov / len(m.addrs)) if m.addrs else 0.0
    print(f"  🔬 WIDTH COVERAGE: {cov} of {len(m.addrs)} addresses declare "
          f"their width in their own comment ({pct:.0f}%). The rest cannot "
          f"produce a run -- they are the ⚠️ list below, which is exactly the "
          f"old output.")

    runs, tail = m.runs()
    runs.sort(reverse=True)
    nimp = sum(1 for a in m.addrs if m.imported(a))
    print(f"\n  🟢 UNATTRIBUTED RUNS -- {len(runs)} gap(s) that NO declared "
          f"width covers. A candidate, not a guarantee: a cell addressed only "
          f"as an offset in code has no `equ` and is invisible here."
          + (f"\n     ⚠️ {nimp} address(es) here are IMPORTED from another ROM "
             f"through a generated ABI. They bound runs but never own one: this "
             f"map sees only the handful of that ROM's cells the ABI publishes, "
             f"so a gap between two of them is FULL of cells it cannot see."
             if nimp else ""))
    for g, s, e, owner in runs[:20]:
        print(f"  {g:5d} B  ${s:04X}..${e:04X}  after "
              f"{'/'.join(m.byaddr[owner])} (${owner:04X} + "
              f"{m.width[owner]} B, {m.rule[owner]})")
        print(f"            {m.site(owner)}")
    if tail is not None and tail > 0:
        a = m.addrs[-1]
        print(f"  {tail:5d} B  ${a + m.width[a]:04X}..${m.hi:04X}  after "
              f"{'/'.join(m.byaddr[a])} -- to the window top")

    und = m.undeclared()
    und.sort(reverse=True)
    nd = sum(1 for u in und if u[3] == "disputed")
    no = sum(1 for u in und if u[3] == "overruns")
    print(f"\n  ⚠️ NO TRUSTED WIDTH -- {len(und)} cell(s): "
          f"{len(und) - nd - no} declare none, {nd} disputed between aliased "
          f"names, {no} overrun their neighbour. 🔴 Each figure is 'the cell "
          f"at the low address PLUS whatever follows', NEVER free space -- "
          f"this list is exactly the old output. Go read the source.")
    for d, a, b, why in und[:20]:
        print(f"  {d:5d} B  ${a:04X}..${b:04X}  {'/'.join(m.byaddr[a])} "
              f"[{why}]")
        print(f"            {m.site(a)}")

    ov = m.overlaps()
    if ov:
        ov.sort(reverse=True)
        print(f"\n  🔴 OVERLAPS -- {len(ov)}, each already DEMOTED out of the "
              f"runs above. Three classes, and only the third is a defect: "
              f"(a) a CONTAINER whose fields are named separately inside it "
              f"(DISK_FCB, FREAD_LEFT); (b) DESIGNED ALIASING between "
              f"mutually-exclusive contexts (FAT buffers under the cassette "
              f"buffers); (c) a comment this parser read wrong. Read every "
              f"one -- a comment a tool cannot parse is one a human misreads "
              f"too, and (c) is a fixable doc defect.")
        for x, a, b, w in ov[:20]:
            print(f"  {x:5d} B over  ${a:04X}+{w} > ${b:04X}  "
                  f"{'/'.join(m.byaddr[a])} -> {'/'.join(m.byaddr[b])}")
            print(f"            {m.site(a)}")



# Cross-ROM overlays. This tree aliases windows between contexts that are
# mutually exclusive: `disk.rom`'s `SECTOR_BUF` sits on top of basic-core's
# string pool, and `WBUF` on top of main's own `FSECTOR_BUF`. A per-component map cannot
# say what the disk side destroys while main is running, which is what steps 10
# and 11 of the disk-code eviction turn on (docs/archive/spec-diskcode-eviction.md
# §6.6aq/§6.6ar).
def overlays(maps: dict, min_width: int = 64) -> list:
    """[(owner_comp, owner_names, lo, hi, [(comp, addr, names)])] -- for every
    declared span of at least `min_width` bytes, the cells of OTHER components
    that fall inside it."""
    out = []
    for comp, m in maps.items():
        for a in sorted(m.width):
            w = m.width[a]
            if w < min_width:
                continue
            guests = []
            for other, om in maps.items():
                if other == comp:
                    continue
                for b in om.addrs:
                    if a <= b < a + w:
                        guests.append((other, b, "/".join(om.byaddr[b])))
            if guests:
                out.append((comp, "/".join(m.byaddr[a]), a, a + w, guests))
    return out



# The per-address document: one row per address, every name at it, every
# component that claims it, and the purpose in the author's own words. It
# answers a different question from the overlay table (which spans sit on top of
# which).
DOC = "docs/ram-map.md"
PURPOSE_MAX = 150


def purpose(m, a, flat=None) -> str:
    """The cell's own comment, flattened to one line.

    It quotes and truncates the author's words rather than summarising: a
    generated map that paraphrases is a second place for the truth to drift.
    It reads the declaration line, not the joined block. Joining continuation
    lines is right for the width (§6.6al) and wrong for the purpose (the joined
    text had `ERRMARK` swallow the next section's whole paragraph). The joined
    text is the fallback for a cell whose own line carries no comment at all.
    """
    for src in ([flat, m] if flat is not None else [m]):
        best = ""
        for n in m.byaddr[a]:
            if n not in src.expr:
                continue
            c = re.sub(r"\s+", " ", (src.expr[n][3] or "").strip())
            c = re.split(r"\s+---+\s+", c)[0].strip()
            if len(c) > len(best):
                best = c
        if best:
            if len(best) > PURPOSE_MAX:
                best = best[:PURPOSE_MAX - 1].rstrip() + "…"
            return best.replace("|", "\\|")
    return ""


def doc_rows(maps: dict, flat: dict | None = None) -> list:
    """[(addr, [(comp, names, width, rule, purpose, site)], [covering])]."""
    everything = sorted({a for m in maps.values() for a in m.addrs})
    out = []
    for a in everything:
        cells, cover = [], []
        for comp in sorted(maps):
            m = maps[comp]
            if a in m.byaddr:
                cells.append((comp, "/".join(m.byaddr[a]), m.width.get(a),
                              m.rule.get(a),
                              purpose(m, a, (flat or {}).get(comp)),
                              m.site(a)))
            else:
                # not a cell of this component; record whether it falls inside
                # one of its declared buffers (what the disk side sits on top
                # of, one address at a time)
                owner = m.covering(a, a + 1)
                if owner is not None:
                    cover.append((comp, "/".join(m.byaddr[owner]), owner))
        out.append((a, cells, cover))
    return out


def bios_rows(have: set) -> dict:
    """{address: (size, names, purpose)} for the standard cells and hooks that C-BIOS defines and neither BASIC nor the disk ROM has a
    note on. The purpose is the comment above the definition; its `F6BC-F6BD:` gives the size. A cell that no source line of ours
    names, outside its definition, is "Not used by name"."""
    used = set()
    for g in ("basic/*.asm", "basic/*.inc", "cbios/src/*.asm", "disk/*.asm", "disk/*.inc", "disk2/*.asm"):
        for f in glob.glob(g):
            for ln in open(f, errors="replace"):
                if not re.match(r"^\w+:?\s+equ\s", ln, re.IGNORECASE):
                    used.update(re.findall(r"[A-Za-z_]\w+", ln.split(";", 1)[0]))
    out = {}
    for p in CBIOS_DEFS[1:]:
        block = []
        for ln in open(p, errors="replace"):
            m = re.match(r"^([A-Za-z_]\w*):?\s+equ\s+\$([0-9A-Fa-f]{4})\b", ln, re.IGNORECASE)
            if not m:
                if ln.startswith(";"):
                    block.append(ln[1:].strip("; \n"))
                elif not ln.strip():
                    block = []
                continue
            a, why, size = int(m.group(2), 16), " ".join(x for x in block if x.strip("- ")), ""
            block = []
            h = re.match(r"^([0-9A-F]{4})(?:-([0-9A-F]{4}))?:\s*", why)
            if h:
                if int(h.group(1), 16) == a:
                    size = f"{int(h.group(2) or h.group(1), 16) - a + 1} B"
                why = why[h.end():]
            if "hooks" in p:
                size = "5 B"
            if a < STD_LO or a in have:
                continue
            if len(why) > PURPOSE_MAX:
                why = why[:PURPOSE_MAX - 1].rstrip() + "…"
            if a in out:
                size, names, why = out[a][0] or size, out[a][1] + "/" + m.group(1), out[a][2] or why
            else:
                names = m.group(1)
            out[a] = (size, names, why)
    return {a: (z, n, (w + ("" if used & set(n.split("/")) else (". " if w else "") + "Not used by name")).replace("|", "\\|"))
            for a, (z, n, w) in out.items()}


INTRO = """# The RAM map: what each address is for

Every cell that the source of zerobas and C-BIOS gives a name: the work area of the MSX standard from `$F380` up, and zerobas's own cells below it.

This page is generated: `make ram-map-doc` writes it from `basic/sysvars.inc`, `disk/equates.inc`, `disk/*.asm` and C-BIOS's `systemvars.asm` and `hooks.asm`, and
`make ram-map-check` fails when it is out of date. To change a row, change the comment at the cell.

How to read it:

* **component** is whose note it is: `basic`, `disk`, or `bios` for a cell that only C-BIOS's definitions describe.
* **purpose** is the comment at the cell, cut off when it is long. It says what zerobas uses the cell for; the published meaning is in the MSX2 Technical Handbook.
* **Not used by name**: no routine of zerobas names the cell. It can still be read or written as one of a row of cells, as the copies of the VDP's registers are.
* **size** is empty when the source does not give it. That does not mean one byte.
* **inside** names a buffer of the other component that covers the address. Parts of the disk ROM's memory and BASIC's overlap on purpose: they are never in use together.
* An address that is not here can still be in use, as part of a longer cell in front of it.
"""


def write_doc(maps: dict, path: str | None = None) -> str:
    """Render the document; write it only when `path` is given.

    Rendering and writing are separate so the gate and the selftest can compare
    without putting a temporary file anywhere (`tools/check_temp_root.py` stops
    stray temp files).
    """
    # the document's own maps reach into the standard work area; the callers'
    # maps (runs, ratchet, overlays) deliberately do not.
    wide = {c: Map(c, m.lo, DOC_HI) for c, m in maps.items()}
    flat = {c: Map(c, m.lo, DOC_HI, joint=False) for c, m in maps.items()}
    rows = doc_rows(wide, flat)
    L = []
    L.append("<!--")
    L.append("Copyright (c) 2026 Joost Yervante Damad")
    L.append("SPDX-License-Identifier: BSD-2-Clause")
    L.append("-->")
    L.append("")
    L += INTRO.split("\n")
    for comp in sorted(maps):
        m, w = maps[comp], wide[comp]
        std = sum(1 for a in w.addrs if a >= STD_LO)
        L.append(f"* **{comp}** — {len(m.addrs)} declared addresses in this "
                 f"project's own workspace `${m.lo:04X}..${STD_LO - 1:04X}` "
                 f"({len(m.width)} with a machine-readable width), plus "
                 f"**{std}** in the MSX standard work area at or above "
                 f"`${STD_LO:04X}`.")
    L.append("")
    L.append(f"## This project's own workspace (`${DEFAULT_LO:04X}..${STD_LO - 1:04X}`)")
    L.append("")
    L.append("| address | size | component | name(s) | purpose | inside |")
    L.append("|---|---|---|---|---|---|")
    split_done = False
    bios = bios_rows({a for a, _c, _v in rows})
    for a, cells, cover in sorted(rows + [(a, None, []) for a in bios], key=lambda r: r[0]):
        if a >= STD_LO and not split_done:
            split_done = True
            L.append("")
            L.append(f"## The MSX standard work area (`${STD_LO:04X}` and above)")
            L.append("")
            L.append("| address | size | component | name(s) | purpose | inside |")
            L.append("|---|---|---|---|---|---|")
        if cells is None:
            L.append(f"| `${a:04X}` | {bios[a][0]} | `bios` | `{bios[a][1]}` | {bios[a][2]} |  |")
            continue
        ins = "; ".join(f"`{c}` {n}" for c, n, _o in cover) or ""
        for i, (comp, names, w, rule, why, site) in enumerate(cells):
            size = f"{w} B" if w else ""
            L.append(f"| `${a:04X}` | {size} | `{comp}` | `{names}` | {why} "
                     f"| {ins if i == 0 else ''} |")
    L.append("")
    body = "\n".join(L) + "\n"
    if path is not None:
        with open(path, "w") as f:
            f.write(body)
    return body


# -------------------------------------------------------------- the gate
ALLOW = "tools/ram-width-allow.txt"
ALLOW_RE = re.compile(r"^(\S+)\s+(\S+)\s+(\S+)\s*(?:#.*)?$")


def width_key(m, a) -> tuple:
    """(component, names, why) -- keyed by name, never by address.

    A cell can move (`SH_OP..SH_ERR` moved 18 bytes out of the disk
    sector-buffer window): a pin on `$E36D` would go red on a correct change,
    a pin on the name follows the cell.
    """
    why = ("overruns" if a in m.overrun else
           "disputed" if a in m.disputed else "undeclared")
    return (m.comp, "/".join(sorted(m.byaddr[a])), why)


def load_allow(path: str) -> list:
    out = []
    try:
        lines = open(path).readlines()
    except OSError:
        return out
    for ln in lines:
        ln = ln.split("#", 1)[0].strip() if ln.lstrip().startswith("#") else ln
        ln = ln.rstrip("\n")
        if not ln.strip():
            continue
        m = ALLOW_RE.match(ln.strip())
        if m:
            out.append((m.group(1), m.group(2), m.group(3)))
    return out


def check(maps: dict, allow: list) -> tuple:
    """(rc, lines). A ratchet, in this tree's own allowlist idiom.

    An allowlist that only suppresses is rot (`tools/check_temp_root.py` says so
    about its own). This one is a control in both directions: a cell with no
    trusted width that is not pinned is an error, and a pin that no longer
    matches is equally an error. The list may shrink and may never grow, so
    cells whose width lives only in prose can be burned down and never quietly
    come back.

    It does not gate the runs, on purpose. An unattributed run is a candidate:
    a cell addressed only as an offset in code has no `equ` and is invisible.
    Failing a build on "this looks free" would encode the error
    `tools/check_ram_claims.py`'s header warns about.
    """
    have, lines, rc = set(), [], 0
    for comp in sorted(maps):
        m = maps[comp]
        for a in m.addrs:
            if a not in m.width:
                have.add(width_key(m, a))
    want = set(allow)
    new = sorted(have - want)
    stale = sorted(want - have)
    lines.append(f"ram-map: {len(have)} cell(s) with no trusted width, "
                 f"{len(want)} pinned in {ALLOW}")
    if new:
        rc = 1
        lines.append(f"🔴 {len(new)} cell(s) have NO TRUSTED WIDTH and are NOT "
                     f"pinned. Declare the width in the cell's own comment "
                     f"(`(2 B)`, `(n bytes)`, or an explicit `$LO..$HI`), or "
                     f"add a line here with the reason:")
        for c, n, w in new:
            lines.append(f"     {c} {n} {w}")
    if stale:
        rc = 1
        lines.append(f"🔴 {len(stale)} pin(s) no longer match anything -- the "
                     f"cell gained a width, was renamed, or is gone. 🎯 THIS "
                     f"IS THE GOOD DIRECTION: delete the line. The list may "
                     f"SHRINK and may never grow.")
        for c, n, w in stale:
            lines.append(f"     {c} {n} {w}")
    if not new and not stale:
        lines.append("🟢 every cell with no trusted width is pinned, and every "
                     "pin still matches.")
    lines.append("⚠️ THIS GATE DOES NOT CHECK THE RUNS. An unattributed run is "
                 "a CANDIDATE, never free space: a cell addressed only as an "
                 "offset in code has no `equ` and is invisible here.")
    return rc, lines


def disk_floor(m, top=None) -> tuple:
    """(offenders, tagged) for the diskless floor: [TXTMAX, TXTMAX_NODISK).

    `top` replaces TXTMAX_NODISK: `--floor-top F380` asks what would stand in the
    way if the diskless ceiling rose to $F380. A `BOOT-ONLY` tag counts too: a
    cell used only by the boot scan, before any program exists (SCAN_*).

    The diskless build's text ceiling sits above the disk build's, and what lies
    between is program RAM on a diskless machine, so a basic cell declared there
    is overwritten by the user's program unless only Disk BASIC ever uses it.
    ws_shift.py checks this only at move time, from a hand-typed --disk-only
    list, and FRE(0) is never gated as an absolute. Every basic name in the
    window must carry `DISK-ONLY` at the head of its own comment, or be a bare
    alias (`equ NAME`) of a tagged name. NOT-A-CELL constants are exempt.
    """
    tx, tn = m.vals.get("TXTMAX"), m.vals.get("TXTMAX_NODISK")
    if top is not None:
        tn = top
    if tx is None or tn is None:
        return [("<map>", "TXTMAX / TXTMAX_NODISK do not resolve")], []

    def tag(n):
        rec = m.raw.get(n)
        head = rec[3].split(";")[0][:120] if rec and rec[3] else ""
        return "DISK-ONLY" in head or "BOOT-ONLY" in head

    offenders, tagged = [], []
    for n, v in sorted(m.vals.items(), key=lambda kv: kv[1]):
        if not (tx <= v < tn) or m.not_a_cell(n):
            continue
        expr = m.raw.get(n, ("",))[0].strip()
        if tag(n) or (re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", expr) and tag(expr)):
            tagged.append(n)
        else:
            offenders.append((n, f"${v:04X}"))
    return offenders, tagged


# ---------------------------------------------------------------- selftest
WIDTH_VECTORS = [
    # (addr, comment, expected width, why this vector exists)
    (0xE800, "4 CALLF trampolines, 5 bytes each ($E800-$E813)", 20,
     "R1 explicit range -- and 4*5=20 agrees with the prose"),
    (0xE7FD, "k_47B2 entry RR, FCB+33..35 (24-bit, 3 bytes)", 3,
     "R3 beats R4: '33..35' is not a width, '24-bit' is not 24 bytes"),
    (0xE774, "byte offset into SECTOR_BUF (word, 0..512)", 2,
     "R4 order: 'byte offset' must not beat '(word)'"),
    (0xE2A0, "512-byte sector buffer", 512, "R2 hyphenated"),
    (0xE9F1, "write buffer length (2 B)", 2, "R3 bare B"),
    (0xE4B9, "-> 11-byte search name (word)", 2,
     "R2 beats R3: the 11 bytes are the POINTEE, the cell is a word"),
    (0xE816, "word -> the 512-byte DATA/sector buffer", 2,
     "R2 beats R3 again -- the overlap check found both of these"),
    (0xE55D, "our slot byte for the HPHYD inter-slot hook (1)", 1,
     "R6 this tree's OWN convention: 229 equ comments end in a bare (N)"),
    (0xF92A, "computed VRAM byte address of the current pixel (2)", 2,
     "R6 again -- and it is why coverage went 31% -> 72% on the basic map"),
    (0xF247, "current drive index (0..4)", None,
     "🔴 NEGATIVE CONTROL: a RANGE in parens is not a width"),
    (0x5058, "MSX-DOS-1 kernel SETDTA-time entry (M19)", None,
     "🔴 NEGATIVE CONTROL: a finding id in parens is not a width"),
    (0xE000, "the media byte ($F9)", None,
     "🔴 NEGATIVE CONTROL: a hex literal in parens is not a width"),
    (0xE001, "a (2) that is not at the END of the comment", None,
     "🔴 NEGATIVE CONTROL: R6 is ANCHORED -- unanchor it and this reads as 2"),
    (0xE760, "saved $A8 primary-slot config", None,
     "🔴 NEGATIVE CONTROL: no width declared -> UNDECLARED, never 1"),
    (0xE761, "saved slot secondary ($FFFF) live value", None,
     "🔴 NEGATIVE CONTROL: a $-literal is not a range"),
    (0xE800, "lives at $E900-$E9FF", None,
     "🔴 NEGATIVE CONTROL: a range that is not THIS cell's is ignored"),
    # Hex literals and zero widths, pinned by the real comment that produced one
    # of them.
    (0xE02A, "tokeniser: &H/&O constant token to emit ($0C/$0B)", None,
     "🔴 NEGATIVE CONTROL, AND IT SHIPPED WRONG: `$0B` read as `0 B`, so "
     "TKRTOK declared itself ZERO bytes wide. The `($F9)` control above "
     "missed it because the hazard is the `$`, not the parens"),
    (0xE02B, "a plain 0 B claim", None,
     "🔴 NEGATIVE CONTROL: a width of ZERO is refused whatever rule made it"),
    (0xE02C, "0 bytes of anything", None,
     "🔴 NEGATIVE CONTROL: the same floor through the spelled-out form"),
    (0xE02D, "emit $1B then $2B", None,
     "🔴 NEGATIVE CONTROL: neither hex literal is a byte count"),
    (0xE02E, "a 12 B cell that mentions $0B in passing", 12,
     "🟢 POSITIVE CONTROL: the lookbehind must not blind the rule to a REAL "
     "count sitting beside a hex literal"),
    # A FREE-RAM claim is about empty space.
    (0xE058, "ceiling (2) FREE-RAM $E058..$E07F the rest of the retired stack",
     None,
     "🔴 NEGATIVE CONTROL, AND IT SHIPPED WRONG: a `FREE-RAM $LO..$HI` claim "
     "starting at the cell's OWN address outranked the `(2)` it declares, "
     "because RANGE is the first rule -- a 2-byte pointer read 40 B. "
     "\u26a0\ufe0f The answer is None, NOT 2: stripping the claim removes a WRONG "
     "width, it does not manufacture a right one (the `(2)` is no longer final, "
     "and R6 is anchored). The cell still has to declare itself on its own line"),
    (0xE059, "ceiling FREE-RAM $E059..$E07F the rest (2 B)", 2,
     "\U0001f7e2 POSITIVE CONTROL: ...and once it DOES, the claim beside it is "
     "harmless"),
    (0xE5C0, "file data / read sector buffer ($E5C0..$E7BF)", 512,
     "🟢 POSITIVE CONTROL: a REAL declared range is still authoritative -- the "
     "FREE-RAM strip must not blind the rule that settles the big buffers"),
]


def selftest(lo, hi) -> int:
    ok = {}

    # ---- A3 width vocabulary, with three negative controls -----------------
    bad = []
    for addr, cmt, want, why in WIDTH_VECTORS:
        got, _ = declared_width(addr, cmt)
        if got != want:
            bad.append(f"${addr:04X} {cmt!r}: want {want}, got {got}")
        print(f"    A3 {'ok ' if got == want else 'FAIL'} "
              f"{str(want):>5} <- {cmt[:46]!r:48} {why}")
    ok["A3 width vocabulary (22 vectors, 13 negative)"] = not bad
    for b in bad:
        print(f"    A3 MISMATCH {b}")

    # ---- A1/A2 planted chain + planted gap ---------------------------------
    raw, _ = parse(files_for("basic"))
    real, _ = resolve(dict(raw))
    ra = sorted({v for n, v in real.items() if lo <= v < hi})
    # Plant in a window no real cell occupies. A hand-picked window, or the
    # map's own largest gap, rides the corpus: a real name between the plants,
    # or a gap inside `TOKBUF`'s declared span (containment suppresses its
    # runs), makes arms go red on a corpus change rather than on a defect.
    # `$D000..$D800` carries no `equ` in either component (asserted below, so
    # this cannot rot silently) and the plants get a window of their own. The
    # real corpus is still exercised, by A6, A7 and A10.
    PLANT_LO, PLANT_HI = 0xD000, 0xD800
    ok["A0 the plant window is empty of real cells, in BOTH components -- "
       "without this every planted arm below is a claim about a collision"] = \
        not [v for v in real.values() if PLANT_LO <= v < PLANT_HI] and \
        not [v for v in resolve(dict(parse(files_for("disk"))[0]))[0].values()
             if PLANT_LO <= v < PLANT_HI]
    base = PLANT_LO + 8
    p = dict(raw)
    p["__PLANT_BASE"] = (f"${base:04X}", "<plant>", 0, None)
    p["__PLANT_STEP"] = ("__PLANT_BASE + 4*2", "<plant>", 0, None)
    p["__PLANT_FAR"] = (f"${base + 24:04X}", "<plant>", 0, None)
    # A5's plants ride in the same fixture: a declared 8-byte cell 24 B before
    # its neighbour must yield a 16 B RUN, and an undeclared one must not.
    p["__PW_BASE"] = (f"${base + 64:04X}", "<plant>", 0, "the thing (8 bytes)")
    p["__PW_NEXT"] = (f"${base + 88:04X}", "<plant>", 0, "next (word)")
    m = Map("basic", PLANT_LO, PLANT_HI, raw=p, files=files_for("basic"))
    want_step = m.vals["__PLANT_BASE"] + 8
    ok["A1 arithmetic chain `X equ Y+N*M` resolves"] = \
        m.vals.get("__PLANT_STEP") == want_step
    gap = next((b - a for a, b in zip(m.addrs, m.addrs[1:])
                if a == want_step), None)
    ok["A2 planted 16 B gap is found by the walk"] = gap == 16

    # ---- A5 run vs undeclared, with the undeclared plant as the control ----
    runs, _ = m.runs()
    got_run = [(g, s) for g, s, e, o in runs if o == m.vals["__PW_BASE"]]
    ok["A5 declared width -> a 16 B unattributed run"] = \
        got_run == [(16, m.vals["__PW_BASE"] + 8)]
    und_addrs = {a for _, a, _, _ in m.undeclared()}
    run_owners = {o for _, _, _, o in runs}
    ok["A5 NEGATIVE: undeclared plant is in ⚠️, NOT in 🟢"] = \
        (m.vals["__PLANT_BASE"] in und_addrs
         and m.vals["__PLANT_BASE"] not in run_owners)

    # ---- A4 .asm visibility, with the .inc-only glob as the control --------
    d_all = Map("disk", lo, hi)
    d_inc = Map("disk", lo, hi, inc_only=True)
    # The arm is about visibility of an .asm-declared cell, not the value, so
    # the value is read from the declaration itself (a pinned literal breaks
    # when the cell moves).
    def _decl(path, name):
        for ln in open(path):
            m = re.match(rf"^{name}\s+equ\s+\$([0-9A-Fa-f]{{4}})\b", ln)
            if m:
                return int(m.group(1), 16)
        return None
    # (P1_BLIT, declared only in disk/init.asm, carries the arm.)
    _tramp = _decl("disk/init.asm", "P1_BLIT")
    ok["A4 `.asm` cells are visible (P1_BLIT, disk/init.asm)"] = \
        _tramp is not None and d_all.vals.get("P1_BLIT") == _tramp
    ok["A4 NEGATIVE: the old `.inc`-only glob could NOT see it"] = \
        "P1_BLIT" not in d_inc.vals
    ok["A4 and it brought >=10 more page-3 cells with it"] = \
        len(d_all.addrs) - len(d_inc.addrs) >= 10

    # ---- A6 per-component namespaces (the shadowing control) ---------------
    b_all = Map("basic", lo, hi)
    # The twin: one name, a different address per ROM. No real name is still
    # declared at two addresses, so the arm plants a twin in two temp files:
    # each file resolved on its own keeps its address (what one namespace per
    # ROM buys), one merged namespace shadows them to a single address.
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                    "probes", "lib"))
    import probe_tmp  # noqa: E402 -- the temp root's chokepoint (temp-root-check)
    _tw = []
    for _n, _v in (("rammap_twin_b.inc", 0xE111), ("rammap_twin_d.inc", 0xE222)):
        _p = probe_tmp.tmp(_n)
        open(_p, "w").write(f"ZB_TWIN         equ     ${_v:04X}   ; the planted twin (1 B)\n")
        _tw.append(_p)
    _bv, _ = resolve(parse([_tw[0]])[0])
    _dv, _ = resolve(parse([_tw[1]])[0])
    ok["A6 per-ROM twin visible in BOTH maps (a planted ZB_TWIN)"] = \
        _bv.get("ZB_TWIN") == 0xE111 and _dv.get("ZB_TWIN") == 0xE222
    merged, _ = parse(_tw)
    mvals, _ = resolve(merged)
    ok["A6 NEGATIVE: one merged namespace shadows it to a single address"] = \
        mvals.get("ZB_TWIN") in (0xE111, 0xE222) and len({mvals.get("ZB_TWIN")}) == 1 \
        and not (0xE111 in mvals.values() and 0xE222 in mvals.values())

    # ---- A8 an untrustworthy width must demote, not produce a number ------
    p2 = dict(raw)
    p2["__OV_A"] = (f"${base + 128:04X}", "<plant>", 0, "big (64 bytes)")
    p2["__OV_B"] = (f"${base + 136:04X}", "<plant>", 0, "next (word)")
    p2["__DI_A"] = (f"${base + 200:04X}", "<plant>", 0, "one way (8 bytes)")
    p2["__DI_A2"] = (f"${base + 200:04X}", "<plant>", 0, "other way (word)")
    p2["__DI_B"] = (f"${base + 240:04X}", "<plant>", 0, "after (word)")
    m2 = Map("basic", PLANT_LO, PLANT_HI, raw=p2, files=files_for("basic"))
    a_ov, a_di = m2.vals["__OV_A"], m2.vals["__DI_A"]
    r2_owners = {o for _, _, _, o in m2.runs()[0]}
    ok["A8 a width that overruns its neighbour yields NO run"] = \
        a_ov in m2.overrun and a_ov not in r2_owners and a_ov not in m2.width
    ok["A8 aliased names that disagree -> DISPUTED, no run"] = \
        a_di in m2.disputed and a_di not in r2_owners
    ok["A8 NEGATIVE: both still appear in the ⚠️ list"] = \
        {a_ov, a_di} <= {a for _, a, _, _ in m2.undeclared()}

    # ---- A9 an imported cell bounds a run but never owns one --------------
    p3 = dict(raw)
    # same cell, same width, same following gap; the only difference is which
    # file declared it, which makes this a control rather than a demo.
    p3["__IMP_A"] = (f"${base + 300:04X}", "disk/basic-resident-abi.inc", 0,
                     "imported (2)")
    p3["__IMP_B"] = (f"${base + 340:04X}", "<plant>", 0, "native (2)")
    p3["__NAT_A"] = (f"${base + 400:04X}", "<plant>", 0, "native (2)")
    p3["__NAT_B"] = (f"${base + 440:04X}", "<plant>", 0, "native (2)")
    m3 = Map("basic", PLANT_LO, PLANT_HI, raw=p3, files=files_for("basic"))
    owners3 = {o for _, _, _, o in m3.runs()[0]}
    ok["A9 an ABI-IMPORTED cell owns NO run (the gap after it is full of the "
       "other ROM's cells this map cannot see)"] = \
        m3.vals["__IMP_A"] in m3.width and m3.vals["__IMP_A"] not in owners3
    ok["A9 NEGATIVE: the SAME shape in a native file DOES own one, so the "
       "suppression is about the FILE and not about the fixture"] = \
        m3.vals["__NAT_A"] in owners3

    # ---- A10 the width was declared and the parser read the wrong line ----
    # Blindness (5): a long `equ` comment wraps onto bare `;` continuation lines
    # and the width often lands there.
    lines = ["SH_SRC   equ  SH_LEN + 1   ; SNAPSHOT arg: source descriptor\n",
             "                           ; address (2 B)\n",
             "SH_PTR   equ  SH_SRC + 2   ; result: ALLOC's body ptr\n",
             "\n",
             "; a loose paragraph that mentions 99 bytes and owns no cell\n"]
    ok["A10 a continuation line is joined to its declaration"] = \
        continuation(lines, 1) == [" SNAPSHOT-less second line placeholder"][:0] + \
        [l.rstrip("\n").split(";", 1)[1] for l in lines[1:2]]
    joined = "x " + " ".join(continuation(lines, 1))
    ok["A10 ...and the width on it is then READ (2 B)"] = \
        declared_width(0xE36F, joined)[0] == 2
    ok["A10 NEGATIVE: the declaration line ALONE has no width -- which is "
       "exactly what made 17 cells read as undeclared"] = \
        declared_width(0xE36F, " SNAPSHOT arg: source descriptor")[0] is None
    ok["A10 NEGATIVE: joining STOPS at the next declaration, so a later "
       "cell's comment cannot donate a width"] = \
        continuation(lines, 3) == []
    ok["A10 NEGATIVE: and it stops before a loose paragraph, so its '99 "
       "bytes' can never become a width"] = \
        all("99" not in c for c in continuation(lines, 1))
    # ---- A16 a section header ends the comment ----------------------------
    # The A10 paragraph arm above is separated by a blank line and so cannot see
    # this: a `; --- ... ---` header is itself a comment line, so the walk would
    # run through it into the next section. Measured on the real corpus:
    # `LHS_VARTYPE` swallowed 1800+ characters including "a 26-byte map"
    # describing DEFTBL and declared itself 26 bytes wide; it is 1.
    sect = ["LV   equ  $F152   ; the LHS variable's resolved\n",
            "                  ; type, latched before eval\n",
            "; --- Math float pack, slice F3 S3b RAM -------------------\n",
            "; docs/spec.md: the per-letter DEFtbl, a 26-byte map\n",
            "; (index name0-'A', A..Z) holding the default type\n"]
    ok["A16 the walk STOPS at a `; --- section --- ` header"] = \
        len(continuation(sect, 1)) == 1
    ok["A16 NEGATIVE: so the NEXT section's '26-byte' cannot become this "
       "cell's width"] = \
        declared_width(0xF152, "x " + " ".join(continuation(sect, 1)))[0] is None
    ok["A16 NEGATIVE: without the stop it WOULD have -- the arm can fail"] = \
        declared_width(0xF152, "x " + " ".join(
            l.split(";", 1)[1] for l in sect[1:]))[0] == 26
    # Positive control: an ordinary continuation still joins, or this stop would
    # undo A10 and take SH_SRC's width with it.
    ok["A16 POSITIVE: a continuation with no header still joins"] = \
        len(continuation(lines, 1)) == 1
    # ...and the same thing on the real corpus, two-sided.
    b_joint = Map("basic", lo, hi, joint=True)
    b_flat = Map("basic", lo, hi, joint=False)
    # (full range: the default window $E000..$F380 holds no basic cell whose
    # width only joining finds)
    _bjf = Map("basic", 0, 0x10000, joint=True)
    _bff = Map("basic", 0, 0x10000, joint=False)
    ok["A10 on the real corpus it RAISES coverage"] = \
        len(_bjf.width) > len(_bff.width)
    ok["A10 NEGATIVE: and the control reproduces the OLD coverage exactly, "
       "so the gain is the continuations and nothing else"] = \
        len(b_flat.width) == len(Map("basic", lo, hi, joint=False).width)
    # (DEFTBL is the anchor cell, on a full-range map as above)
    bj_full = Map("basic", 0, 0x10000, joint=True)
    bf_full = Map("basic", 0, 0x10000, joint=False)
    a_shsrc = bj_full.vals["DEFTBL"]
    ok[f"A10 DEFTBL ${a_shsrc:04X} reads 26 B with joining and nothing "
       "without it (the address is read from the symbol, not typed here)"] = \
        bj_full.width.get(a_shsrc) == 26 and bf_full.width.get(a_shsrc) is None


    # ---- A11 containment: a gap inside a declared span is not a run --------
    # A cell declared inside a buffer's span: comparing only consecutive pairs
    # reported the bytes after it as unattributed (§6.6ar's
    # false candidates).
    p4 = dict(raw)
    p4["__BUF"] = (f"${PLANT_LO + 0x100:04X}", "<plant>", 0,
                   f"a buffer (${PLANT_LO + 0x100:04X}..${PLANT_LO + 0x1FF:04X})")
    p4["__TENANT"] = (f"${PLANT_LO + 0x140:04X}", "<plant>", 0, "inside it (2)")
    p4["__AFTER"] = (f"${PLANT_LO + 0x200:04X}", "<plant>", 0, "next (word)")
    m4 = Map("basic", PLANT_LO, PLANT_HI, raw=p4, files=files_for("basic"))
    a_buf, a_ten = m4.vals["__BUF"], m4.vals["__TENANT"]
    ok["A11 an explicit RANGE keeps its width although a cell sits inside "
       "it -- the overrun demotion would have deleted it"] = \
        m4.width.get(a_buf) == 256 and a_buf not in m4.overrun
    r4 = {(g, st) for g, st, e, o in m4.runs()[0]}
    ok["A11 the gap after the TENANT is attributed to the enclosing buffer, "
       "not reported as free"] = \
        not any(st == a_ten + 2 for _g, st in r4)
    ok["A11 covering() names the owner"] = \
        m4.covering(a_ten + 2, a_buf + 256) == a_buf
    # NEGATIVE: the same gap outside any span is still a run, so containment
    # suppresses by containment and not by accident.
    p5 = dict(raw)
    p5["__L"] = (f"${PLANT_LO + 0x300:04X}", "<plant>", 0, "lone (2)")
    p5["__R"] = (f"${PLANT_LO + 0x340:04X}", "<plant>", 0, "next (word)")
    m5 = Map("basic", PLANT_LO, PLANT_HI, raw=p5, files=files_for("basic"))
    ok["A11 NEGATIVE: the same shape with NO enclosing span IS a run"] = \
        any(st == m5.vals["__L"] + 2 for _g, st, _e, _o in m5.runs()[0])
    ok["A11 NEGATIVE: a DERIVED width that overruns is still demoted -- the "
       "exemption is for explicit ranges only"] = \
        m2.vals["__OV_A"] in m2.overrun

    # ---- A12 the gate: a ratchet that fails in both directions ------------
    class _M:
        def __init__(self, comp, addrs, width, byaddr):
            self.comp, self.addrs, self.width, self.byaddr = \
                comp, addrs, width, byaddr
            self.overrun, self.disputed = {}, {}
    fake = {"x": _M("x", [1, 2], {1: 2}, {1: ["A"], 2: ["B"]})}
    rc0, _ = check(fake, [("x", "B", "undeclared")])
    ok["A12 pinned + matching -> green"] = rc0 == 0
    rc1, l1 = check(fake, [])
    ok["A12 NEGATIVE: an UNPINNED width-less cell is RED"] = \
        rc1 == 1 and any("NOT pinned" in x for x in l1)
    rc2, l2 = check(fake, [("x", "B", "undeclared"), ("x", "GONE", "undeclared")])
    ok["A12 NEGATIVE: a pin that matches NOTHING is RED -- the list may "
       "SHRINK and may never grow"] = \
        rc2 == 1 and any("no longer match" in x for x in l2)
    ok["A12 the gate SAYS it does not police the runs"] = \
        any("CANDIDATE, never free space" in x for x in check(fake, [
            ("x", "B", "undeclared")])[1])
    ok["A12 the pin is keyed by NAME, not by address"] = \
        width_key(_M("x", [9], {}, {9: ["Z", "Y"]}), 9) == \
        ("x", "Y/Z", "undeclared")
    ok["A12 the real allowlist parses and is non-empty"] = \
        len(load_allow(ALLOW)) > 0
    ok["A12 NEGATIVE: a missing allowlist parses as EMPTY, which makes the "
       "gate RED rather than silently green"] = \
        load_allow("/nonexistent/ram-width-allow.txt") == []

    # ---- A13 the cross-ROM overlay -----------------------------------------
    maps13 = {"basic": b_all, "disk": d_all}
    ov13 = overlays(maps13)
    owners13 = {(c, n) for c, n, _a, _b, _g in ov13}
    ok["A13 disk's SECTOR_BUF is reported as hosting main's cells -- the "
       "overlay §6.6aq is about"] = \
        any(c == "disk" and "SECTOR_BUF" in n for c, n in owners13)
    # disk's SECTOR_BUF hosts main's cells; the several-guest overlay is main's
    # FWBUF hosting the disk ROM's WRBLK cells.
    ok["A13 ...and an overlay names more than one guest (main's FWBUF)"] = \
        any(c == "basic" and "FWBUF" in n and len(g) > 1
            for c, n, _a, _b, g in ov13)
    ok["A13 NEGATIVE: a component never reports ITSELF as a guest"] = \
        all(all(gc != c for gc, _ga, _gn in g)
            for c, _n, _a, _b, g in ov13)
    ok["A13 NEGATIVE: a span below the threshold is not reported"] = \
        overlays(maps13, min_width=0x10000) == []


    # ---- A14 the per-address document --------------------------------------
    maps14 = {"basic": b_all, "disk": d_all}
    rows14 = doc_rows(maps14, {c: Map(c, lo, hi, joint=False)
                               for c in maps14})
    byaddr14 = {a: (cells, cover) for a, cells, cover in rows14}
    ok["A14 every declared address of BOTH components has a row"] = \
        set(byaddr14) == set(b_all.addrs) | set(d_all.addrs)
    # The probe address must be a declared cell, not just an address inside the
    # buffer: this table has a row per declaration, so a byte in the middle of
    # TEMPPOOL's body has no row to carry the annotation. Disk's SECTOR_BUF is
    # main's FSECTOR_BUF, so the overlay probed is the disk ROM's WRBLK_MULACC,
    # parked inside main's FWBUF.
    ok["A14 a disk cell INSIDE basic's FWBUF names that buffer"] = \
        any("FWBUF" in n for _c, n, _o
            in byaddr14[d_all.vals["WRBLK_MULACC"]][1])
    # (DRV_NUM: a cell of the disk ROM's own, at the published SLTWRK place, in no buffer.)
    ok["A14 NEGATIVE: an address outside every foreign buffer names none"] = \
        byaddr14[d_all.vals["DRV_NUM"]][1] == []
    # A cell's width may live on its continuation line, which is why joining
    # exists and why the purpose must not join: read on every cell that has one.
    flat14 = {c: Map(c, lo, hi, joint=False) for c in maps14}
    ok["A14 the purpose is the DECLARATION line, not the joined block -- the "
       "first draft had a cell swallow the next section's paragraph"] = \
        any(len(purpose(m, a, flat14[c])) < len(purpose(m, a)) for c, m in maps14.items() for a in m.byaddr)
    ok["A14 a pipe in a comment is escaped, so one cell cannot split a row"] = \
        all("|" not in p.replace("\\|", "")
            for _a, cells, _cv in rows14 for p in [c[4] for c in cells])
    ok["A14 NEGATIVE: a purpose longer than the cap is truncated with an "
       "ellipsis rather than silently cut"] = \
        all(len(p) <= PURPOSE_MAX and (len(p) < PURPOSE_MAX or p.endswith("…"))
            for _a, cells, _cv in rows14 for p in [c[4] for c in cells])


    # ---- A15 the document reaches the MSX standard work area; the arithmetic
    # does not. The run walk and the width ratchet must not be dragged up there
    # with it.
    wide15 = {c: Map(c, lo, DOC_HI) for c in ("basic", "disk")}
    ok["A15 the wide map SEES the standard work area (LINLEN, EXPTBL)"] = \
        any(a >= STD_LO for a in wide15["basic"].addrs) and \
        wide15["basic"].vals.get("LINLEN", 0) >= STD_LO and \
        wide15["disk"].vals.get("EXPTBL", 0) >= STD_LO
    ok["A15 NEGATIVE: the ANALYSIS map stops below it, so no run and no pin "
       "is ever claimed up there"] = \
        all(a < STD_LO for a in b_all.addrs) and \
        all(a < STD_LO for a in d_all.addrs)
    doc15 = write_doc({c: Map(c, lo, hi) for c in ("basic", "disk")})
    ok["A15 the document carries BOTH sections"] = \
        "## This project's own workspace" in doc15 and \
        "## The MSX standard work area" in doc15
    ok["A15 a standard-area cell has a row"] = "`$F3B0`" in doc15
    ok["A15 the page says where the standard's own meaning of a cell is"] = \
        "the published meaning is in the MSX2 Technical Handbook" in doc15

    # ---- A7 sym seeding, with --no-sym as the control ---------------------
    d_nosym = Map("disk", lo, hi, use_sym=False)
    # The arm's subject must be a cell the source resolver cannot evaluate.
    # `WA_SEG_ROM` is `P1_BLIT + (wa_seg_rom_tmpl - p1_blit_tmpl)`, a label
    # difference only the assembler can evaluate (`P1_BLIT` itself has an
    # absolute `equ`). Pinning the address as well is deliberate: an arm that
    # only checked `in from_sym` would pass on a cell resolved to the wrong
    # place. The value is the disk sym's own, since the arm is about the sym
    # supplying the cell, not where.
    _cc = next((int(mm.group(1), 16) for mm in (re.match(r"WA_SEG_ROM\s+EQU\s+0?([0-9A-Fa-f]+)H", l)
                for l in open("build/disk.sym")) if mm), None)
    ok["A7 sym supplies a label-derived cell (WA_SEG_ROM, from build/disk.sym)"] = \
        _cc is not None and d_all.vals.get("WA_SEG_ROM") == _cc \
        and "WA_SEG_ROM" in d_all.from_sym
    ok["A7 NEGATIVE: without the sym it is absent from the map"] = \
        "WA_SEG_ROM" not in d_nosym.vals
    ok["A7 cross-check is non-vacuous and clean"] = \
        d_all.crosschecked > 20 and not d_all.disagree

    # ---- A-NAC NOT-A-CELL: a marked constant leaves the cell set, still resolves -
    # (TXTMAX equals $E000, the workspace floor.) Two plants at in-window
    # addresses; only the marked one may vanish from byaddr, and a name that
    # uses it must still resolve through it.
    p9 = dict(raw)
    b9 = PLANT_LO + 200
    p9["__NAC_CONST"] = (f"${b9:04X}", "<plant>", 0, "NOT-A-CELL: a ceiling")
    p9["__NAC_USER"] = ("__NAC_CONST - 4", "<plant>", 0, None)
    p9["__NAC_CELL"] = (f"${b9 + 16:04X}", "<plant>", 0, "a real one (2 B)")
    m9 = Map("basic", PLANT_LO, PLANT_HI, raw=p9, files=files_for("basic"))
    ok["A-NAC a NOT-A-CELL constant is not a cell of the map"] = \
        "__NAC_CONST" not in m9.byaddr.get(b9, [])
    ok["A-NAC ...but still resolves for the names that use it"] = \
        m9.vals.get("__NAC_USER") == b9 - 4
    ok["A-NAC NEGATIVE: an unmarked neighbour IS still a cell"] = \
        "__NAC_CELL" in m9.byaddr.get(b9 + 16, [])

    # ---- A17 the diskless floor ---------------------------------------------
    _fm = Map("basic", 0, 0x10000, use_sym=False)
    _off, _tag = disk_floor(_fm)
    for _n, _a in _off:
        print(f"  A17 untagged on the diskless floor: {_n} {_a}")
    ok["A17 the real tree: no untagged cell on the diskless floor"] = not _off
    ok["A17 ...and the check is not vacuous (>= 3 tagged names there)"] = len(_tag) >= 3
    _tx = _fm.vals["TXTMAX"]
    _raw = dict(_fm.raw)
    _raw["ZZ_FLOOR_PLANT"] = (f"${_tx + 1:04X}", "plant", 0, "a cell anyone might add (1)")
    _off2, _ = disk_floor(Map("basic", 0, 0x10000, raw=_raw, use_sym=False))
    ok["A17 NEGATIVE: an untagged cell planted on the floor is RED"] = \
        any(n == "ZZ_FLOOR_PLANT" for n, _a in _off2)
    _raw3 = dict(_fm.raw)
    _src = next(n for n in _tag if _fm.raw[n][0].strip().startswith("$"))
    _raw3["ZZ_FLOOR_ALIAS"] = (_src, "plant", 0, "an alias with no tag")
    _off3, _tag3 = disk_floor(Map("basic", 0, 0x10000, raw=_raw3, use_sym=False))
    ok["A17 a bare alias of a tagged name is accepted (FAT_DBUF's shape)"] = \
        "ZZ_FLOOR_ALIAS" in _tag3 and all(n != "ZZ_FLOOR_ALIAS" for n, _a in _off3)
    for _w, _want in (("BOOT-ONLY: the boot scan's (1)", True), ("BOOT ONLY: no hyphen (1)", False)):
        _raw4 = dict(_fm.raw)
        _raw4["ZZ_FLOOR_BOOT"] = (f"${_tx + 1:04X}", "plant", 0, _w)
        _off4, _ = disk_floor(Map("basic", 0, 0x10000, raw=_raw4, use_sym=False))
        ok["A17 a BOOT-ONLY tag is accepted" if _want else
           "A17 NEGATIVE: `BOOT ONLY` (no hyphen) is RED"] = \
            (all(n != "ZZ_FLOOR_BOOT" for n, _a in _off4) == _want)
    # --floor-top moves the floor's top: a planted untagged cell at $F37E is
    # listed by the default floor (TXTMAX_NODISK, $F380) and not by a lower top.
    _raw5 = dict(_fm.raw)
    _raw5["ZZ_UNDER_F380"] = ("$F37E", "plant", 0, "an untagged cell under $F380 (1)")
    _fm5 = Map("basic", 0, 0x10000, raw=_raw5, use_sym=False)
    _offd5, _ = disk_floor(_fm5)
    _offt5, _ = disk_floor(_fm5, top=0xF000)
    ok["A17 --floor-top moves the floor (a top below $F37E omits a cell the default lists)"] = \
        any(n == "ZZ_UNDER_F380" for n, _a in _offd5) and \
        not any(n == "ZZ_UNDER_F380" for n, _a in _offt5)

    print()
    for k, v in ok.items():
        print(f"  SELFTEST: {'PASS' if v else 'FAIL'}  {k}")
    print(f"  SELFTEST: {sum(ok.values())}/{len(ok)} arms pass")
    return 0 if all(ok.values()) else 1


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    lo = int(args[0], 16) if len(args) > 0 else DEFAULT_LO
    hi = int(args[1], 16) if len(args) > 1 else DEFAULT_HI
    if "--selftest" in sys.argv:
        return selftest(lo, hi)

    inc_only = "--inc-only" in sys.argv
    comps = [c for c in ("basic", "disk")
             if f"--{c}" in sys.argv] or ["basic", "disk"]
    if "--doc" in sys.argv:
        maps = {c: Map(c, lo, hi) for c in ("basic", "disk")}
        body = write_doc(maps, DOC)
        nrows = sum(1 for ln in body.splitlines()
                    if ln.startswith("| `$"))
        print(f"{DOC}: {body.count(chr(10))} lines, {nrows} row(s) "
              f"(one per declared address; the count used to come from the "
              f"NARROW maps and under-reported the standard work area)")
        return 0
    if "--floor-top" in sys.argv:
        # Advisory, never a gate: what still stands below a projected diskless
        # ceiling, untagged. TXTMAX_NODISK rises only when this list is empty.
        top = int(sys.argv[sys.argv.index("--floor-top") + 1], 16)
        offenders, tagged = disk_floor(Map("basic", 0, 0x10000), top=top)
        print(f"floor-top ${top:04X}: {len(offenders)} untagged basic name(s) in "
              f"[TXTMAX, ${top:04X}) -- diskless state that must move before the "
              f"ceiling can rise there; {len(tagged)} DISK-/BOOT-ONLY name(s) may stay")
        for n, a in offenders:
            print(f"    {a}  {n}")
        return 0
    if "--check" in sys.argv:
        maps = {c: Map(c, lo, hi) for c in ("basic", "disk")}
        rc, lines = check(maps, load_allow(ALLOW))
        offenders, tagged = disk_floor(Map("basic", 0, 0x10000))
        if offenders:
            rc = 1
            lines.append(f"🔴 DISKLESS FLOOR: {len(offenders)} basic cell(s) in "
                         f"[TXTMAX, TXTMAX_NODISK) -- program RAM on a diskless "
                         f"machine -- without a DISK-ONLY tag: "
                         + ", ".join(f"{n} {a}" for n, a in offenders))
        elif not tagged:
            rc = 1
            lines.append("🔴 DISKLESS FLOOR: the window holds NO tagged cell -- "
                         "vacuous; the disk-only buffers moved or lost their tag")
        else:
            lines.append(f"🟢 diskless floor: {len(tagged)} DISK-ONLY name(s) in "
                         f"[TXTMAX, TXTMAX_NODISK), nothing else.")
        # The document is generated, so it can drift, so it is checked:
        # regenerate into memory and compare (as docs/tier-status.md is), and
        # say which command fixes it.
        try:
            have = open(DOC).read()
        except OSError:
            have = None
        want = write_doc(maps)
        if have != want:
            rc = 1
            lines.append(f"🔴 {DOC} has DRIFTED from its generator "
                         f"({'absent' if have is None else 'differs'}) -- "
                         f"run `make ram-map-doc`.")
        else:
            lines.append(f"🟢 {DOC} matches its generator.")
        for ln in lines:
            print(ln)
        ov = overlays(maps)
        print(f"\n🔑 CROSS-ROM OVERLAYS -- {len(ov)} declared span(s) of "
              f">=64 B host another component's cells. This is DESIGNED, and "
              f"it is what a per-component map cannot show:")
        for oc, on, a, b, guests in ov:
            print(f"  {oc:5} {on} ${a:04X}..${b - 1:04X} hosts "
                  f"{len(guests)} cell(s) of the other map: "
                  + ", ".join(f"{g[2]} ${g[1]:04X}" for g in guests[:6])
                  + (" …" if len(guests) > 6 else ""))
        return rc
    maps = {}
    for c in comps:
        m = Map(c, lo, hi, inc_only=inc_only,
                use_sym="--no-sym" not in sys.argv,
                joint="--no-joint" not in sys.argv)
        maps[c] = m
        report(m)
        if "--widths" in sys.argv:
            print("\n  --widths: every address, its names and its width")
            for a in m.addrs:
                w = m.width.get(a)
                print(f"    ${a:04X}  {str(w) if w else '?':>5}  "
                      f"{'/'.join(m.byaddr[a])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
