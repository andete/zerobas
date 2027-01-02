#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What is left after a typed edit, a text file that breaks off, and a tape search in a running program: lines, open files, printed rows.

    python3 probes/tape/typededit_probe.py [MACHINE ...]            the answers, the machines with the same answer together
    python3 probes/tape/typededit_probe.py --check [MACHINE ...]    each machine against the originals' answers in typededit_probe.out

The tape cases are left out on the FS-A1GT, which has no cassette.

CLEAN-ROOM: typed BASIC in, the text screen out; the files and the tape are our own.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import cas_encode  # noqa: E402
import msxrun  # noqa: E402
from basrun import REFS  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "typededit_probe.out")
FILES = {"BAD6": b"10 REM early\r\n20 A=1E99\r\n30 REM late\r\n\x1a", "BAD8": b"10 REM early\r\n25\r\n30 REM late\r\n\x1a",
         "HOLD": b"abc\r\n\x1a", "OK": b"70 REM ok\r\n\x1a", "RO": b"80 REM r\r\n\x1a", "HI": b"90 REM h\r\n\x1a", "SY": b"95 REM s\r\n\x1a"}
ATTRIBUTES = {"RO": 1, "HI": 2, "SY": 4}
TAPE = (cas_encode.build_cas_ascii("AA", "10 REM aa\r\n") + cas_encode.build_cas_ascii("BB", '70 PRINT "bb"\r\n')
        + cas_encode.build_cas("CC", 0xA000, 0xA000, bytes(16)) + cas_encode.build_cas("DD", 0xA000, 0xA000, bytes(16)))
THREE = ["10 REM", "20 REM", "30 REM"]
CAUGHT = ['6 PRINT"on":END', '7 PRINT"H";ERR;ERL:END', "RUN", "LIST"]
HOLD = 'OPEN"HOLD"FOR INPUT AS#1'
READ = ':LINE INPUT#1,A$:?A$:CLOSE'
CASES = [
    ("a read-only file, OPEN FOR INPUT", ['OPEN"RO"FOR INPUT AS#1' + READ]),
    ("a read-only file, OPEN FOR OUTPUT", ['OPEN"RO"FOR OUTPUT AS#1', '?#1,"new":CLOSE', 'OPEN"RO"FOR INPUT AS#1' + READ, "FILES"]),
    ("a read-only file, OPEN FOR APPEND", ['OPEN"RO"FOR APPEND AS#1', '?#1,"new":CLOSE', 'OPEN"RO"FOR INPUT AS#1:?LOF(1)']),
    ("a read-only file, SAVE over it", ["10 REM", 'SAVE"RO"', 'LOAD"RO"', "LIST"]),
    ("a read-only file, random", ['OPEN"RO"AS#1:?LOF(1):PUT#1,3:CLOSE', 'OPEN"RO"AS#1:?LOF(1)']),
    ("a hidden file, OPEN FOR INPUT", ['OPEN"HI"FOR INPUT AS#1' + READ]),
    ("a hidden file, LOAD", ['LOAD"HI"', "LIST"]),
    ("a hidden file, OPEN FOR OUTPUT", ['OPEN"HI"FOR OUTPUT AS#1', '?#1,"new":CLOSE', 'OPEN"HI"FOR INPUT AS#1' + READ, "FILES"]),
    ("a system file, OPEN FOR INPUT", ['OPEN"SY"FOR INPUT AS#1' + READ]),
    ("a system file, random", ['OPEN"SY"AS#1:?LOF(1)']),
    ("MERGE in a program, Overflow in the text", ['5 ON ERROR GOTO 7:MERGE"BAD6"'] + CAUGHT),
    ("MERGE in a program, a number without its line", ['5 ON ERROR GOTO 7:MERGE"BAD8"'] + CAUGHT),
    ("LOAD in a program, Overflow in the text", ['5 ON ERROR GOTO 7:LOAD"BAD6"'] + CAUGHT),
    ("LOAD in a program, no such file", ['5 ON ERROR GOTO 7:LOAD"NOFILE"'] + CAUGHT),
    ("DELETE with an open file", THREE + [HOLD, "DELETE 30", "?EOF(1)", "LIST"]),
    ("RENUM with an open file", THREE + [HOLD, "RENUM 100", "?EOF(1)", "LIST"]),
    ("MERGE with an open file", [HOLD, 'MERGE"OK"', "?EOF(1)"]),
    ("NEW with an open file", [HOLD, "NEW", "?EOF(1)"]),
    ("RENUM from a line that is not there", THREE + ["RENUM 100,15", "LIST"]),
    ("RENUM from behind the last line", THREE + ["RENUM 100,35", "LIST"]),
    ("the point after LIST and after a typed line", THREE + ["LIST 10", "25 REM x", "LIST .", "DELETE .", "LIST"]),
    ("tape: OPEN in a program", ['10 OPEN"CAS:BB"FOR INPUT AS#1:LINE INPUT#1,A$:PRINT A$', "RUN"]),
    ("tape: MERGE in a program", ['10 MERGE"CAS:BB"', "RUN", "LIST"]),
    ("tape: LOAD in a program", ['10 LOAD"CAS:BB"', "RUN", "LIST"]),
    ("tape: RUN in a program", ['10 RUN"CAS:BB"', "RUN"]),
    ("tape: BLOAD in a program", ['10 BLOAD"CAS:DD":PRINT 7', "RUN"]),
    ("tape: MERGE typed", ['MERGE"CAS:BB"', "LIST"]),
    ("LIST, a single without a point", ["10 A=40000:B=1E3:C=1.5:D=1E10", "LIST"]),
    ("RENUM, numbers near ERL", ["10 IF ERL=60 OR A=5 THEN 60", "20 IF 60=ERL THEN RETURN 60", "60 RESUME 60", "RENUM", "LIST"]),
    ("RENUM, a reference behind every word", ["1 LIST 5-7", "2 LLIST 6", "3 DELETE 6-7", "4 AUTO 6", "5 RENUM 6,7", "6 ON KEY GOSUB 5,,7", "7 ON X GOSUB 5,6:ON INTERVAL=6 GOSUB 7", "8 ON STOP GOSUB 6:RUN 7", "RENUM 100", "LIST"]),
    ("TRON, then RUN of a file", ["10 PRINT 1", 'SAVE"P"', "TRON", 'RUN"P"', 'LOAD"P"', "RUN", "TROFF"]),
    ("CONT after a program's own NEW", ["10 NEW", "RUN", "CONT"]),
    ("CONT after LOAD", ["10 STOP", 'SAVE"P"', "RUN", 'LOAD"P"', "CONT"]),
    ("CONT after MAXFILES", ["10 STOP", "RUN", "MAXFILES=1", "CONT"]),
    ("INS on row 1 in a line that fills the screen", ["SCREEN0:WIDTH5:KEYOFF:CLS", "~" + "".join(chr(65 + i % 26) for i in range(119)), "~\x0b\x12X\x0b\x12Y"]),
]


