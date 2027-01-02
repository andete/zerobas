#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CTRL+STOP while a statement waits: does the program break, does CONT go on after it, and what does a STOP trap change.

    python3 probes/bios/brkcont_probe.py [MACHINE ...]            the answers, the machines with the same answer together
    python3 probes/bios/brkcont_probe.py --check [MACHINE ...]    each machine against the originals' answers in brkcont_probe.out

The statements are WAIT, INPUT$, INPUT, LINE INPUT and PLAY, and a machine code program of our own that calls ISCNTC or CKCNTC until the key is there. `C 0` is a
resume point of 0 (OLDTXT, $F6C0) and `C-1` any other one.

CLEAN-ROOM: typed BASIC and keys in, the text screen out; the PEEKs are of published work-area cells ($F39A-$FD98) and of our own code's memory.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402
from basrun import REFS  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "brkcont_probe.out")
KEYS = "keymatrixdown 6 2; keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16; keymatrixup 6 2}"
STOP = "!" + KEYS
PAUSE = "!keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16}"
CTRLC = "~\x03"
POINT = 'PRINT "C";PEEK(&HF6C0)+256*PEEK(&HF6C1)<>0'
TRAP = "5 ON STOP GOSUB 50:STOP ON"
HANDLER = "50 PRINT 5:RETURN"


TUNE = '"T32L1' + "C" * 44 + '"'          # more than its queue holds: PLAY waits
MUSIC = "?PEEK(64319);PEEK(64320)"       # MUSICF ($FB3F) and PLYCNT ($FB40)


def caller(entry):
    """a program that calls the entry for ever"""
    return [f"10 POKE &HD000,&HCD:POKE &HD001,&H{entry}:POKE &HD002,0:POKE &HD003,&H18:POKE &HD004,&HFB", "20 DEFUSR=&HD000", "30 A=USR(0)", "40 PRINT 7", "RUN"]


def registers(entry, flag):
    """one call with the flag set: HL BC DE AF after it, whether the traps are to be looked at, and the flag (byte 9 is the key click's cell)"""
    code = bytes.fromhex(f"F3 219BFC 36{flag} 213412 017856 11BC9A 3E55 37 FB CD{entry}00 2240D0 ED4342D0 ED5344D0 F5 E1 2246D0 2AD8FB 2248D0 3A9BFC 324AD0 213412 C9")
    data = [str(b) for b in code]
    return ["1 CLEAR 200,&HCFFF", TRAP, "10 DATA " + ",".join(data[:40]), "11 DATA " + ",".join(data[40:]), f"20 FOR I=0 TO {len(code) - 1}:READ A:POKE &HD000+I,A:NEXT",
            "30 DEFUSR=&HD000:A=USR(0)", '40 FOR I=0 TO 10:IF I<>9 THEN PRINT HEX$(PEEK(&HD040+I));" ";', "41 NEXT:END", HANDLER, "RUN"]


