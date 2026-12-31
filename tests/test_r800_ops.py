# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""No source uses an undocumented Z80 instruction that the turbo R's R800 does not have.

These are SLL, OUT (C),0, and SET, RES and the shifts on (IX+n) or (IY+n) that also put the result in a register; looked for by name and
as data (`db $CB,$30` and so on). The halves of IX and IY and IN F,(C) exist on the R800 and may be used.
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = ("basic", "cbios/src", "disk", "disk2")
NAMES = re.compile(r"^(\w+:)?\s*(sll|sli|sl1)\b|^(\w+:)?\s*out\s+\(c\)\s*,\s*(0|f)\s*$"
                   r"|^(\w+:)?\s*((set|res)\s+[^,]+,|(rlc|rrc|rl|rr|sla|sra|srl)\s+)\s*\(i[xy][^)]*\)\s*,", re.I)
DATA = re.compile(r"^(\w+:)?\s*(?:db|defb)\s+(.*)$", re.I)


def number(word):
    m = re.fullmatch(r"\$([0-9a-f]+)|0x([0-9a-f]+)|([0-9][0-9a-f]*)h|(\d+)", word.strip(), re.I)
    if not m:
        return None
    return int(m[4]) if m[4] else int(m[1] or m[2] or m[3], 16)


def lacks(code):
    """Why this line cannot run on an R800, or nothing."""
    if NAMES.search(code):
        return "by name"
    m = DATA.match(code)
    if m:
        v = [number(w) for w in m[2].split(",")]
        if v[:2] == [0xED, 0x71] or len(v) == 2 and v[0] == 0xCB and v[1] is not None and 0x30 <= v[1] < 0x38:
            return "as data"
        if len(v) == 4 and v[0] in (0xDD, 0xFD) and v[1] == 0xCB and v[3] is not None and (v[3] & 7 != 6 and not 0x40 <= v[3] < 0x80 or 0x30 <= v[3] < 0x38):
            return "as data"
    return None


def run():
    fails = 0
    for line in ("sll a", "lab: sll (hl)", " out (c),0", " set 1,(ix+3),b", " rlc (iy-1),c", " db $ED,$71", " db $CB,$37", " db 0DDh,0CBh,2,0C0h"):
        if not lacks(line):
            fails += 1
            print("FAIL  not seen:", line)
    for line in (" sla a", " out (c),a", " set 1,(ix+3)", " ld iyh,a", " db $ED,$70", " db $DD,$CB,2,$C6", " db $CB", ' db "OUT (C),0"'):
        if lacks(line):
            fails += 1
            print("FAIL  taken for one:", line)
    count = 0
    for top in SOURCES:
        for folder, _, names in os.walk(os.path.join(ROOT, top)):
            for name in names:
                if name.endswith((".asm", ".inc")):
                    count += 1
                    with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                        for n, line in enumerate(f, 1):
                            why = lacks(line.split(";")[0].rstrip())
                            if why:
                                fails += 1
                                print(f"FAIL  {os.path.relpath(os.path.join(folder, name), ROOT)}:{n}: {why}: {line.strip()}")
    print(f"{count} source files, {fails} wrong")
    return fails or not count


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
