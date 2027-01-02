#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""SAVSTK ($F6B1), the place of the newest FOR or GOSUB, is set again at the start of every statement: on the originals and on ours.

CLEAN-ROOM: a BASIC program of ours. A routine of our own in RAM, called by USR, makes the published cell 40 less, as a compiler for BASIC
does that runs in the middle of a program; then RETURN, NEXT, an event's subroutine and FRE(0) are tried. A handler of our own at the published
hook H.NEWS ($FF3E) copies the cell, which shows that it is still the changed one there.

  python3 probes/cartridge/savstk_probe.py --record     the originals -> evidence/savstk_probe.out
  python3 probes/cartridge/savstk_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "savstk_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP_DISK"]
PROGRAM = """10 A$="2AB1F611D8FF1922B1F63E013220C1C9":FOR I=0 TO 15:POKE &HC000+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT
15 A$="F53A20C1B7280CE52AB1F62210C1E1AF3220C1F1C9":FOR I=0 TO 20:POKE &HC040+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT
20 DEFUSR=&HC000:DEF FNS=PEEK(&HF6B1)+256*PEEK(&HF6B2):S0=FNS:F0=0
25 ON ERROR GOTO 200
30 GOSUB 100:LPRINT "BACK"
40 FOR J=1 TO 2:X=USR(0):NEXT:LPRINT "FOR";J
50 X=USR(0):A=PEEK(&HF6B1)+256*PEEK(&HF6B2):LPRINT "AFTER";A-S0
60 GOSUB 150:LPRINT "BACK2"
70 X=USR(0):F=FRE(0):X=0:LPRINT "FRE";F-FRE(0)
72 POKE &HFF3F,&H40:POKE &HFF40,&HC0:POKE &HFF3E,&HC3:X=USR(0):X=1:POKE &HFF3E,&HC9
74 A=PEEK(&HC110)+256*PEEK(&HC111):LPRINT "H.NEWS";A-S0
76 N=0:ON INTERVAL=3 GOSUB 170:INTERVAL ON:GOSUB 160:INTERVAL OFF:LPRINT "EVENTS"
80 LPRINT "THE END":END
100 A=PEEK(&HF6B1)+256*PEEK(&HF6B2):LPRINT "IN";A-S0
110 X=USR(0)
120 A=PEEK(&HF6B1)+256*PEEK(&HF6B2):LPRINT "NOW";A-S0
130 RETURN
150 X=USR(0):RETURN
160 X=USR(0):IF N<20 THEN 160 ELSE RETURN
170 N=N+1:RETURN
200 LPRINT "ERR";ERR;ERL:IF ERL=130 THEN RESUME 40 ELSE IF ERL=40 THEN RESUME 50 ELSE IF ERL=150 THEN RESUME 70 ELSE IF ERL=160 OR ERL=170 THEN RESUME 80 ELSE RESUME NEXT
""".replace("\n", "\r\n")


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = basrun.run(PROGRAM, machines, {}, 60)
    got = {m: list(got[m].printer) or ["(nothing)"] for m in machines}
    if record:
        short = {m: v[-3:] for m, v in got.items() if v[-1].strip() != "THE END"}
        if short:
            print("no complete answer:", short)
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/savstk_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(len({tuple(v) for v in got.values()}), "different answers of", len(got))
        return 0
    want = [x.rstrip("\n").split("\n")[1:] for x in open(OUT).read().split("== ")[1:]]
    bad = 0
    for m in machines:
        if got[m] not in want:
            bad += 1
            print("BAD", m, " | ".join(got[m]), "\n  not", " | ".join(want[0]))
    print(f"savstk: {len(machines) - bad} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
