# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The differences that docs/known-differences.md and the statements' pages name, as far as a few typed lines show them: an original's answer
beside ours. When ours changes, the pages have to follow: --check says which case it was.

CLEAN-ROOM: typed lines go in, the text on the screen is read back.

  python3 probes/basic/knowndiff_probe.py --record     both sides -> evidence/knowndiff_probe.out; refused when a case is no difference any more
  python3 probes/basic/knowndiff_probe.py --check      ours only, against the recording
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "knowndiff_probe.out")
PAIRS = {"MSX1": ("Philips_VG_8020", "zerobas_MSX1_EU"), "disk": ("National_CF-3300", "zerobas_MSX1_EU_DISK"),
         "MSX2": ("Sony_HB-F700P", "zerobas_MSX2_EU")}
# name: the pair, the lines; the answer is what the last line shows
CASES = {
    "a division": ("MSX1", ["PRINT 2/1.4142135623731#;.5^-23"]),
    "SQR, EXP": ("MSX1", ["PRINT SQR(3);EXP(1);EXP(-2)"]),
    "ATN, TAN": ("MSX1", ["PRINT ATN(1);TAN(1000)"]),
    "a negative result too small to exist": ("MSX1", ["PRINT 1E-64-1.1E-64"]),
    "VAL of 192 digits": ("MSX1", ['PRINT VAL(STRING$(192,"1"))']),
    "VAL with -32768%": ("MSX1", ['PRINT VAL("-32768%")']),
    "DATA with -32768%": ("MSX1", ["10 READ A%:PRINT A%:DATA -32768%", "RUN"]),
    "a blank behind a &B number": ("MSX1", ["PRINT &B101 +1"]),
    "LSET of a joined text into a constant": ("disk", ['10 A$="HELLOHELLO":LSET A$="abcdefghijkl"+"mn":PRINT A$', "RUN"]),
    "RENUM, two numbers and a space": ("MSX1", ["10 GOTO 57000 30", "30 END", "57000 END", "RENUM 100", "LIST 100"]),
    "RESUME NEXT behind a leftover number": ("MSX1", ["10 ON ERROR GOTO 90", "20 X=(1)10", '30 PRINT "L30":END', "90 N=1:RESUME NEXT", "RUN"]),
    "one more byte after CLEAR": ("MSX1", ['CLEAR 20,&HC000:A$=STRING$(21,"X")']),
    "CONT after LOAD in a program": ("disk", ['10 PRINT "NEW":END', 'SAVE "N"', "NEW", '10 LOAD "N"', "RUN", "CONT"]),
    "PUT of a record just before 4 GB": ("disk", ['OPEN "R" AS 1 LEN=8', "PUT #1,536870911"]),
    "LPRINT of a number up to column 255": ("MSX1", ["CLEAR 600", "LPRINT STRING$(249,88);1234;:PRINT LPOS(0)"]),
    "PUT SPRITE 31 without a pattern": ("MSX2", ["10 SCREEN 5:PUT SPRITE 31,(10,20):A=VPEEK(&H767E):SCREEN 0:PRINT A", "RUN:REM ABCDEFGHIJK"]),
    "COPY over a longer file": ("disk", ['POKE &HF5E3,1:COPY "S.TXT" TO "L.TXT"', 'OPEN "L.TXT" AS #1 LEN=1:PRINT LOF(1)']),
    "COPY of a file onto itself, a small letter": ("disk", ['COPY "S.TXT" TO "s.txt"']),
    "the first byte after a failed BLOAD": ("disk", ['BLOAD "NO"', 'OPEN "L.TXT" FOR INPUT AS 1:PRINT INPUT$(1,1)="O"']),
    "REM that ends in the character 255": ("disk", ['LOAD "R.BAS"', "RUN"]),
    "DATA that ends in the character 255": ("disk", ['LOAD "D.BAS"', "RUN"]),
}

FILES = {"S.TXT": "NEW", "L.TXT": "OLD TEXT\nLINE 2\nLINE 3",
         "R.BAS": b'10 REM a\xff\r\n20 PRINT "L20"\r\n\x1a', "D.BAS": b'10 READ A$:PRINT A$\r\n20 DATA a\xff\r\n30 PRINT "L30"\r\n\x1a'}


def answer(screen, line):
    """What stands under the last line typed, up to the prompt."""
    rows = [x.strip() for x in screen if x.strip() and not x.strip().startswith("color")]
    at = max((i for i, x in enumerate(rows) if line.startswith(x) or x.startswith(line)), default=-1)
    rows = rows[at + 1:]
    return " / ".join(x for x in rows if x != "Ok") or "Ok"


def run(job):
    """All the cases of one pair on one machine, with one openMSX."""
    machine, pair = job
    names = [n for n, (p, _) in CASES.items() if p == pair]
    disks = {"a": msxrun.disk(FILES)} if pair == "disk" else {}
    got = msxrun.sessions(machine, [CASES[n][1] for n in names], silent=5, limit=90, disks=disks, timeout=170)
    return {(n, machine): answer(s.screens[-1], CASES[n][1][-1]) if len(s.screens) == len(CASES[n][1]) else "? " + s.messages[-200:] for n, s in zip(names, got)}


def main():
    record = "--record" in sys.argv
    jobs = [(m, p) for p, ms in PAIRS.items() for m in (ms if record else ms[1:])]
    got = {}
    with ThreadPoolExecutor(4) as pool:
        for part in pool.map(run, jobs):
            got.update(part)
    if record:
        text, bad = ["# command: python3 probes/basic/knowndiff_probe.py --record"], 0
        for name, (pair, lines) in CASES.items():
            theirs, ours = (got[name, m] for m in PAIRS[pair])
            bad += theirs == ours or "?" in theirs[:1] + ours[:1]
            text += [f"{name}: {m}: {got[name, m]}" for m in PAIRS[pair]]
        print("\n".join(text))
        if bad:
            return f"{bad} of the cases are no difference, or gave no answer: nothing recorded"
        with open(OUT, "w") as f:
            f.write("\n".join(text) + "\n")
        return 0
    with open(OUT) as f:
        want = {tuple(x.split(": ", 2)[:2]): x.rstrip("\n").split(": ", 2)[2] for x in f if not x.startswith("#")}
    wrong = [(k, a) for k, a in got.items() if a != want.get(k)]
    for k, a in wrong:
        print(f"FAIL {k[0]} ({k[1]}): {a}, recorded: {want.get(k)}. The original: {want.get((k[0], PAIRS[CASES[k[0]][0]][0]))}. Do the pages still hold?")
    print(f"knowndiff: {len(got)} answers, {len(wrong)} differ from the recording")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
