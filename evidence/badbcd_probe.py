#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""badbcd_probe.py -- a product with a number whose digits are not all 0 to 9, poked into a variable (D-FPMULBCD).

    python3 evidence/badbcd_probe.py > evidence/badbcd_probe.out

Eight bytes are poked into a double; its products are printed with their eight bytes. CLEAN-ROOM: BASIC lines go in, the screen is read.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part

MACHINES = ["Philips_VG_8020", "zerobas_MSX1_EU"]
NUMBERS = ["410F000000000000", "41F1000000000000", "4112A00000000000", "419999999999999A", "41FFFFFFFFFFFFFF", "41100000000000AB"]
BY = ["3", "9.99", "1.2345678901234#", "A"]
CASES = [["10 DEFDBL A,X:DEFINT I:A=1:X=1:I=0:V=VARPTR(A):FOR I=0 TO 7",
          f'20 POKE V+I,VAL("&H"+MID$("{n}",I*2+1,2)):NEXT', f"30 X=A*{b}",
          '40 FOR I=0 TO 7:PRINT RIGHT$("0"+HEX$(PEEK(VARPTR(X)+I)),2);:NEXT:PRINT', "RUN"] for n in NUMBERS for b in BY]

if __name__ == "__main__":
    print("# command: python3 evidence/badbcd_probe.py")
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        a, b = ex.map(part, [(m, CASES) for m in MACHINES])
    for i, (x, y) in enumerate(zip(a, b)):
        print("same" if x == y else "DIFF", NUMBERS[i // len(BY)], "*", f"{BY[i % len(BY)]:17}", x, "|", y)
