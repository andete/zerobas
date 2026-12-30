#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""KAUTO -- the measured cases behind docs/keywords/AUTO.md and LLIST.md (docs/keywords/spec-plan.md, region 7; docs/spec-method.md §3a). Each case is a
fresh machine at its first prompt: lines are typed, with CTRL+STOP or CTRL+C where AUTO needs one, and the screen and what the printer got are kept.

Clean room: typed BASIC in; the text screen and the printer out. No reference ROM byte is read.

    python3 probes/basic/spec/kauto.py [AUTO] [LLIST]"""
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "lib")]
import kstop  # noqa: E402
import msxrun  # noqa: E402

RUN = "KAU_run1.out"
MACHINES = kstop.MACHINES
C = "~\x03"                                                             # CTRL+C
STOP = "!keymatrixdown 6 2; keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16; keymatrixup 6 2}"
UP2 = "~\x1e\x1e\r"                                                   # the cursor two rows up, Return
UNPLUG = "!unplug printerport"
P4 = ['10 PRINT "A"', '20 PRINT "B"', '30 PRINT "C"', '40 PRINT "D"']
LONG = '10 PRINT "' + "ABCDEFGHI." * 9 + '"'

# (the typed lines after CLS, what the case separates)
AUTO = [
    (["AUTO", "REM A", "REM B", C, "LIST"], "AUTO alone"),
    (["AUTO 55", "REM A", "REM B", C, "LIST"], "a start"),
    (["AUTO 100,5", "REM A", "REM B", C, "LIST"], "a start and a step"),
    (["AUTO ,7", "REM A", "REM B", C, "LIST"], "a step alone"),
    (["AUTO 20,", "REM A"], "a comma without a step, the first time"),
    (["AUTO 100,5", C, "AUTO 20,", "REM A", "REM B", C, "LIST"], "a comma without a step, after a step of 5"),
    (["AUTO 100,5", C, "AUTO 20", "REM A", "REM B", C, "LIST"], "no comma, after a step of 5"),
    (["AUTO 10,0", "PRINT 1"], "a step of 0"),
    (["AUTO 65530", "PRINT 1"], "a start past 65529"),
    (["AUTO 10,5,3", "PRINT 1"], "a third number"),
    (["10 REM OLD", "AUTO 5,5", "REM F", "REM S", C, "LIST"], "a line that exists"),
    (["10 REM OLD", "AUTO", "", "REM N", C, "LIST"], "Return on an empty line"),
    (["AUTO", "REM A", STOP, "LIST"], "CTRL+STOP"),
    (["AUTO 10:PRINT 7", "REM A", C, "PRINT 8"], "AUTO ends the line"),
    (["10 AUTO 100", '20 PRINT "Z"', "RUN", "REM X", C, "LIST"], "AUTO inside a program"),
    (["A=5", "AUTO", C, "PRINT A"], "the variables, nothing stored"),
    (["A=5", "AUTO", "REM A", C, "PRINT A"], "the variables, a line stored"),
    (["AUTO 65520,9", "REM A", "REM B", "PRINT 1"], "past the last line number"),
    (["10 REM A", "20 REM B", "LIST 20", "AUTO ."], "AUTO . after a LIST"),
    (["AUTO", "A=1E99", "REM B", C, "LIST"], "a line that cannot be stored"),
    (["AUTO", "~\b\b\b200 REM Z\r", "REM Y", C, "LIST"], "another number typed over it"),
    (["AUTO", "~\b\b\bPRINT 7\r", "PRINT 8"], "a command typed over it"),
    (["10 REM A", "AUTO 5,5", UP2, "REM Q", C, "CLS", "LIST"], "Return on a line higher up"),
]
LLIST = [
    (P4 + ["LLIST"], "LLIST alone"),
    (P4 + ["LLIST 20"], "one line"),
    (P4 + ["LLIST 15-35"], "a range whose ends do not exist"),
    (P4 + ["LLIST 20-"], "a range open at the top"),
    (P4 + ["LLIST -30"], "a range open at the bottom"),
    (P4 + ["LLIST 30-20"], "a reversed range"),
    (P4 + ["LLIST 25"], "a line that is not there"),
    (P4 + ["LLIST 10,30"], "a comma"),
    (P4 + ['LLIST 20:PRINT "Z"'], "LLIST ends the line"),
    (P4 + ["LLIST 20", "LIST ."], "LIST . after an LLIST"),
    (P4 + ['LLIST 20', 'PRINT "Z"'], "a PRINT after it"),
    (["10 A=5:STOP", "20 PRINT A", "RUN", "LLIST 20", "CONT"], "LLIST keeps the variables and CONT"),
    (["10 LLIST 20", '20 PRINT "B"', "RUN"], "LLIST inside a program stops it"),
    (["LLIST"], "LLIST with no program"),
    ([LONG, "LLIST"], "a line wider than the screen and than 80"),
    (["10 A=0.5:B=1.5D3:print C", "LLIST"], "numbers and words in the machine's spelling"),
    (['10 PRINT "A"', 'LPRINT "AB";', "LLIST"], "the printer in the middle of a line"),
    (['10 PRINT "A"', UNPLUG, "LLIST", STOP, "PRINT 1"], "no printer, then CTRL+STOP"),
]
GROUPS = {"AUTO": AUTO, "LLIST": LLIST}


def measure(job):
    """[{"scr", "paper"}] of some of a word's cases, on one machine"""
    who, group, cases = job
    lines = [["CLS"] + ls for ls, _ in cases]
    out = msxrun.sessions(dict(MACHINES)[who], lines, silent=2, limit=60)
    got = []
    for typed, s in zip(lines, out):
        if len(s.screens) != len(typed):
            raise SystemExit(f"kauto: {who} {typed}: {len(s.screens)} of {len(typed)} lines; {s.messages[-600:]}")
        rows = [" ".join(r.split()) for r in s.screens[-1]]
        got.append({"scr": [r for r in rows if r and not r.startswith("color auto")], "paper": s.printer.decode("latin-1") if group == "LLIST" else ""})
    return got


