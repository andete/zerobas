#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What CLS, KEY ON, KEY OFF, KEY LIST, KEY n,"text" and BEEP do on MSX2 and up, in every screen: the error, the cells and the bytes of VRAM they change.

The seventh key is set first where KEY LIST prints it: its default text is not the same on every machine.

CLEAN-ROOM: black box, the way probes/basic/vdpstmt2_probe.py does it (that file has the code; this one has the lines).

usage: keystmt2_probe.py [--only TEXT] [MACHINE ...]
       keystmt2_probe.py --check MACHINE     that machine against the reference answers in keystmt2_probe.out; exit 1 on a difference
"""
import re

import vdpstmt2_probe as V

DRAWN = {1: 'PRINT"ABC"', 2: "PSET(20,20),7:PSET(200,190),9", 3: "PSET(20,20),7:PSET(200,190),9", 4: "PSET(20,20),7:PSET(200,190),9", 5: "PSET(9,9)", 6: "PSET(9,9)", 7: "PSET(9,9)", 8: "PSET(9,9)"}
M = ['PRINT"ABC"', 'WIDTH 80:PRINT"ABC"', 'WIDTH 41:PRINT"ABC"', 'WIDTH 20:PRINT"ABC"'] + [f"SCREEN {m}:{'WIDTH 29:' if m == 1 else ''}{d}" for m, d in DRAWN.items()] + ['SCREEN 1:WIDTH 32:PRINT"ABC"', 'SCREEN 1:WIDTH 9:PRINT"ABC"']
T = [f"{m}|{s}" for m in M for s in ("CLS", "KEY ON", "KEY OFF", "KEY ON:CLS", "KEY ON:KEY OFF", "BEEP", "KEY 7,CHR$(1)+CHR$(66)+CHR$(9):KEY LIST", "KEY ON:PRINT:PRINT")]
T += [f"KEY ON:{m}|KEY OFF" for m in ("SCREEN 1:WIDTH 29", "SCREEN 2", "SCREEN 5", "SCREEN 5:SCREEN 0", "WIDTH 80", "WIDTH 20", "SCREEN 2:SCREEN 1:WIDTH 29", "SCREEN 5:KEY OFF:SCREEN 0:KEY ON")]
T += [f"{m}|{s}" for m in ("", "WIDTH 80", "SCREEN 1:WIDTH 29", "SCREEN 5") for s in ('KEY ON:KEY 1,"ABCDEFGHIJKLMNOPQ"', 'KEY ON:KEY 10,""', 'KEY ON:KEY 2,CHR$(1)+CHR$(65)+CHR$(13)+CHR$(9)+"X"', 'KEY 3,"QQ"')]
T += [f"SCREEN {m}|COLOR 3,7,2:CLS" for m in range(9)] + [f"SCREEN {m}:SET PAGE 0,1|CLS" for m in (5, 6, 7, 8)] + [f"SCREEN {m}:SET PAGE 1,0|CLS" for m in (5, 7)]
T += [f"{m}|{s}" for m in ("", "SCREEN 5:PSET(9,9)") for s in ("CLS 1", "CLSX", "CLS=1", "CLS,", "BEEP 1", "BEEPX", "KEY", "KEY X", "KEY ONX", "KEY ON,", "KEY ON 1", "KEY OFF 1", "KEY 7,\"A\":KEY LISTX", "KEY 7,\"A\":KEY LIST 1", "KEY 0,\"A\"", "KEY 11,\"A\"", "KEY 1", "KEY 1,", "KEY 1,5", "KEY \"A\",\"B\"", "KEY 1,\"A\"X", "KEY 256,\"A\"", "KEY 1.9,\"A\"", "KEY -1,\"A\"")]
V.NAME = "keystmt2_probe"; V.SHOW = 12; V.SUM = True; V.PRE = "SCREEN 0:"; V.POST = ":FOR I=0TO 300:NEXT"; V.TESTS = T; V.LEFT = {}; V.WIPE = True; V.GAP = 7
V.SETUP = re.compile(r"(?:([^|]*)\|)?(.*)"); V.FILL = (0, 5, 100, 211)
V.CELLS = [*V.CELLS, ("CRT", 0xF3B1, 2), ("CSR", 0xF3DC, 3), ("FNK", 0xF87F, 48)]

if __name__ == "__main__":
    assert len(set(T)) == len(T), [t for t in T if T.count(t) > 1]
    V.main()
