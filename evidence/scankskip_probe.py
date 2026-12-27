#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""scankskip_probe.py -- SCANR ending in its skip, and SCANL with nothing to paint, called from BASIC in SCREEN 2 (D-SCANKSKIP).

    python3 evidence/scankskip_probe.py > evidence/scankskip_probe.out

A line per case and machine: HL, DE, CLOC, CMASK afterwards, the run length kept for SCANL (FILNAM+1), and the colour byte of the
first cell. CLEAN-ROOM: published BIOS entries and work-area cells, called by our own code; no ROM byte is read.
"""
import concurrent.futures, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_repl  # noqa: E402

CODE = "2A00D122 2AF93A02 D1322CF9 ED5B04D1 ED4B06D1 CD2C01 2208D1 ED530AD1 2A2AF9 220CD1 3A2CF9 320ED1 2A67F8 2210D1 C9".replace(" ", "")
#        name                                     entry  CLOC mask  DE   B  border
CASES = [("SCANR, all border, 3 to skip, K was 7", 0x2C, 0, 128, 3, 1, 4),
         ("SCANR, border to the row's end, K was 7", 0x2C, 248, 128, 300, 1, 4),
         ("SCANL at X 0, K 0, border 9, colour 6", 0x2F, 0, 128, 0, 0, 9)]
MACHINES = ["Philips_VG_8020", "Philips_NMS_8250", "zerobas_MSX1_EU", "zerobas_MSX2_EU"]


def run(m):
    # run_cases numbers the lines itself, 10 apart
    prog = ["DEFINT A-Z:DIM R(3,11):COLOR 15,4,4:SCREEN 2",
            'READ A$:FOR I=0 TO LEN(A$)/2-1:POKE &HD000+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT:DEFUSR=&HD000',
            "FOR C=0 TO 2:READ E,L,K,D,B,S:POKE &HD015,E:POKE &HD100,L:POKE &HD101,0:POKE &HD102,K",
            "POKE &HD104,D AND 255:POKE &HD105,D\\256:POKE &HD106,0:POKE &HD107,B:POKE &HFCB2,S:POKE &HF3F2,6",
            "POKE &HF867,-7*(C<2):POKE &HF868,0:X=USR(0)",
            "FOR I=0 TO 9:R(C,I)=PEEK(&HD108+I):NEXT:R(C,10)=VPEEK(8192):NEXT:SCREEN 0:WIDTH 37",
            'FOR C=0 TO 2:FOR I=0 TO 10:PRINT HEX$(R(C,I));",";:NEXT:PRINT "@":NEXT',
            "DATA " + CODE] + ["DATA " + ",".join(map(str, c[1:])) for c in CASES]
    s = omsx_repl.run_cases(m, [("stored", prog)], batch=False)[0]
    s = s if isinstance(s, str) else "\n".join(map(str, s))
    return [re.sub(r"\s", "", x) for x in re.findall(r"((?:[0-9A-F]{1,2},\s*){11})@", s)] or [s[-600:]]


if __name__ == "__main__":
    print("# command: python3 evidence/scankskip_probe.py")
    print("# HL, DE, CLOC (low, high each), CMASK, -, K (low, high), colour byte")
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        out = dict(zip(MACHINES, ex.map(run, MACHINES)))
    for i, c in enumerate(CASES):
        print(c[0])
        for m in MACHINES:
            print(f"   {m:18} {out[m][i] if i < len(out[m]) else out[m]}")
