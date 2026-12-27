#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""freemem_probe.py -- free memory, the pointers around it, and how far a program can fill it, on several machines.

    python3 evidence/freemem_probe.py MACHINE...

CLEAN-ROOM: typed lines go in, the text on the screen is read back; the PEEKs are of published work-area cells.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402
PTR = 'PRINT FRE(0);FRE("");:FOR I=1 TO 4:READ A:PRINT " ";HEX$(PEEK(A)+256*PEEK(A+1));:NEXT:PRINT\r'.rstrip()
DATA = "20 DATA &HFC4A,&HF672,&HF674,&HF676"
CASES = {
    "at the start: FRE(0), FRE(\"\")": ['PRINT FRE(0);FRE("")'],
    "HIMEM MEMSIZ STKTOP TXTTAB": [DATA, "10 " + PTR, "RUN"],
    "the same after MAXFILES=3": [DATA, "10 " + PTR, "MAXFILES=3", "RUN"],
    "the same after CLEAR 1000,&HD000": [DATA, "10 " + PTR, "CLEAR 1000,&HD000", "RUN"],
    "GOSUBs until Out of memory": ["CLEAR 200,&H9000", "10 N=N+1:GOSUB 10", "RUN", "PRINT N"],
    "the longest DIM A%(N) of 200 bytes and more: FRE(0) - 2N": ["CLEAR 200,&H9000", "10 DEFINT N:ON ERROR GOTO 40:N=(FRE(0)-200)/2", "20 DIM A%(N)", "30 ERASE A%:N=N+1:GOTO 20", "40 PRINT FRE(0)-N-N;ERL:END", "RUN"],
    "bytes in a FN call": ["10 DEF FNA(X)=FRE(0)", "20 A=0:A=FRE(0):PRINT A-FNA(0)", "RUN"],
    "bytes for a FOR, a GOSUB": ["10 A=0:B=0:I=0:A=FRE(0):FOR I=1 TO 2:B=FRE(0):PRINT A-B", "20 A=FRE(0):GOSUB 30", "30 B=FRE(0):PRINT A-B:END", "RUN"],
    "ERROR 60": ["ERROR 60"], "ERROR 64": ["ERROR 64"],
}


def main():
    ms = sys.argv[1:]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda m: part((m, list(CASES.values()))), ms))
    print("# command: python3 evidence/freemem_probe.py " + " ".join(ms))
    for i, n in enumerate(CASES):
        print("## " + n)
        for m, r in zip(ms, res):
            print(f"{m:24s} {r[i]}")


if __name__ == "__main__":
    main()