def everything(whos):
    """{(who, word): its cases}: AUTO's in a few starts of openMSX, LLIST's each with a start and a printer of its own"""
    jobs = [(w, g, cases[i:i + n]) for w in whos for g, cases in GROUPS.items() for n in [1 if g == "LLIST" else 6] for i in range(0, len(cases), n)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, g, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, g), []).extend(got)
    return out


def write(path, data, script=__file__):
    with open(path, "w") as f:
        f.write(f"# command: python3 probes/basic/spec/{os.path.basename(script)}\n" + json.dumps(data, indent=1) + "\n")


def read(path):
    with open(path) as f:
        return json.loads(f.read().split("\n", 1)[1])


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = read(run_file)
    for (who, group), got in everything(["zb"]).items():
        print(f"  live {os.path.basename(run_file)} {group}: zerobas {'as committed' if got == data[group][who] else 'CHANGED since the committed run'}")
        data[group][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    write(live, data)
    return live


def load(run=RUN):
    data = read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=g, id=f"KAU {g} {i}", kw=g, lines=ls, why=why, **data[g][who][i]) for g, cases in GROUPS.items() for i, (ls, why) in enumerate(cases)]
            for who in ("ref", "zb")}


def main(argv):
    got = everything([w for w, _ in MACHINES])
    data = {g: {w: got[w, g] for w, _ in MACHINES} for g in GROUPS}
    write(os.path.join(ROOT, "scratch", RUN), data)
    for g, cases in GROUPS.items():
        for i, (ls, why) in enumerate(cases):
            a, b = data[g]["ref"][i], data[g]["zb"][i]
            print(f"{g} {i:2d} {why}\n    ref {a}" + ("" if a == b else f"\n    zb  {b}   <<"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