CASES = [
    ("WAIT, typed", ["WAIT &HA8,0:PRINT 7", STOP]),
    ("WAIT", ["10 WAIT &HA8,0", "20 PRINT 7", "RUN", STOP, POINT, "CONT", STOP]),
    ("WAIT with a third value", ["10 PRINT 3:WAIT &HA8,255,INP(&HA8):PRINT 7", "RUN", STOP, POINT, "CONT", STOP]),
    ("WAIT after a CONT", ["10 STOP", "20 WAIT &HA8,0", "30 PRINT 7", "RUN", "CONT", STOP, POINT, "CONT", STOP]),
    ("WAIT, typed, keeps the point", ["10 STOP", "20 PRINT 7", "RUN", "WAIT &HA8,0", STOP, POINT, "CONT"]),
    ("WAIT, trap", [TRAP, "10 WAIT &HA8,0", "20 PRINT 7:END", HANDLER, "RUN", STOP, STOP]),
    ("WAIT, trap stopped", ["5 ON STOP GOSUB 50:STOP STOP", "10 WAIT &HA8,0", "20 PRINT 7:END", HANDLER, "RUN", STOP, POINT]),
    ("WAIT, trap without a line", ["5 STOP ON", "10 WAIT &HA8,0", "20 PRINT 7:END", "RUN", STOP, POINT]),
    ("WAIT, CTRL+C", ["10 WAIT &HA8,0", "RUN", CTRLC]),
    ("CKCNTC", caller("BD") + [STOP, POINT, "CONT"]),
    ("ISCNTC", caller("BA") + [STOP, "PRINT HEX$(PEEK(&HF6C1));HEX$(PEEK(&HF6C0))"]),
    ("ISCNTC, paused, then the break", caller("BA") + [PAUSE, STOP, "PRINT HEX$(PEEK(&HF6C1));HEX$(PEEK(&HF6C0))"]),
    ("ISCNTC, trap, flag 3", registers("BA", "03")), ("CKCNTC, trap, flag 3", registers("BD", "03")),
    ("ISCNTC, flag 0", registers("BA", "00")), ("ISCNTC, flag 4", registers("BA", "04") + [PAUSE]), ("CKCNTC, flag 1", registers("BD", "01") + [PAUSE]),
    ("INPUT$", ["10 A$=INPUT$(1)", "20 PRINT 7", "RUN", STOP, POINT, "CONT"]),
    ("INPUT$ in a PRINT", ["10 PRINT 3;INPUT$(1);4", "RUN", STOP, POINT]),
    ("INPUT$, typed", ["PRINT ASC(INPUT$(1))", STOP]),
    ("INPUT$, CTRL+C", ["10 A$=INPUT$(1)", "20 PRINT ASC(A$)", "RUN", CTRLC]),
    ("INPUT$, trap", [TRAP, "10 A$=INPUT$(1)", "20 PRINT ASC(A$):END", HANDLER, "RUN", STOP]),
    ("INPUT", ["10 INPUT A", "20 PRINT 7", "RUN", STOP, POINT, "CONT", "5"]),
    ("INPUT, CTRL+C", ["10 INPUT A", "20 PRINT 7", "RUN", CTRLC, POINT]),
    ("INPUT, trap", [TRAP, "10 A=9:INPUT A", "20 PRINT 7;A:END", HANDLER, "RUN", STOP]),
    ("INPUT, trap, CTRL+C", [TRAP, "10 A=9:INPUT A", "20 PRINT 7;A:END", HANDLER, "RUN", CTRLC]),
    ("INPUT, trap, half a line", [TRAP, "10 A=9:INPUT A", "20 PRINT 7;A:END", HANDLER, "RUN", "~12", STOP]),
    ("INPUT of two, trap", [TRAP, "10 A=9:B=8:INPUT A,B", "20 PRINT 7;A;B:END", HANDLER, "RUN", STOP]),
    ("INPUT, trap stopped", ["5 ON STOP GOSUB 50:STOP STOP", "10 INPUT A", "20 PRINT 7:END", HANDLER, "RUN", STOP, POINT]),
    ("INPUT, trap without a line", ["5 STOP ON", "10 INPUT A", "20 PRINT 7:END", "RUN", STOP, POINT]),
    ("LINE INPUT", ["10 LINE INPUT A$", "20 PRINT 7", "RUN", STOP, POINT, "CONT", "5"]),
    ("LINE INPUT, trap", [TRAP, '10 A$="Q":LINE INPUT A$', '20 PRINT 7;"[";A$;"]":END', HANDLER, "RUN", STOP]),
    ("LINE INPUT, trap, half a line", [TRAP, '10 A$="Q":LINE INPUT A$', '20 PRINT 7;"[";A$;"]":END', HANDLER, "RUN", "~12", STOP]),
    ("PLAY", ["10 PLAY" + TUNE, "20 PRINT 7", "30 GOTO 30", "RUN", STOP, POINT, MUSIC, "CONT", STOP]),
    ("PLAY, two voices", ["10 PLAY" + TUNE + ',"C"', "20 PRINT 7", "30 GOTO 30", "RUN", STOP, MUSIC]),
    ("PLAY, typed", ["A$=STRING$(44,67)", "PLAY A$", STOP, MUSIC]),
    ("PLAY, trap", [TRAP, "10 PLAY" + TUNE, "20 PRINT 7;PEEK(&HFB3F);PEEK(&HFB40):END", HANDLER, "RUN", STOP]),
    ("PLAY, CTRL+C", ["10 PLAY" + TUNE[:-6] + '"', "20 PRINT 7", "RUN", CTRLC]),
    ("a tune in the background", ['10 PLAY"T32L1CCCC"', "20 GOTO 20", "RUN", STOP, MUSIC]),
    ("a tune in the background, trap", [TRAP, '10 PLAY"T32L1CCCC"', "20 GOTO 20", "50 PRINT 5;PEEK(&HFB3F);PEEK(&HFB40):END", "RUN", STOP]),
    ("a loop", ["10 GOTO 10", "RUN", STOP, POINT, "CONT", STOP]),
    ("a loop, blanks before the end", ["10 A=1   :GOTO 10", "RUN", STOP, POINT, "CONT", STOP]),
]


def one(job):
    machine, i = job
    s = msxrun.sessions(machine, [["CLS"] + CASES[i][1]], silent=2, limit=60)[0]
    if not s.screens:
        return "no answer: " + str(s.messages[:2])
    rows = [r.strip() for r in s.screens[-1]]
    if "RUN" in rows:
        rows = rows[rows.index("RUN") + 1:]
    return " | ".join(r for r in rows if r and not r.startswith("color") and "PEEK" not in r and "<>0" not in r and "F6C0" not in r)      # the typed lines wrap by the screen's width


def answers(machines):
    jobs = [(m, i) for m in machines for i in range(len(CASES))]
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(jobs, pool.map(one, jobs)))


def main(argv):
    check = "--check" in argv
    machines = [m for m in argv if m != "--check"] or (["zerobas_MSX1_EU"] if check else REFS)
    got = answers(machines)
    if not check:
        for i, (name, _) in enumerate(CASES):
            by = {}
            for m in machines:
                by.setdefault(got[m, i], []).append(m)
            for a, ms in by.items():
                print(f"{name}: {a}" + ("" if len(by) == 1 else "   << " + " ".join(ms)))
        return 0
    want = dict(x.rstrip("\n").split(": ", 1) for x in open(OUT, encoding="utf-8") if ": " in x and not x.startswith("#"))
    bad = 0
    for m in machines:
        wrong = [(n, got[m, i], want.get(n)) for i, (n, _) in enumerate(CASES) if got[m, i] != want.get(n)]
        for n, a, w in wrong:
            print(f"  {n}\n    the originals: {w}\n    here:          {a}")
        print(f"{m}: {len(CASES) - len(wrong)} of {len(CASES)} as on the originals")
        bad += len(wrong)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
