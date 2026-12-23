# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Lines over a drawing in SCREEN 2 (gate: hrun-acceptance): LINE, its box, its filled box and DRAW leave the
same pattern and colour bytes as the VG-8020's, over bytes that already hold something.

CLEAN-ROOM: typed BASIC fills video memory with VPOKE, draws, and reads it back with VPEEK.

A run that changes several dots of one byte can end in different bytes for the same picture (a dot may be
drawn as foreground or as background), so the picture alone would not show a wrong rule. Every row is a
random pattern and colour in two neighbouring bytes and one drawing over them; both bytes and both colours
are compared. The rows come from a fixed seed. The slope kinds draw across a field of 16 x 16 dots and compare
all of it: a line goes from its upper end to its lower one, and at equal height from the second point.

    python3 -u probes/basic/basic_probe_hrun.py [kind ...]

Exit 0: all agree. 1: a row differs. 2: the VG-8020 gave no reading.
"""
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402

KINDS = {
    "line": "LINE(A,Y)-(B,Y),C",
    "back": "LINE(B,Y)-(A,Y),C",
    "fill": "LINE(A,Y)-(B,Y),C,BF",
    "box": "LINE(A,Y)-(B,Y+1),C,B",
    "fill2": "LINE(B,Y+1)-(A,Y),C,BF",
}
SLOPES = {
    "slope": "LINE(A,B)-(C,D),E",
    "slope2": "LINE(C,D)-(A,B),E",
    "frame": "LINE(A,B)-(C,D),E,B",
    "draw": 'DRAW"C=E;BM=A;,=B;M=C;,=D;"',
}
MACHINES = ("Philips_VG_8020", "zerobas_MSX1_EU")
ROWS = 32


def rows(kind):
    """x1, x2, colour, then pattern and colour byte of the cells at x = 32 and x = 40."""
    rnd = random.Random(kind)
    out = []
    for _ in range(ROWS):
        a = rnd.randrange(32, 48)
        b = rnd.randrange(a, 48)
        cells = []
        for _ in range(2):
            first = max(0, a - 32) % 8
            pattern = rnd.choice((0, 255, 255 ^ (128 >> first), 255 >> rnd.randrange(8), rnd.randrange(256)))
            cells += [pattern, rnd.choice((0xF1, 0x21, 0x24, 0x72, 0x20, 0x47))]
        out.append((a, b, rnd.choice((1, 2, 4, 7)), *cells))
    return out


def program(kind):
    lines = ["NEW", "10 DEFINTA-Z:CLEAR900:DIMR(127):SCREEN2", f"20 FORI=0TO{ROWS - 1}:READA,B,C,P,Q,S,T",
             "30 Y=(I AND 3)*2+(I\\4)*8:V=(Y\\8)*256+(Y AND 7)+32",
             "40 VPOKEV,P:VPOKEV+8192,Q:VPOKEV+8,S:VPOKEV+8200,T", "50 " + KINDS[kind],
             "60 R(I*4)=VPEEK(V):R(I*4+1)=VPEEK(V+8192):R(I*4+2)=VPEEK(V+8):R(I*4+3)=VPEEK(V+8200)",
             "70 NEXT:SCREEN0:WIDTH40:PRINT\"[\";:FORI=0TO127:PRINTRIGHT$(\"0\"+HEX$(R(I)),2);:NEXT:PRINT\"]\""]
    data = rows(kind)
    lines += [f"{100 + i} DATA " + ",".join(str(v) for r in data[i:i + 4] for v in r) for i in range(0, ROWS, 4)]
    return [*lines, "RUN"]


def slopes(kind):
    rnd = random.Random("slopes")
    return [(rnd.randrange(32, 48), rnd.randrange(16), rnd.randrange(32, 48), rnd.randrange(16), rnd.choice((1, 2, 4, 7)),
             rnd.choice((0, 255, 0xF7, 0xEF, 0x7F, 0xFE)), rnd.choice((0xF1, 0x21, 0x24, 0x72))) for _ in range(12)]


def slope_programs(kind):
    out, data = [], slopes(kind)
    cells = "W=(V\\8)*256+(V AND 7)+32"
    for n in range(0, 12, 4):
        out.append(["NEW", "10 DEFINTA-Z:CLEAR2000:DIMR$(3):SCREEN2", "20 FORI=0TO3:READA,B,C,D,E,P,Q",
                    f"25 FORV=0TO15:{cells}:VPOKEW,P:VPOKEW+8192,Q:VPOKEW+8,P:VPOKEW+8200,Q:NEXT", "30 " + SLOPES[kind],
                    f"40 FORV=0TO15:{cells}:R$(I)=R$(I)+CHR$(VPEEK(W))+CHR$(VPEEK(W+8192))+CHR$(VPEEK(W+8))+CHR$(VPEEK(W+8200))",
                    "45 NEXT:NEXT:SCREEN0:WIDTH40:PRINT\"[\";:FORI=0TO3:FORJ=1TO64",
                    "50 PRINTRIGHT$(\"0\"+HEX$(ASC(MID$(R$(I),J,1))),2);:NEXT:NEXT:PRINT\"]\"",
                    *(f"{100 + i} DATA " + ",".join(map(str, r)) for i, r in enumerate(data[n:n + 4])), "RUN"])
    return out


def run_slopes(machine, kinds):
    progs = [("direct", p) for k in kinds for p in slope_programs(k)]
    out = omsx_repl.run_cases(machine, progs, batch=False, run_gap=20.0)
    found = [re.search(r"\[([0-9A-F]{512})\]", (r or "").replace("\n", "").replace(" ", "")) for r in out]
    got = [re.findall("." * 128, f[1]) if f else None for f in found]
    return [None if None in got[i:i + 3] else sum(got[i:i + 3], []) for i in range(0, len(got), 3)]


def run(machine, kinds):
    out = omsx_repl.run_cases(machine, [("direct", program(k)) for k in kinds], batch=False, run_gap=14.0)
    found = [re.search(r"\[([0-9A-F]{%d})\]" % (ROWS * 8), (r or "").replace("\n", "").replace(" ", "")) for r in out]
    return [re.findall("." * 8, f[1]) if f else None for f in found]


def main():
    asked = sys.argv[1:] or [*KINDS, *SLOPES]
    kinds, sloped = [k for k in asked if k in KINDS], [k for k in asked if k in SLOPES]
    halves = [sloped[::2], sloped[1::2]]
    with ThreadPoolExecutor(3) as pool:
        flat = [pool.submit(run, m, kinds) for m in MACHINES if kinds]
        steep = [[pool.submit(run_slopes, m, h) if h else None for h in halves] for m in MACHINES]
        ref, ours = [f.result() for f in flat] or [[], []]
        got = [dict(pair for h, f in zip(halves, side) if f for pair in zip(h, f.result())) for side in steep]
    bad = blind = 0
    for kind, vg, zb in [*zip(kinds, ref, ours), *((k, got[0][k], got[1][k]) for k in sloped)]:
        if vg is None:
            print(f"{kind:6s} NO-REFERENCE")
            blind += 1
            continue
        table = rows(kind) if kind in KINDS else slopes(kind)
        wrong = [i for i in range(len(vg)) if zb is None or vg[i] != zb[i]]
        print(f"{kind:6s} {len(vg) - len(wrong)}/{len(vg)} rows agree")
        for i in wrong[:6]:
            print(f"       row {table[i]}: VG-8020 {vg[i]}, zerobas {zb[i] if zb else None}")
        bad += len(wrong)
    print("PASS" if not bad and not blind else "FAIL")
    return 2 if blind else 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
