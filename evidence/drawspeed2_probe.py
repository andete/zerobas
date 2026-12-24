#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long the drawing statements take in SCREEN 5, in ms of emulated time: our MSX2 test machine next to an MSX2.

CLEAN-ROOM: black box: a BASIC program writes $E000 before and after; a watchpoint notes the times. (TIME itself misses
interrupts while a machine keeps them off.)

usage: drawspeed2_probe.py [MACHINE ...]
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CASES = [("empty loop", 200, "", ""), ("PSET", 200, "PSET(I,9),5", ""), ("PSET XOR", 200, "PSET(I,9),5,XOR", ""), ("POINT", 200, "A=POINT(I,9)", ""), ("LINE short", 200, "LINE(9,9)-(20,14)", ""),
         ("LINE long", 100, "LINE(0,I)-(255,99)", ""), ("LINE B", 100, "LINE(9,9)-(60,50),I/9,B", ""), ("LINE BF", 50, "LINE(9,9)-(60,50),I/5,BF", ""), ("PAINT box", 5, "PAINT(20,20),I+6,5", "LINE(9,9)-(110,110),5,B"),
         ("PAINT screen", 2, "PAINT(20,20),I+6", ""), ("CIRCLE 80", 5, "CIRCLE(128,106),80", ""), ("CIRCLE arc", 5, "CIRCLE(128,106),80,5,1,3", ""), ("CIRCLE radii", 5, "CIRCLE(128,106),80,5,-1,-3", ""),
         ("DRAW", 50, 'DRAW"BM99,99R9D9L9U9E5F5G5H5"', "")]
MACHINES = [a for a in sys.argv[1:] if not a.startswith("-")] or ["Philips_NMS_8250", "zerobas_MSX2_EU"]


def times(machine):
    log = probe_tmp.tmp(f"drawspeed2-{machine}.log")
    open(log, "w").close()
    pro = (f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line\n'
           'debug set_watchpoint write_mem 0xE000 {} { puts $::ds "$::wp_last_value [machine_info time]" }\n')
    progs = [("stored", ["CLEAR200,&HDFFF:COLOR15,4,4:SCREEN5:" + (pre or "A=0"), f"POKE&HE000,{2 * i + 1}", f"FOR I=1TO {n}:" + (op + ":" if op else "") + "NEXT", f"POKE&HE000,{2 * i + 2}",
                         'SCREEN0:PRINT"T=1"']) for i, (_, n, op, pre) in enumerate(CASES)]
    omsx_repl.run_cases(machine, progs, batch=False, step=20.0, prologue=(pro,))
    at = {int(a): float(b) for a, b in (x.split() for x in open(log)) if 1 <= int(a) <= 2 * len(CASES)}
    return [round((at[2 * i + 2] - at[2 * i + 1]) * 1000) if 2 * i + 2 in at and 2 * i + 1 in at else None for i in range(len(CASES))]


T = {m: times(m) for m in MACHINES}
print("# command: python3 evidence/drawspeed2_probe.py " + " ".join(MACHINES))
print(f"{'statement':14}" + "".join(f"{m[:20]:>22}" for m in MACHINES))
for i, (name, n, *_r) in enumerate(CASES):
    print(f"{name:14}" + "".join(f"{str(T[m][i]):>22}" for m in MACHINES))
