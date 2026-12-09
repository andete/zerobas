#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# Clean-room: drives the machine through typed BASIC only; reads back one flag BASIC prints. No ROM bytes,
# no stack values, no program counters are read or recorded.
"""Does the disk ROM's H.PARD handler take over the name parse because of the STATEMENT, or because of the
call it was entered from?

A USR routine (typed in as DATA) calls H.PARD itself with HL on the name "B.BIN", A = E = 5, and its own
sentinel word $1234 in stack slots 1..3, then stores the word it pops from slot 3. BASIC prints [KEPT] when
that word is still the sentinel, [CHGD] when the handler replaced it (its BSAVE / BLOAD take-over). The USR
call is made from inside a BSAVE's file-name expression, plain and after THEN, from a LOAD's, and from PRINT.

If the handler decided from the statement being run (SAVTXT, the text), the BSAVE rows would read [CHGD].
--word 6E95 puts that word in slot 3 instead of the sentinel: a handler that keys on the word alone takes
over in every row, PRINT included (the words are BSAVE's and BLOAD's, measured under Joost's ruling).

Usage: python3 probes/disk/pard_caller.py [--word HHHH] [MACHINE ...]   (default: the reference and ours)
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(REPO, "probes", "lib")]
import omsx_repl  # noqa: E402

ARGS = sys.argv[1:]
WORD = "1234"
if ARGS[:1] == ["--word"]:
    WORD, ARGS = ARGS[1].upper(), ARGS[2:]
LO, HI = WORD[2:], WORD[:2]
CODE = ("01 " + LO + " " + HI + " C5 C5 C5 21 20 C0 1E 05 3E 05 CD B2 FE C1 C1 C1 ED 43 30 C0 C9").split()
NAME = [f"{ord(c):02X}" for c in "B.BIN"]
SETUP = [
    '10 RESTORE:FOR I=0 TO 23:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT',
    '20 FOR I=0 TO 4:READ A$:POKE &HC020+I,VAL("&H"+A$):NEXT',
    "30 DATA " + ",".join(CODE),
    "40 DATA " + ",".join(NAME),
    "50 DEFUSR=&HC000:POKE &HC030,0:POKE &HC031,0:RETURN",
    '60 PRINT "[";MID$("KEPTCHGD",1-4*(PEEK(&HC030)<>' + str(int(LO, 16)) + ' OR PEEK(&HC031)<>' + str(int(HI, 16)) + '),4);"]":RETURN',
]
NM = '"B"+CHR$(USR(0)*0+46)+"BIN"'
CASES = {
    "print": "GOSUB 10:PRINT USR(0):GOSUB 60",
    "bsave": f"GOSUB 10:BSAVE {NM},&HD000,&HD00F:GOSUB 60",
    "thenbsave": f"GOSUB 10:IF 1 THEN BSAVE {NM},&HD000,&HD00F:GOSUB 60",
    "load": f"GOSUB 10:LOAD {NM}",
}
MACHINES = ARGS or ["REF_VG_8020_NMS_1200", "ZB_FOREIGN_VG_8020"]

os.environ.setdefault("ZEROBAS_REFCACHE", "0")
tmp = tempfile.mkdtemp(prefix="pardcaller-")
try:
    for m in MACHINES:
        for case, line in CASES.items():
            dsk = os.path.join(tmp, f"{m}-{case}.dsk")
            shutil.copy(os.path.join(REPO, "disk", "test720.dsk"), dsk)
            r = omsx_repl.run_cases(m, [("direct", SETUP + [line, "GOSUB 60"])], batch=False,
                                    reset=("",), step=3.0, diska=dsk, boot=14.0)
            scr = r[0]
            tail = scr[scr.rfind(line[:20]):] if line[:20] in scr else scr
            flags = [w for w in ("[KEPT]", "[CHGD]", "Bad file name", "File not found") if w in tail]
            print(f"{m:24s} {case:10s} {' '.join(flags) or '?'}")
finally:
    shutil.rmtree(tmp)
