#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which statements turn a line number in the program into an address, and what turns it back.

CLEAN-ROOM: a typed BASIC program reads its own text with PEEK.

    python3 -u probes/basic/lineptr2_probe.py [MACHINE ...]

Each row: the line references of the program, in order: `n20` a number, `@10+` the address of the byte before
line 20 (written as the line it ends), `?` anything else.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "probes", "lib"))
import omsx_repl  # noqa: E402

E = "90 END"
J = ["10 GOTO20", "20 GOSUB40", "30 END", "40 RETURN"]
CASES = {   # name: (program, what is typed after it)
    # which statements
    "GOTO, GOSUB": (J, ["RUN"]), "GOTO back": (["10 GOTO30", "20 END", "30 GOTO20"], ["RUN"]),
    "GOTO spaces": (["10 GOTO  20", "20 END"], ["RUN"]), "GO TO": (["10 GO TO 20", "20 END"], ["RUN"]),
    "THEN n": (["10 IF1THEN20", "20 END"], ["RUN"]), "THEN GOTO": (["10 IF1THENGOTO20", "20 END"], ["RUN"]),
    "IF GOTO": (["10 IF1GOTO20", "20 END"], ["RUN"]), "ELSE n": (["10 IF0THEN90ELSE20", "20 END", E], ["RUN"]),
    "IF false": (["10 IF0THEN90", "20 END", E], ["RUN"]), "ON GOTO 2nd": (["10 ON2GOTO20,30,90", "20 END", "30 END", E], ["RUN"]),
    "ON GOTO none": (["10 ON4GOTO20,30", "20 END", "30 END"], ["RUN"]),
    "ON GOSUB": (["10 ON2GOSUB20,30:END", "20 RETURN", "30 RETURN"], ["RUN"]),
    "RESTORE": (["10 RESTORE20:READA", "20 DATA1"], ["RUN"]), "RETURN n": (["10 GOSUB30", "20 END", "30 RETURN20"], ["RUN"]),
    "RESUME n": (["10 ONERRORGOTO30:ERROR5", "20 END", "30 RESUME20"], ["RUN"]),
    "ON ERROR": (["10 ONERRORGOTO20", "20 END"], ["RUN"]), "ON ERROR 0": (["10 ONERRORGOTO0", "20 END"], ["RUN"]),
    "ON STOP": (["10 ONSTOPGOSUB20", "20 END"], ["RUN"]), "ON KEY": (["10 ONKEYGOSUB20,30", "20 END", "30 END"], ["RUN"]),
    "ON INTERVAL": (["10 ONINTERVAL=9GOSUB20", "20 END"], ["RUN"]),
    "RUN n": (["10 IFPEEK(&HE000)=7THEN20", "15 POKE&HE000,7:RUN20", "20 POKE&HE000,0:END"], ["POKE&HE000,0", "RUN"]),
    "ERL=n": (["10 IFERL=20THEN90", "20 END", E], ["RUN"]), "LIST n": (["10 LIST20", "20 END"], ["RUN"]),
    "no such line": (["10 GOTO25", "20 END"], ["RUN"]), "in REM, DATA": (["10 REM GOTO20", "15 DATA GOTO20", "20 END"], ["RUN"]),
    "TRON": (["10 GOTO20", "20 END"], ["TRON", "RUN", "TROFF"]),
    # what turns it back, or not
    "typed GOTO": (J, ["GOTO10"]), "twice RUN": (J, ["RUN", "RUN"]), "a line gone": (J, ["RUN", "35 REM", "RUN", "35"]),
    "no such line gone": (J, ["RUN", "36"]), "DELETE": (J + ["50 REM"], ["RUN", "DELETE50"]), "RENUM": (J, ["RUN", "RENUM"]),
    "RENUM 100": (J, ["RUN", "RENUM100"]), "STOP": (["10 GOTO20", "20 STOP", "30 END"], ["RUN"]),
    "STOP, CONT": (["10 GOTO20", "20 STOP", "30 END"], ["RUN", "CONT"]), "error": (["10 GOTO20", "20 ERROR5"], ["RUN"]),
    "DEFINT, DIM": (J, ["RUN", "DIMA(5):DEFINTZ"]), "LIST 10": (J, ["RUN", "LIST10"]), "LLIST": (J, ["RUN", "LIST-20"]),
    "typed error": (J, ["RUN", "ERROR5"]), "SAVE to CAS": (J, ["RUN", 'SAVE"GRP:"']), "NEW, no": (J, ["RUN", "CLEAR200"]),
}


def refs(b):
    """bytes from TXTTAB -> the references in order, an address named by the line it is the end of"""
    lines, at, out = [], 0, []
    while at + 4 <= len(b) and b[at] | b[at + 1]:
        nx = (b[at] | b[at + 1] << 8) - 0x8001
        lines.append((at, nx, b[at + 2] | b[at + 3] << 8))
        if nx <= at:
            break
        at = nx
    before = {0x8000 + a: n for a, _, n in lines}
    for a, nx, _ in lines:
        i = a + 4
        while i < nx - 1:
            if b[i] in (0x0D, 0x0E):
                v = b[i + 1] | b[i + 2] << 8
                out.append(f"n{v}" if b[i] == 0x0E else f"@{before.get(v, '?%04X' % v)}")
                i += 2
            elif b[i] in (0x0B, 0x0C, 0x1C):
                i += 2
            elif b[i] == 0x0F:
                i += 1
            i += 1
    return " ".join(out)


def main():
    look = ["CLS", "FORI=32769TOPEEK(&HF6C2)+256*PEEK(&HF6C3)-1:?HEX$(PEEK(I));" + '".";:NEXT']
    for m in sys.argv[1:] or ["Philips_VG_8020"]:
        got = omsx_repl.run_cases(m, [("direct", p + e + look) for p, e in CASES.values()], batch=False, run_gap=6.0)
        for name, r in zip(CASES, got):
            text = re.sub(r"\s+", "", (r or "").split("EXT")[-1].split("Ok")[0])
            b = [int(x, 16) for x in text.split(".") if re.fullmatch(r"[0-9A-F]{1,2}", x)]
            try:
                got_refs = refs(b)
            except IndexError:
                got_refs = ""
            print(f"{m}\t{name}\t{got_refs or 'no reading ' + repr(' '.join((r or '').split())[-230:])}")


if __name__ == "__main__":
    main()
