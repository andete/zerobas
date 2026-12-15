# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The parked lptout_upframes row (evidence/brklatch_wip.patch), re-read on the VG-8020 and on zerobas.

USR: LPTOUT('A') with no printer, Ctrl-STOP held, then count frames (HALT) until STOP is up, reading the
keyboard port's row 7 directly; F of LPTOUT's return kept at $D102; INTFLG cleared before the return.
The parked row read NEWKEY+7 ($FBEC) instead; see evidence/upframes_rerun.out for why that differs."""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "basic"))
import basic_probe_outdlp as o
PROG = ["CLEAR 200,&HCFFF:FOR I=0 TO 34:READ X:POKE &HD000+I,X:NEXT",
        'DEFUSR=&HD000:Q=USR(0):N=PEEK(&HD100)+256*PEEK(&HD101):PRINT "[C";N;PEEK(&HD102) AND 1;"]"',
        "DATA 251,62,65,205,165,0,245,225,34,2,209,1,0,0,3,118,219,170,230,240,246,7,211,170,219,169,230,16,40,240,237,67,0,209,175,50,155,252,201"]
for KEY, kn in ((o.CTRL_STOP, "CTRL-STOP"),):
  for side, mach in o.MACHINES:
    for hold in (1.0, 2.0, 2.9):
        for rep in range(1):
            scr = o.omsx_repl.run_cases(mach, [("stored", PROG)], batch=False,
                                        reset=("", "SCREEN 0:WIDTH 40"), step=3.0,
                                        holds=[KEY], hold_lead=0.5, hold_secs=hold)[0] or ""
            rows = [scr[i:i + 40].strip() for i in range(0, len(scr), 40)]
            tail = " | ".join(r for r in rows if r and not r.startswith(("CLEAR", "DEFUSR", "DATA")))[-80:]
            print(f"{kn:9} {side} hold={hold:3.1f} #{rep}: {tail}", flush=True)
