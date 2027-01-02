#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a random-access record holds that was never written: whatever the disk ROM's data buffer held when its sector was made.

    python3 probes/disk/unwritten_probe.py MACHINE...             measure
    python3 probes/disk/unwritten_probe.py --check MACHINE...     compare with unwritten_probe.out

A BASIC program uses the disk in nine ways (T = 1 to 9) and then writes records 1 and 3 of a new file of 8-byte records. A letter for each record it
reads back: K, L, M the eight equal letters that the program itself put on the disk or in memory just before, 3 the record written, 0 zeros, ? anything
else. The last three letters are always record 2, record 2 after CLOSE and OPEN, and record 3.

CLEAN-ROOM: a BASIC program and its printer output. Bytes that are not the program's own are only told as "?".
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

RECORD = os.path.join(HERE, "..", "..", "evidence", "unwritten_probe.out")
USES = ["nothing", "the first sector of a file read", "800 bytes of a file read", "a text file of 600 bytes written", "one of 100 bytes written",
        "the same file's records 1 to 3 and 200 written", "a text file of 600 bytes written and still open",
        "the same file's records 1 to 64 and 66 written", "BSAVE of 1024 bytes"]
PROGRAM = """2 CLEAR 2000,&HCFFF:MAXFILES=2:FOR I=&HD000 TO &HD3FF:POKE I,77:NEXT
5 DEFINT A-Z:FOR T=1 TO 9:ON T GOSUB 100,200,300,400,500,600,700,800,900:NEXT:PRINT"DONE":END
10 OPEN"R"+MID$(STR$(T),2)AS#1 LEN=8:FIELD#1,8 AS A$:LSET A$="11111111":PUT#1,1:LSET A$="33333333":PUT#1,3:RETURN
20 GET#1,2:GOSUB 30:CLOSE:OPEN"R"+MID$(STR$(T),2)AS#1 LEN=8:FIELD#1,8 AS A$:GET#1,2:GOSUB 30:GET#1,3:GOSUB 30:CLOSE:PRINT T:LPRINT:RETURN
30 X$=A$:Q$="?":IF X$=STRING$(8,"K") THEN Q$="K" ELSE IF X$=STRING$(8,"L") THEN Q$="L" ELSE IF X$=STRING$(8,"M") THEN Q$="M"
31 IF X$="33333333" THEN Q$="3" ELSE IF X$=STRING$(8,0) THEN Q$="0"
32 LPRINT Q$;:RETURN
100 GOSUB 10:GOTO 20
200 OPEN"K.TXT"FOR INPUT AS#1:Z$=INPUT$(200,1):CLOSE:GOSUB 10:GOTO 20
300 OPEN"K.TXT"FOR INPUT AS#1:FOR I=1 TO 4:Z$=INPUT$(200,1):NEXT:CLOSE:GOSUB 10:GOTO 20
400 OPEN"W4"FOR OUTPUT AS#1:PRINT#1,STRING$(250,"L");STRING$(250,"L");STRING$(100,"L");:CLOSE:GOSUB 10:GOTO 20
500 OPEN"W5"FOR OUTPUT AS#1:PRINT#1,STRING$(100,"M");:CLOSE:GOSUB 10:GOTO 20
600 OPEN"R6"AS#1 LEN=8:FIELD#1,8 AS A$:LSET A$="LLLLLLLL":PUT#1,1:PUT#1,2:PUT#1,3:LSET A$="33333333":PUT#1,3:PUT#1,200:GET#1,199:GOSUB 30:GOTO 20
700 OPEN"W7"FOR OUTPUT AS#2:PRINT#2,STRING$(250,"L");STRING$(250,"L");STRING$(100,"L");:GOSUB 10:GET#1,2:GOSUB 30:CLOSE#2:GOTO 20
800 OPEN"R8"AS#1 LEN=8:FIELD#1,8 AS A$:LSET A$="KKKKKKKK":FOR I=1 TO 64:PUT#1,I:NEXT:LSET A$="33333333":PUT#1,3:PUT#1,66:GET#1,65:GOSUB 30:GOTO 20
900 BSAVE"B9",&HD000,&HD3FF:GOSUB 10:GOTO 20
"""


def run(machine):
    s = msxrun.session(machine, ['RUN"T.BAS'], disks={"a": msxrun.disk({"T.BAS": PROGRAM, "K.TXT": "K" * 1024})}, limit=600, silent=60)
    out = s.printer.decode("latin-1").split()
    if len(out) != len(USES) or "DONE" not in str(s.screens[-1]):
        sys.exit(f"{machine}: the program did not end: {out}")
    return [f"T={i} {o:5} {u}" for i, (o, u) in enumerate(zip(out, USES), 1)]


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(run, machines))
    want = got[0]
    if "--check" in argv:
        with open(RECORD, encoding="ascii") as f:
            want = [x for x in f.read().split("\n") if x and x[0] != "#"]
    else:
        print("\n".join(want))
    bad = 0
    for m, g in zip(machines, got):
        diff = [f"{b}   on the originals: {a}" for a, b in zip(want, g) if a != b]
        bad += len(diff)
        if diff or "--check" in argv:
            print(f"{m}: {len(g) - len(diff)} of {len(want)} the same", *diff, sep="\n  ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
