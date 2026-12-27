#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: types BASIC programs and reads the text screen; no ROM byte is read, no code is traced.
r"""modes_probe -- what each screen mode is: the last dot, the colours, the tables in video memory, the pages; and
three things about SCREEN 1 to 3 (POINT in SCREEN 1, PRINT in a graphics mode, a CIRCLE and the names in SCREEN 3).

  python3 evidence/modes_probe.py [MACHINE...]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_repl  # noqa: E402

MSX1 = ["Philips_VG_8020", "Canon_V-20_JP", "zerobas_MSX1_EU"]
MSX2 = ["Sony_HB-F700P", "Philips_NMS_8250", "zerobas_MSX2_EU"]
YJK = ["Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]


def dots(m, c):
    """The last dot, one past it on each side, the colour read back, the drawing colour one too high."""
    return [f"M={m}:C={c}:ON ERROR GOTO 90", "SCREEN M:X=255:IF M=6 OR M=7 THEN X=511", "Y=191:IF M>4 THEN Y=211",
            "PSET(X,Y),C:A=POINT(X,Y):B=POINT(X+1,Y):D=POINT(X,Y+1):E=POINT(0,0)", "F=0:PSET(0,0),C+1:F=POINT(0,0)",
            "SCREEN 0:PRINT M;X;Y;A;B;D;E;F:END", "REM", "REM", "F=-ERR:RESUME NEXT"]


def base(m):
    return [f"CLS:M={m}:ON ERROR GOTO 50", "FOR I=0 TO 4:B(I)=BASE(M*5+I):NEXT", "PRINT M;B(0);B(1);B(2);B(3);B(4):END", "REM",
            "PRINT M;-ERR:RESUME 60", "END"]


def pages(m):
    return [f"M={m}:ON ERROR GOTO 60", "SCREEN M:P=-1", "FOR I=0 TO 4:SET PAGE ,I:P=I:NEXT", "SCREEN 0:PRINT M;P;0:END", "REM",
            "E=ERR:RESUME 70", "SCREEN 0:PRINT M;P;E"]


OLD = [
    ("POINT in SCREEN 1", ["SCREEN 1:A=POINT(0,0):B=POINT(9,9):C=POINT(-1,0):SCREEN 0:PRINT A;B;C"]),
    # changed bytes in the names and in the picture, in the row of the cursor and the one above it; then the cursor
    ("PRINT in SCREEN 2", ["SCREEN 2:PRINT \"AB\":X=PEEK(&HF3DD):Y=PEEK(&HF3DC):R=(Y-2)*32", "S=0:FOR I=R TO R+63:S=S-(VPEEK(6144+I)<>(I AND 255)):NEXT",
                           "T=0:FOR I=R*8 TO R*8+31:T=T+VPEEK(I)+VPEEK(I+256):NEXT", "SCREEN 0:PRINT S;T;X;Y"]),
    ("PRINT in SCREEN 3", ["SCREEN 3:PRINT \"AB\":X=PEEK(&HF3DD):Y=PEEK(&HF3DC):R=(Y-2)*32", "S=0:FOR I=R TO R+63:S=S-(VPEEK(2048+I)<>(I AND 31)+(I\\128)*32):NEXT",
                           "T=0:FOR I=0 TO 63:T=T-(VPEEK(I)<>VPEEK(1535)):NEXT", "SCREEN 0:PRINT S;T;X;Y"]),
    ("the names in SCREEN 3", ["SCREEN 3:B=BASE(15):S=0:T=0", "FOR Y=0 TO 23:FOR X=0 TO 31 STEP 31", "S=S-(VPEEK(B+Y*32+X)=X+(Y\\4)*32):NEXT:NEXT",
                               "SCREEN 0:PRINT S"]),
    ("CIRCLE in SCREEN 3", ["SCREEN 3:CIRCLE(40,40),20,15:DIM A$(6)", "FOR Y=0 TO 6:FOR X=0 TO 6", "A$(Y)=A$(Y)+CHR$(46+(POINT(X*4+16,Y*4+16)=15)*11)",
                            "NEXT:NEXT:SCREEN 0:FOR Y=0 TO 6:PRINT A$(Y):NEXT"]),
]


def cases(machine):
    if machine in MSX1:
        return OLD
    ms = [4, 5, 6, 7, 8] + ([10, 11, 12] if machine in YJK else [])
    top = {6: 3, 8: 255, 11: 255, 12: 255}
    return ([(f"dots {m}", dots(m, top.get(m, 15))) for m in ms] + [(f"BASE {m}", base(m)) for m in ms]
            + [(f"pages {m}", pages(m)) for m in ms]
            + [(f"BASE({n})", ["CLS:ON ERROR GOTO 30", f"PRINT BASE({n}):END", "PRINT -ERR:RESUME 40", "END"]) for n in (44, 45, 49, 50, 64, 65)])


def run(machine):
    c = cases(machine)
    out = omsx_repl.run_cases(machine, [("stored", lines) for _, lines in c], batch=False)
    return [f"{machine:20s} {name:22s} " + " / ".join(x.strip() for x in str(o).splitlines() if x.strip()).split("DDDD")[0] for (name, _), o in zip(c, out)]


def main():
    machines = sys.argv[1:] or MSX1 + MSX2 + YJK
    print("# command: python3 evidence/modes_probe.py")
    with ThreadPoolExecutor(4) as ex:
        for rows in ex.map(run, machines):
            print("\n".join(rows), flush=True)


if __name__ == "__main__":
    main()
