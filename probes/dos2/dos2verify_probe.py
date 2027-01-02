#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2verify_probe -- MSX-DOS 2: does VERIFY reach the disk driver, and in which order does the driver write and read back?

A BASIC program saves 16 KB with BSAVE: at the start (VERIFY is on then on a turbo R, as kernel 2.31 has it), after VERIFY (function 2Eh by $F37D) on, off and on again. The
commands that reach the disk chip are counted between the statements: W a sector written, r one read. Each machine has
zerobas's disk ROM as its driver; the kernel is zerobas's or, with --reference, 2.20's (the zerobas machine with the
cartridge `msxdos2`, which holds a maker's ROM).

CLEAN-ROOM: our own program, the published function 2Eh, the commands written to the disk chip's register while our own
disk ROM drives it. No byte of a ROM is read.

    python3 probes/dos2/dos2verify_probe.py --check            # the zerobas machines against the recorded lines
    python3 probes/dos2/dos2verify_probe.py --record           # measure and write them
    python3 probes/dos2/dos2verify_probe.py --reference        # kernel 2.20 on our driver
"""
import concurrent.futures as cf
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import basrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

OURS = ["zerobas_MSXTR_JP_DISK", "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"]
REFERENCE = "zerobas_MSX2_EU_DISK+msxdos2"
RECORD = os.path.join(ROOT, "evidence", "dos2verify_probe.out")
PROGRAM = """10 FOR I=0 TO 7:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA 1E,00,0E,2E,CD,7D,F3,C9
30 S$="as started":GOSUB 100
40 V=1:S$="VERIFY on":GOSUB 90
50 V=0:S$="VERIFY off":GOSUB 90
60 V=1:S$="VERIFY on again":GOSUB 90
70 LPRINT"END":END
90 POKE &HC001,V:A=USR(0)
100 OUT &H2E,1:BSAVE"W.BIN",&H8000,&HBFFF:OUT &H2E,2:LPRINT S$:RETURN
"""
TCL = """set ::dv_f [open {%s} w]
set ::dv_on 0
debug set_watchpoint write_io 0x2E {} {if {$::wp_last_value == 1} {puts $::dv_f "new"; set ::dv_on 1} else {set ::dv_on 0}; flush $::dv_f}
debug set_watchpoint write_mem 0x7FB8 {$::dv_on && ($::wp_last_value & 0xC0) == 0x80} {puts $::dv_f [expr {$::wp_last_value & 0x20 ? "W" : "r"}]}
"""


def one(machine):
    log = tempfile.mktemp(prefix="dos2verify_")
    a = basrun.run(PROGRAM, [machine], before=TCL % log, volume=True, limit=90)[machine]
    names = [x.strip() for x in a.printer if x.strip()]
    if names[-1:] != ["END"] or not os.path.exists(log):
        return machine, [f"NOT FINISHED: {a.error} {names[-1:]}"]
    out = []
    for name, part in zip(names, open(log).read().split("new\n")[1:]):
        runs = []
        for x in part.split():
            if runs and runs[-1][0] == x:
                runs[-1][1] += 1
            else:
                runs.append([x, 1])
        n = {k: sum(c for x, c in runs if x == k) for k in "Wr"}
        out.append(f"{name}: {n['W']} written, {n['r']} read; the longest stretch written {max([c for x, c in runs if x == 'W'] or [0])}, read {max([c for x, c in runs if x == 'r'] or [0])}")
    return machine, out


def main():
    machines = [REFERENCE] if "--reference" in sys.argv else OURS
    with cf.ThreadPoolExecutor(2) as ex:
        got = [x for m, lines in ex.map(one, machines) for x in ["== " + m] + lines]
    if "--record" in sys.argv:
        if any("NOT FINISHED" in x for x in got):
            print("\n".join(got))
            return 1
        with open(RECORD, "w") as f:
            f.write("# command: python3 probes/dos2/dos2verify_probe.py --record\n" + "\n".join(got) + "\n")
    print("\n".join(got))
    if "--check" in sys.argv:
        same = [x for x in open(RECORD).read().split("\n") if x and x[0] != "#"] == got
        print("dos2verify-probe:", "as recorded" if same else "🔴 DIFFERENT from evidence/dos2verify_probe.out")
        return not same
    return 0


if __name__ == "__main__":
    sys.exit(main())
