#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Setting the clock from every hour to every other, and to 400 dates one after the other.

    python3 evidence/clockset_probe.py [--check] MACHINE...

Three parts: MSX-DOS's calls 2Dh and 2Ch, its calls 2Bh and 2Ah, and BASIC's SET TIME. Each line gives how many were asked, how many were read back
otherwise, and the first few of these. --check: none may be wrong.
The clock chip keeps one digit in a register, and a digit written beside the old one can make an hour like 25 or a month like 13. openMSX's chip
turns that into 1 at once, so the time that was asked for is lost. The original ROMs write the ones first: 48 of the 576 hours and 57 of the dates go
wrong there (clockset_probe.out). A real chip keeps the digits as they are.

CLEAN-ROOM: our own BASIC program with a call of the published entry $F37D; it prints the answers.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import basrun  # noqa: E402

# ld hl,(D0F4) / ld de,(D0F2) / ld a,(D0F0) / ld c,a / call F37D / ld (D0F8),hl / ld (D0FA),de / ei / ret
CODE = ["2A", "F4", "D0", "ED", "5B", "F2", "D0", "3A", "F0", "D0", "4F", "CD", "7D", "F3", "22", "F8", "D0", "ED", "53", "FA", "D0", "FB", "C9"]
CALLS = [
    "10 CLEAR 500,&HCFFF:DEFINT A-Z:FOR I=0 TO %d:READ A$:POKE &HD000+I,VAL(\"&H\"+A$):NEXT:DEFUSR=&HD000:DIM L(12):FOR I=1 TO 12:READ L(I):NEXT" % (len(CODE) - 1),
    "20 DATA " + ",".join(CODE), "30 DATA 31,28,31,30,31,30,31,31,30,31,30,31",
    '100 A$="":FOR P=0 TO 23:FOR Q=0 TO 23:D=0:F=45:H=P*256+59:GOSUB 500:H=Q*256+43:GOSUB 500:F=44:GOSUB 500:X=PEEK(&HD0F9):Y=PEEK(&HD0F8):M=M+1',
    '110 IF X<>Q OR Y<>43 THEN N=N+1:IF N<5 THEN A$=A$+STR$(P)+" to"+STR$(Q)+":"+STR$(X)+";"',
    '120 NEXT:PRINT".";:NEXT:LPRINT"hours";M;"wrong";N;A$:N=0:M=0:A$=""',
    "130 FOR I=1 TO 400:H=1980+INT(RND(1)*100):P=1+INT(RND(1)*12):Q=1+INT(RND(1)*L(P)):D=P*256+Q:G=H:F=43:GOSUB 500:F=42:GOSUB 500",
    "140 Z=PEEK(&HD0F8)+256*PEEK(&HD0F9):X=PEEK(&HD0FB):Y=PEEK(&HD0FA):M=M+1",
    '150 IF Z<>G OR X<>P OR Y<>Q THEN N=N+1:IF N<5 THEN A$=A$+STR$(G)+STR$(P)+STR$(Q)+":"+STR$(Z)+STR$(X)+STR$(Y)+";"',
    '160 NEXT:LPRINT"dates";M;"wrong";N;A$:SCREEN 0:PRINT"done":END',
    "500 POKE &HD0F0,F:POKE &HD0F2,D AND 255:POKE &HD0F3,D\\256:POKE &HD0F4,H AND 255:POKE &HD0F5,H\\256:U=USR(0):RETURN"]
SETTIME = [
    "10 DEFINT A-Z:FOR P=0 TO 23:FOR Q=0 TO 23:SET TIME RIGHT$(\"0\"+MID$(STR$(P),2),2)+\":59:00\":A$=RIGHT$(\"0\"+MID$(STR$(Q),2),2)+\":43:\"",
    '20 SET TIME A$+"00":GET TIME B$:M=M+1:IF A$<>LEFT$(B$,6) THEN N=N+1:IF N<5 THEN C$=C$+STR$(P)+" to"+STR$(Q)+": "+LEFT$(B$,2)+";"',
    '30 NEXT:PRINT".";:NEXT:LPRINT"SET TIME";M;"wrong";N;C$:PRINT"done":END']


def main(argv):
    check = "--check" in argv
    machines = [a for a in argv if a != "--check"]
    calls, times = (basrun.run(p, machines, limit=900) for p in (CALLS, SETTIME))
    bad = 0
    for m in machines:
        lines = [" ".join(x.split()) for a in (calls[m], times[m]) for x in a.printer]
        ok = lines == ["hours 576 wrong 0", "dates 400 wrong 0", "SET TIME 576 wrong 0"]
        bad += not ok
        print(f"{m}: every hour and date as set" if ok and check else "\n".join([f"# {m}"] + lines + [e for e in (calls[m].error, times[m].error) if e]))
    return int(check and bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
