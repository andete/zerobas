#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""MS-BASIC's tokeniser called at its fixed address $42B2: the registers it gives back and what it leaves in KBUF.

CLEAN-ROOM: black box: our own program in RAM calls the address and copies the registers and the published KBUF ($F41F).

usage: crunchentry_probe.py --record              the originals, to crunchentry_probe.out; they have to agree
       crunchentry_probe.py --check [MACHINE ...] ours against that; exit 1 on a difference

A line is: 0 or 1 (the text at $C100 or at $F560), the text's number, F, BC, DE, HL, and the first 14 bytes of KBUF.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "crunchentry_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX2_EU"]
TEXTS = ["PRINT 10:GOTO 20", "print a$", "REM abc def", "", "   A=1", "'x", "DATA a b,c", "10 PRINT", "ELSE:?1.5"]
# ld ($C090),sp / ld hl,TEXT / ld de,$1234 / ld bc,$5678 / call $42B2 / ld sp,$C088 / push hl,de,bc,af / KBUF to $C200 / ld sp,($C090) / ret
CODE = "ED7390C0 2100C1 113412 017856 CDB242 3188C0 E5D5C5F5 211FF4 1100C2 016000 EDB0 ED7B90C0 C9".replace(" ", "")
PROGRAM = """10 CLEAR 900,&HBFF0:DEFUSR=&HC000:DIM T$(%d):FOR I=0 TO %d:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT
20 FOR I=1 TO %d:READ T$(I):NEXT
30 FOR W=0 TO 1:FOR I=1 TO %d:B=&HC100:IF W=1 THEN B=&HF560
40 X$=T$(I):IF X$<>"" THEN FOR J=1 TO LEN(X$):POKE B+J-1,ASC(MID$(X$,J)):NEXT
50 POKE B+LEN(X$),0:POKE &HC005,B AND 255:POKE &HC006,((B AND &HFF00)/256) AND 255:A=USR(0)
60 LPRINT W;I;:FOR J=0 TO 7 STEP 2:LPRINT HEX$(PEEK(&HC080+J)+256!*PEEK(&HC081+J));" ";:NEXT
70 FOR J=0 TO 13:LPRINT RIGHT$("0"+HEX$(PEEK(&HC200+J)),2);:NEXT:LPRINT:NEXT:NEXT:LPRINT "end":END
""" % (len(TEXTS), len(CODE) // 2 - 1, len(TEXTS), len(TEXTS))
PROGRAM += "80 DATA " + ",".join(CODE[i:i + 2] for i in range(0, len(CODE), 2)) + "\n"
PROGRAM += "90 DATA " + ",".join(f'"{t}"' for t in TEXTS) + "\n"


def main(argv):
    record = argv[:1] == ["--record"]
    machines = REFS if record else argv[1:] or OURS
    got = {m: a.printer for m, a in basrun.run(PROGRAM, machines).items()}
    first = got[machines[0]]
    assert len(first) == 2 * len(TEXTS) + 1, first
    if record:
        assert all(x == first for x in got.values()), got
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/crunchentry_probe.py --record\n# the same on " + ", ".join(REFS) + "\n")
            f.write("".join(x.strip() + "\n" for x in first))
        return 0
    want = [x for x in open(OUT).read().split("\n") if x and x[0] != "#"]
    bad = 0
    for m, rows in got.items():
        for w, r in zip(want, [x.strip() for x in rows] + ["nothing"] * len(want)):
            if w != r:
                bad += 1
                print(f"{m}\n  originals {w}\n  here      {r}")
    print(f"crunchentry: {len(want) * len(got) - bad} of {len(want) * len(got)} as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
