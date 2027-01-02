#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When BASIC calls H.READ (R, the prompt was printed) and H.MAIN (M, a line is about to be read) around the commands
that load a program. The answers below are the Philips VG-8020's (tape) and the National CF-3300's (disk).

  python3 probes/cartridge/hread_hmain_probe.py          zerobas against the answers
  python3 probes/cartridge/hread_hmain_probe.py --ref    the references against them

CLEAN-ROOM: typed BASIC lines, and breakpoints at the two published hook addresses in RAM ($FF07, $FF0C). No
reference ROM byte is read.
"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

# (the line typed, seconds until the next, what is called after it, the tape rewound first)
CAS = [
    ("10 REM", 3, "M"), ("20 REM", 3, "M"), ("30 REM", 3, "M"),
    ('CSAVE"X"', 14, "RM"), ('SAVE"CAS:Y"', 14, "RM"), ('BSAVE"CAS:Z",&HC000,&HC010', 16, "RM"),
    ('CLOAD"X"', 45, "M", 1), ('CLOAD?"X"', 45, "M", 1), ('LOAD"CAS:Y"', 45, "MMMMRM", 1),
    ('MERGE"CAS:Y"', 45, "MMMMRM", 1), ('BLOAD"CAS:Z"', 60, "RM", 1),
    ("NEW", 3, "RM"), ("10 PRINT 5:CLOAD:PRINT 6", 4, "M"), ("RUN", 45, "M", 1), ("LIST", 3, "RM"),
    ("CLOAD:PRINT 7", 45, "M", 1), ("10 REM X", 3, "M"), ("CLOAD?", 45, "RM", 1),
    ("PRINT 1", 3, "RM"), ("X", 3, "RM")]
DISK = [
    ("10 REM", 3, "M"), ('SAVE"X"', 6, "RM"), ('SAVE"Y",A', 6, "RM"), ('BSAVE"Z",&HC000,&HC010', 6, "RM"),
    ('LOAD"X"', 6, "RM"), ('LOAD"Y"', 6, "MMRM"), ('MERGE"Y"', 6, "MMRM"), ('BLOAD"Z"', 6, "RM"),
    # A: a line without a number. B: a blank line, and a last line with no end
    ('10 OPEN"A"FOR OUTPUT AS 1:PRINT#1,"10 REM":PRINT#1,"20 REM":PRINT#1,"PRINT 3":CLOSE', 3, "M"),
    ('20 OPEN"B"FOR OUTPUT AS 1:PRINT#1,"10 REM":PRINT#1,"":PRINT#1,"20 REM";:CLOSE', 3, "M"),
    ("RUN", 8, "RM"), ('MERGE"A"', 6, "MMMRM"), ('MERGE"B"', 6, "MMMMRM"), ('RUN"B"', 6, "MMMMRM"),
    ("PRINT 1", 3, "RM"), ("X", 3, "RM")]
RUNS = {False: [("zerobas_MSX1_EU", CAS), ("zerobas_MSX1_EU_DISK", DISK)],
        True: [("Philips_VG_8020", CAS), ("National_CF-3300", DISK)]}


def run(machine, rows):
    """[what was called after each typed line]"""
    stem = probe_tmp.tmp(f"hread_{machine}")
    out = ["set renderer none; set throttle off; set autoruncassettes off; set power on",
           'set ::g ""', "debug set_bp 0xFF07 {} {append ::g R}", "debug set_bp 0xFF0C {} {append ::g M}",
           "proc rw {} {cassetteplayer rewind; cassetteplayer play}"]
    argv = [os.environ.get("OPENMSX", "openmsx"), "-machine", machine]
    t = 12
    if rows is CAS:
        out.append(f"after time 5 {{cassetteplayer new {{{stem}.wav}}}}")
    else:
        shutil.copy(os.path.join(REPO, "disk", "empty720.dsk"), stem + ".dsk")
        argv += ["-diska", stem + ".dsk"]
        out.append('after time 6 {type "\\r"}')         # the date question
        t = 16
    for line, wait, _, *rewind in rows:
        if rewind:
            out.append(f"after time {t} rw")
        out.append(f'after time {t + .2} {{append ::g "\\n"}}')
        out.append(f"after time {t + .3} {{type {{{line}}}}}")
        out.append(f'after time {t + 1.3 + len(line) / 12} {{type "\\r"}}')
        t += wait + len(line) / 12 + 2
    out.append(f"after time {t} {{set f [open {{{stem}.txt}} w]; puts $f $::g; close $f; exit}}")
    with open(stem + ".tcl", "w") as f:
        f.write("\n".join(out) + "\n")
    if os.path.exists(stem + ".txt"):
        os.unlink(stem + ".txt")
    subprocess.run(omsx_preflight.guarded(argv + ["-script", stem + ".tcl"]), stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=600)
    with open(stem + ".txt") as f:
        return f.read().split("\n")[1:len(rows) + 1]


def main():
    runs = RUNS["--ref" in sys.argv[1:]]
    print("# command: python3 probes/cartridge/hread_hmain_probe.py" + (" --ref" if "--ref" in sys.argv[1:] else ""))
    bad = 0
    with ThreadPoolExecutor(2) as pool:
        for (machine, rows), got in zip(runs, pool.map(lambda r: run(*r), runs)):
            print(f"== {machine}")
            got += ["(nothing)"] * (len(rows) - len(got))
            for (line, _, want, *_), g in zip(rows, got):
                bad += g != want
                print(f"  {'ok  ' if g == want else 'FAIL'} {line:<88} {g}" + ("" if g == want else f"  want {want}"))
    print(f"H.READ / H.MAIN: {'PASS' if not bad else f'FAIL, {bad} rows'}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
