#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""KILL, NAME and COPY of a file that is open: which error comes first, and what a file that is read gives after it.

    python3 probes/disk/openfile_probe.py MACHINE...             measure
    python3 probes/disk/openfile_probe.py --check MACHINE...     compare with openfile_probe.out

A row: the statements, what they printed, and the number of the last error, 0 for none. All rows of a machine are one program: a file that a row
opens is open in the rows under it. The last ones run without a disk in the drive.
The record has a part for MSX1, one for MSX2, whose BASIC reads more of a COPY itself before the disk ROM gets it, and one for Disk BASIC 2, a
turbo R started without a disk. A machine is compared with the part of its kind.

CLEAN-ROOM: our own BASIC program in, the printer's output out. No ROM byte is read.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

RECORD = os.path.join(HERE, "..", "..", "evidence", "openfile_probe.out")
PARTS = "MSX1", "MSX2", "Disk BASIC 2"
WITH_DISK = [
    # which error comes first
    'OPEN"P"FOR OUTPUT AS#1:CLOSE:OPEN"A"FOR OUTPUT AS#1', 'COPY"A"TO".X"', 'COPY"A"TO"A,B"', 'COPY"A"TO"A/B.DAT"', 'COPY"A"TO""', 'COPY"A"TO" "',
    'COPY"A"TO"Q:X"', 'COPY"A"TO 5', 'COPY"A"TO', 'COPY"A"TO CHR$(1/0)', 'COPY"A"', 'COPY"A"X', 'COPY"P"X', 'COPY"A"TO"B"X', 'COPY"A"TO"A"',
    'COPY"*.*"TO".X"', 'COPY"P"TO".X"', 'COPY"P"TO"A"', 'COPY"P"TO"A"X', 'COPY"N"TO"A"', 'COPY"N"TO".X"', 'KILL"A"', 'KILL"A"X', 'NAME"A"',
    'NAME"A"X', 'NAME"P"', 'NAME"P"X', 'NAME"A"AS"B.C.D"', 'NAME"A"AS 5', 'NAME"A"AS', 'NAME"A"AS"P"', 'NAME"A"AS"B"X', 'NAME"P"AS"A"', 'NAME"P"AS"B"X',
    'KILL"*.*"',
    # a text file read to its end
    'CLOSE:OPEN"A"FOR OUTPUT AS#1:PRINT#1,"DATA";:CLOSE:OPEN"N"FOR OUTPUT AS#1:PRINT#1,"12,34";:CLOSE:OPEN"P"FOR OUTPUT AS#1:PRINT#1,"PP":CLOSE',
    'OPEN"A"FOR INPUT AS#1', 'KILL"A"', 'LINE INPUT#1,X$:LPRINT X$;EOF(1)', 'LINE INPUT#1,X$', 'CLOSE:OPEN"N"FOR INPUT AS#1', 'NAME"N"AS"M"',
    'INPUT#1,X:LPRINT X:INPUT#1,X:LPRINT X', 'KILL"N"', 'INPUT#1,X', 'CLOSE:OPEN"N"FOR INPUT AS#1', 'NAME"P"AS"A"', 'INPUT#1,X,Y:LPRINT X;Y',
    'COPY"P"TO"N"', 'INPUT#1,X', 'COPY"N"TO"M"', 'LPRINT INPUT$(1,#1)', 'CLOSE:OPEN"N"FOR INPUT AS#1:OPEN"P"FOR INPUT AS#2', 'KILL"P"',
    'INPUT#1,X,Y:LPRINT X;Y', 'LINE INPUT#2,X$:LPRINT X$', 'KILL"N"', 'LPRINT EOF(2)', 'LPRINT INPUT$(1,#2)',
    # one without an end mark
    'CLOSE:OPEN"Z"AS#1 LEN=1:FIELD#1,1 AS F$:FOR I=1 TO 3:LSET F$=CHR$(64+I):PUT#1,I:NEXT:CLOSE:OPEN"Z"FOR INPUT AS#1', 'KILL"Z"',
    'LINE INPUT#1,X$:LPRINT X$', 'CLOSE:OPEN"Z"FOR INPUT AS#1', 'KILL"Z"', 'LPRINT INPUT$(3,#1);EOF(1)', 'LPRINT INPUT$(1,#1)', 'CLOSE:OPEN"Z"FOR INPUT AS#1']
WITHOUT = ['KILL"Z"', 'NAME"Z"AS"Y"', 'NAME"Z"', 'COPY"Z"', 'COPY"Z"TO".X"', 'COPY"Z"TO"Y"', 'KILL"P"']


def kind(machine):
    if "FS-A1GT" in machine or "MSXTR" in machine:
        return PARTS[2]
    return PARTS[0] if re.search("MSX1|VG_8020|CF-3300", machine) else PARTS[1]


def program():
    # STOP leaves the files open, END does not
    p = ["1 ON ERROR GOTO 9000:MAXFILES=2:ON ERROR GOTO 9000"]
    for start, rows in ((100, WITH_DISK), (5000, WITHOUT)):
        if start == 5000:
            p += ["4000 STOP", "5000 ON ERROR GOTO 9000"]
        for i, row in enumerate(rows, 1):
            p += [f'{start + 10 * i} E=0:LPRINT"@":{row}', f'{start + 10 * i + 5} LPRINT"|";E:PRINT".";']
    return "\n".join(p + ['8000 LPRINT"END":END', "9000 E=ERR:RESUME NEXT"])


def run(machine):
    late = kind(machine) == PARTS[2]        # with a disk of 720 KB in the drive at the start it would take its MSX-DOS 1 mode
    s = msxrun.session(machine, ["!diska $::dir/a.dsk"] * late + ['RUN"T.BAS', "!diska eject", "GOTO 5000"], disks={"a": msxrun.disk({"T.BAS": program()})},
                       silent=20, before="diska eject\n" * late)
    out = s.printer.decode("latin-1").replace("\r", "")
    if "END" not in out:
        sys.exit(f"{machine}: the program did not end: {out[-200:]!r} {s.messages[-600:]}")
    rows = []
    for row, said in zip(WITH_DISK + ["without a disk: " + x for x in WITHOUT], out.split("END")[0].split("@")[1:]):
        text, _, error = said.rpartition("|")
        rows.append(f"{row} => {' / '.join(x.strip() for x in text.split(chr(10)) if x.strip())}{' ' * bool(text.strip())}[{error.strip()}]")
    return rows


def main(args):
    check = args[:1] == ["--check"]
    machines = args[check:]
    with ThreadPoolExecutor(2) as pool:
        got = dict(zip(machines, pool.map(run, machines)))
    if not check:
        print("# command: python3 probes/disk/openfile_probe.py", *machines)
        for part in PARTS:
            of = [m for m in machines if kind(m) == part]
            if of:
                print(f"== {part}: {', '.join(of)}")
                for rows in zip(*(got[m] for m in of)):
                    print(rows[0] if len(set(rows)) == 1 else "\n".join(f"{r}   <- {m}" for m, r in zip(of, rows)))
        return 0
    with open(RECORD, encoding="ascii") as f:
        want = {x.split(":")[0]: x.splitlines()[1:] for x in f.read().split("== ")[1:]}
    wrong = total = 0
    for m, rows in got.items():
        w = want[kind(m)]
        bad = [(a, b) for a, b in zip(w, rows) if a != b]
        for a, b in bad:
            print(f"{m}: {b}\n    originals: {a}")
        wrong += len(bad) + abs(len(w) - len(rows))
        total += len(w)
    print(f"openfile: {total - wrong} of {total} as the originals")
    return wrong != 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