def disk():
    image = bytearray(msxrun.disk(dict(FILES)))
    for at in range(7 * 512, 7 * 512 + 16 * 32, 32):
        image[at + 11] |= ATTRIBUTES.get(image[at:at + 11].decode("latin-1").strip(), 0)
    return bytes(image)


def one(job):
    machine, i = job
    name, lines = CASES[i]
    tape = name.startswith("tape")
    if tape and ("MSXTR" in machine or "A1GT" in machine):
        return None
    s = msxrun.session(machine, ["", "SCREEN0:WIDTH37:KEYOFF", "CLS"] + lines, disks={"a": disk()}, tape=TAPE if tape else None,
                       limit=170 if tape else 90, silent=30 if tape else 3)
    if not s.screens:
        return "no answer: " + str(s.messages[:2])
    rows = [r.strip() for r in s.screens[-1]]
    if "RUN" in rows:
        rows = rows[rows.index("RUN") + 1:]
    return " | ".join(r for r in rows if r and r != "Ok")


def answers(machines):
    jobs = [(m, i) for m in machines for i in range(len(CASES))]
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(jobs, pool.map(one, jobs)))


def main(argv):
    check = "--check" in argv
    machines = [m for m in argv if m != "--check"] or (["zerobas_MSX1_EU_DISK"] if check else REFS)
    got = answers(machines)
    if not check:
        for i, (name, _) in enumerate(CASES):
            by = {}
            for m in machines:
                if got[m, i] is not None:
                    by.setdefault(got[m, i], []).append(m)
            for a, ms in by.items():
                print(f"{name}: {a}" + ("" if len(by) == 1 else "   << " + " ".join(ms)))
        return 0
    text = open(OUT, encoding="utf-8").read().split("\n")
    want = {n: next((x[len(n) + 2:] for x in text if x.startswith(n + ": ")), None) for n, _ in CASES}
    bad = 0
    for m in machines:
        wrong = [(n, got[m, i], want[n]) for i, (n, _) in enumerate(CASES) if got[m, i] is not None and got[m, i] != want[n]]
        for n, a, w in wrong:
            print(f"  {n}\n    the originals: {w}\n    here:          {a}")
        print(f"{m}: {len(wrong)} of {len(CASES)} not as on the originals")
        bad += len(wrong)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
