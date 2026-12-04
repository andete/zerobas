#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-GATEALIAS (2026-12-04, Joost: "this is technically true, but in reality ..."): tools/pick_gates.py's layout_moves
called disk/equates.inc's NEW names CNSDFG / CURLIN a RAM move (-> FULL), yet basic/sysvars.inc already named both
cells with the same values: an alias in another ROM tree moves nothing. An ADDED name the BASE already defines, in a
ROM tree, with the same number is now not a move. Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(REPO, "tools/pick_gates.py")
s = open(P).read()
for old, new in [
    ('''def layout_moves(diff=None, value_of=None):
    """Names whose `equ` line was ADDED or CHANGED in this diff and whose value is
    a RAM address ($8000+) -- a RAM layout move, which runs FULL (Joost
    2026-10-13). A comment-only edit, a constant (`GFX_DFCAP equ 8`) and a removed
    cell are not moves. `diff` / `value_of` are injectable for the selftest."""
''', '''def _equ_num(e):
    """An `equ` value as a number when it is a plain literal ($F3DE, 0F3DEH, 0xF3DE, 62430), else None."""
    e = e.strip()
    try:
        if e.startswith("$"):
            return int(e[1:], 16)
        if e.lower().startswith("0x"):
            return int(e, 16)
        if e[:1].isdigit() and e[-1:] in "hH":
            return int(e[:-1], 16)
        return int(e) if e.isdigit() else None
    except ValueError:
        return None


def base_values(name):
    """The plain-literal values `name` has in BASE's ROM trees (git grep; a set, empty when it is not defined there)."""
    r = subprocess.run(["git", "-C", ROOT, "grep", "-h", "-i", "-E", rf"^\\s*{name}\\s*:?\\s+equ\\s", BASE, "--",
                        *ROM_TREES], capture_output=True, text=True)
    out = set()
    for ln in r.stdout.splitlines():
        m = EQU.match(ln.split(":", 1)[1] if ln.startswith(BASE + ":") else ln)
        if m and m.group(1) == name and _equ_num(m.group(2)) is not None:
            out.add(_equ_num(m.group(2)))
    return out


def layout_moves(diff=None, value_of=None, base_of=None):
    """Names whose `equ` line was ADDED or CHANGED in this diff and whose value is
    a RAM address ($8000+) -- a RAM layout move, which runs FULL (Joost
    2026-10-13). A comment-only edit, a constant (`GFX_DFCAP equ 8`) and a removed
    cell are not moves; nor is an ADDED name the base already defines, in a ROM tree,
    with the same number -- an alias in another tree (D-GATEALIAS, 2026-12-04: the
    disk ROM's CNSDFG / CURLIN, basic/sysvars.inc's for months). `diff` / `value_of` /
    `base_of` are injectable for the selftest."""
'''),
    ('''    cand = sorted(n for n, e in new.items() if old.get(n) != e)
    if not cand:
        return []
''', '''    cand = sorted(n for n, e in new.items() if old.get(n) != e)
    if base_of is None:
        base_of = base_values
    cand = [n for n in cand if n in old or _equ_num(new[n]) is None or _equ_num(new[n]) not in base_of(n)]
    if not cand:
        return []
'''),
    ('''    arm("P15 layout_moves: a changed RAM literal and an ADDED cell are moves; a "
        "constant, a comment-only edit and a REMOVED cell are not",
        layout_moves(_diff, _vals) == ["FSECTOR_BUF", "NEW_CELL"])
''', '''    arm("P15 layout_moves: a changed RAM literal and an ADDED cell are moves; a "
        "constant, a comment-only edit and a REMOVED cell are not",
        layout_moves(_diff, _vals, lambda n: set()) == ["FSECTOR_BUF", "NEW_CELL"])
    _adiff = ("--- a/disk/equates.inc\\n+++ b/disk/equates.inc\\n"
              "+CNSDFG          equ     $F3DE   ; alias\\n+NEW_CELL        equ     $EB46   ; new\\n"
              "+MOVED          equ     $EB48   ; base has $EB40\\n")
    _abase = {"CNSDFG": {0xF3DE}, "MOVED": {0xEB40}}
    arm("P15b layout_moves: an ADDED name the base defines with the SAME number elsewhere is an alias, no move; a "
        "different number or a name new to the base still is",
        layout_moves(_adiff, {"CNSDFG": 0xF3DE, "NEW_CELL": 0xEB46, "MOVED": 0xEB48}.get,
                     lambda n: _abase.get(n, set())) == ["MOVED", "NEW_CELL"])
'''),
]:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:80]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print("edited tools/pick_gates.py")
