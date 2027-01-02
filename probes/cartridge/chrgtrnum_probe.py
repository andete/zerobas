#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CHRGTR ($4666) on a number in the text, and the evaluator behind it, on the originals and on ours.

CLEAN-ROOM: a routine of our own in RAM fills CONTXT to CONLO with marks, calls $4666 with HL in front of a text of our own, and then, with the HL
it got, a second published address: CHRGTR again, FRMEVL ($4C64), FRMQNT ($542F) or GETBYT ($521C). It notes the registers and the published cells
after each call. HL is only noted, never read through.

  python3 probes/cartridge/chrgtrnum_probe.py --record     the originals -> evidence/chrgtrnum_probe.out
  python3 probes/cartridge/chrgtrnum_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "chrgtrnum_probe.out")
REFS = ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Sony_HB-F900", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
CHRGTR, FRMEVL, FRMQNT, GETBYT = 0x4666, 0x4C64, 0x542F, 0x521C
NUMBERS = ["0B0700", "0C00C0", "0D3412", "0E6400", "0F05", "11", "1A", "1B", "1C3412", "1D42123400", "1F4212345678901200"]
PLUS1 = "F112"      # +1
ROWS = [(CHRGTR, n + "20292C00") for n in NUMBERS] + [(CHRGTR, "4129"), (CHRGTR, "2020123A"), (CHRGTR, "1200")]
ROWS += [(FRMEVL, n + PLUS1 + "2900") for n in NUMBERS if n not in ("0D3412", "0E6400", "1B")] + [(FRMEVL, "122900")]
ROWS += [(FRMQNT, "0C00C029"), (FRMQNT, "1C3412" + PLUS1 + "2C"), (GETBYT, "0F052C"), (GETBYT, "13" + PLUS1 + "29")]


def program():
    code = ("2130C0 1166F6 010C00 EDB0 2100C2 CD6646 22E0C0 F5 E1 22E2C0 2166F6 11C0C0 010C00 EDB0 2AE0C0 CD0000"
            " 22E4C0 F5 E1 22E6C0 ED53E8C0 3A63F6 32EAC0 21F6F7 11D0C0 010800 EDB0 3E02 3263F6 FB C9").replace(" ", "")
    at = len(code[:code.index("CD0000")]) // 2 + 1
    assert len(code) // 2 <= 0x80
    # the routine at C080 on, the marks at C030
    lines = ["10 CLEAR 900,&HBFFF:DEFINT I-N", f'20 A$="{code[:120]}":B$="{code[120:]}"',
             f'30 FOR I=0 TO 59:POKE &HC130+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT:FOR I=0 TO {len(code) // 2 - 61}:POKE &HC16C+I,VAL("&H"+MID$(B$,2*I+1,2)):NEXT',
             "40 FOR I=0 TO 11:POKE &HC030+I,&H61+I:NEXT:DEFUSR=&HC130",
             f"50 FOR K=1 TO {len(ROWS)}:READ L,H,T$:POKE &HC200,88:FOR I=1 TO LEN(T$) STEP 2:POKE &HC201+I\\2,VAL(\"&H\"+MID$(T$,I,2)):NEXT",
             f"60 POKE &HC{0x130 + at:03X},L:POKE &HC{0x131 + at:03X},H:J=USR(0)",
             '70 LPRINT T$;" A";PEEK(&HC0E3);"F";PEEK(&HC0E2);"HL ";HEX$(PEEK(&HC0E1));" ";HEX$(PEEK(&HC0E0));" cells";:FOR I=0 TO 11:LPRINT PEEK(&HC0C0+I);:NEXT:LPRINT',
             '80 LPRINT "  then ";HEX$(H);HEX$(L);" HL ";HEX$(PEEK(&HC0E5));" ";HEX$(PEEK(&HC0E4));:IF L=&H66 THEN LPRINT " A";PEEK(&HC0E7);"F";PEEK(&HC0E6):GOTO 120',
             '90 IF L=&H1C THEN LPRINT " A";PEEK(&HC0E7);"DE";PEEK(&HC0E8);PEEK(&HC0E9):GOTO 120',
             '100 IF L=&H2F THEN LPRINT " DE";PEEK(&HC0E8);PEEK(&HC0E9):GOTO 120',
             '110 N=PEEK(&HC0EA):LPRINT " type";N;"value";:M=N-1:IF N=2 THEN LPRINT PEEK(&HC0D2);PEEK(&HC0D3) ELSE FOR I=0 TO M:LPRINT PEEK(&HC0D0+I);:NEXT:LPRINT',
             '120 NEXT:LPRINT "THE END":END']
    lines += [f'{300 + i} DATA &H{e & 255:02X},&H{e >> 8:02X},"{t}"' for i, (e, t) in enumerate(ROWS)]
    return "\r\n".join(lines) + "\r\n"


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = basrun.run(program(), machines, {}, 50)
    got = {m: list(got[m].printer) or ["(nothing)"] for m in machines}
    if any(v[-1].strip() != "THE END" for v in got.values()):
        print("no complete answer:", {m: v[-3:] for m, v in got.items()})
        if record:
            return 1
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/chrgtrnum_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(len({tuple(v) for v in got.values()}), "different answers of", len(got))
        return 0
    want = [x.rstrip("\n").split("\n")[1:] for x in open(OUT).read().split("== ")[1:]]
    bad = 0
    for m in machines:
        ok = got[m] in want
        bad += not ok
        if not ok:
            print("BAD", m)
            print("\n".join(f"{a}\n   not {b}" for a, b in zip(got[m], want[0]) if a != b))
    print(f"chrgtrnum: {len(machines) - bad} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
