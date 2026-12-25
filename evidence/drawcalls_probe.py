#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which of the BIOS's published pixel calls BASIC makes for each drawing statement in SCREEN 2 and 3, how often, and how long it takes.

CLEAN-ROOM: black box: breakpoints on published main-ROM entries ($00D8-$0132) only, counted; a BASIC program writes $E000 before and after
the statement and a watchpoint notes the emulated time. No ROM byte is read. The times are taken in a run without the breakpoints' counts in between.

usage: drawcalls_probe.py [MACHINE ...]
"""
import multiprocessing
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CALLS = {0xFC: "RIGHTC", 0xFF: "LEFTC", 0x102: "UPC", 0x105: "TUPC", 0x108: "DOWNC", 0x10B: "TDOWNC", 0x10E: "SCALXY", 0x111: "MAPXYC", 0x114: "FETCHC", 0x117: "STOREC",
         0x11A: "SETATR", 0x11D: "READC", 0x120: "SETC", 0x123: "NSETCX", 0x126: "GTASPC", 0x129: "PNTINI", 0x12C: "SCANR", 0x12F: "SCANL", 0x4A: "RDVRM", 0x4D: "WRTVRM",
         0x56: "FILVRM", 0x50: "SETRD", 0x53: "SETWRT"}
BOX = "LINE(9,9)-(90,90),5,B"
CASES = [("PSET", "PSET(50,9),5", ""), ("PSET off the screen", "PSET(300,9),5", ""), ("PRESET", "PRESET(50,9)", ""), ("POINT", "A=POINT(50,9)", ""),
         ("LINE one pixel", "LINE(9,9)-(9,9)", ""), ("LINE flat, 100", "LINE(9,9)-(108,9)", ""), ("LINE down, 100", "LINE(9,9)-(9,108)", ""), ("LINE to the left", "LINE(108,9)-(9,9)", ""),
         ("LINE slope, 100x10", "LINE(9,9)-(108,18)", ""), ("LINE steep, 10x100", "LINE(9,9)-(18,108)", ""), ("LINE up right", "LINE(9,108)-(108,9)", ""), ("LINE down left", "LINE(108,9)-(9,108)", ""),
         ("LINE clipped", "LINE(-50,50)-(300,60)", ""), ("LINE B 50x40", "LINE(9,9)-(58,48),5,B", ""), ("LINE BF 50x40", "LINE(9,9)-(58,48),5,BF", ""), ("LINE BF backwards", "LINE(58,48)-(9,9),5,BF", ""),
         ("CIRCLE 40", "CIRCLE(128,96),40", ""), ("CIRCLE 80", "CIRCLE(128,96),80", ""), ("CIRCLE arc", "CIRCLE(128,96),40,5,1,3", ""), ("CIRCLE radii", "CIRCLE(128,96),40,5,-1,-3", ""),
         ("CIRCLE flat", "CIRCLE(128,96),40,5,,,.5", ""), ("CIRCLE off the edge", "CIRCLE(10,10),40", ""),
         ("PAINT box", "PAINT(20,20),5", BOX), ("PAINT screen", "PAINT(20,20),6", ""), ("PAINT ring", "PAINT(128,96),5,5", "CIRCLE(128,96),40,5"),
         ("DRAW R9", 'DRAW"R9"', "PSET(99,99)"), ("DRAW box", 'DRAW"BM99,99R9D9L9U9"', ""), ("DRAW diagonal", 'DRAW"E9"', "PSET(99,99)"), ("DRAW nothing", 'DRAW""', ""),
         ("PRINT#1 a letter", 'PRINT#1,"A";', 'OPEN"GRP:"AS#1:PSET(50,50)'), ("PRINT#1 a blank", 'PRINT#1," ";', 'OPEN"GRP:"AS#1:PSET(50,50)')]
MACHINES = [a for a in sys.argv[1:] if not a.startswith("-")] or ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX"]


def run(machine, mode, count):
    log = probe_tmp.tmp(f"drawcalls-{machine}-{mode}-{count}.log")
    open(log, "w").close()
    pro = f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line; set ::on 0; array set ::k {{}}\n'
    pro += ('debug set_watchpoint write_mem 0xE000 {} { set v $::wp_last_value; if {$v>=1 && $v<=%d} { if {$v&1} { array unset ::k; set ::on 1 } else { set ::on 0 }\n'
            ' puts $::ds "$v [machine_info time] [array get ::k]" } }\n' % (2 * len(CASES)))
    if count:
        for a, n in CALLS.items():
            pro += 'debug set_bp 0x%04X {[pc_in_slot 0]} { if {$::on} { incr ::k(%s) } }\n' % (a, n)
    progs = [("stored", [f"COLOR15,4,4:SCREEN{mode}:" + (pre or "A=0"), f"POKE&HE000,{2 * i + 1}:{op}:POKE&HE000,{2 * i + 2}", 'CLOSE:SCREEN0:PRINT"T=1"']) for i, (_, op, pre) in enumerate(CASES)]
    omsx_repl.run_cases(machine, progs, batch=False, step=25.0, prologue=(pro,))
    at = {}
    for x in open(log):
        f = x.split()
        at[int(f[0])] = (float(f[1]), dict(zip(f[2::2], f[3::2])))
    out = []
    for i in range(len(CASES)):
        a, b = at.get(2 * i + 1), at.get(2 * i + 2)
        out.append(((b[0] - a[0]) * 1000, b[1]) if a and b else None)
    return out


if __name__ == "__main__":
    print("# command: python3 evidence/drawcalls_probe.py " + " ".join(MACHINES))
    print("# ms of emulated time for the statement alone, and the published calls it made (count)")
    jobs = [(m, mode, count) for m in MACHINES for mode in (2, 3) for count in (True, False)]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        R = dict(zip(jobs, pool.starmap(run, jobs, chunksize=1)))
    for mode in (2, 3):
        for i, (name, _o, _p) in enumerate(CASES):
            print(f"\nSCREEN {mode}: {name}")
            for m in MACHINES:
                t, c = R[m, mode, False][i], R[m, mode, True][i]
                print(f"   {m:20} " + (f"{t[0]:9.2f} ms  " if t else "       no answer  ") + (" ".join(f"{n}:{c[1][n]}" for n in CALLS.values() if n in c[1]) if c else "no answer"))
