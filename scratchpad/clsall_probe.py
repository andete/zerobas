#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What MS-BASIC's $6C1C does with a file open, measured as a black box: a USR stub calls it through CALBAS
($0159, IX = $6C1C) after OPEN FOR OUTPUT and PRINT #1. Then PRINT #1 again (File not open if $6C1C closed it)
and the file read back (HELLO if the close wrote it). The screen only; no byte of any ROM.

    python3 -u scratchpad/clsall_probe.py [MACHINE ...]
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "basic"))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import basic_probe_biosregs as B   # noqa: E402
import omsx_repl, probe_tmp        # noqa: E402,E401

MACHINES = sys.argv[1:] or ["National_CF-3300", "REF_VG_8020_NMS_1200", "C-BIOS_MSX1_EU_REPACK_DISK"]
s = B.stub(0x0159, 0, 0x1122, 0x3344, 0x5566, ix=0x6C1C)
LINES = ["NEW",
         '10 CLEAR 200,&HCFFF:OPEN"Q.TXT" FOR OUTPUT AS 1:PRINT#1,"HELLO"',
         f"20 FOR I=0 TO {len(s) - 1}:READ X:POKE &HD000+I,X:NEXT",
         '30 DEFUSR=&HD000:ON ERROR GOTO 90:Q=USR(0):PRINT "[P ";PEEK(&HF864)+256*PEEK(&HF865);"]"',
         '40 PRINT#1,"X":PRINT "[STILL OPEN]":CLOSE:GOTO 100',
         '90 PRINT "[E";ERR;ERL;"]":RESUME 100',
         '100 ON ERROR GOTO 0:OPEN"Q.TXT" FOR INPUT AS 1:A$="?":IF NOT EOF(1) THEN LINE INPUT#1,A$',
         '110 PRINT "[R ";A$;"]":CLOSE:KILL"Q.TXT"',
         "200 DATA " + ",".join(str(b) for b in s),
         "RUN"]
for m in MACHINES:
    dsk = probe_tmp.tmp(f"clsall_{m}.dsk")
    open(dsk, "wb").write(open(os.path.join(REPO, "disk", "test720.dsk"), "rb").read())
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, boot=14.0, diska=dsk, step=3.0, run_gap=25.0, reset=("", "SCREEN 0:WIDTH 40"))[0] or ""
    rows = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)] if "\n" not in scr else scr.splitlines()
    got = " | ".join(r.strip() for r in rows if r.strip().startswith("[") or "rror" in r)
    print(f"{m:28} {got}", flush=True)
