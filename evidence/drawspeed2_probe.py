#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long the drawing statements take in SCREEN 2 and 3 on an MSX1 and in SCREEN 5 on an MSX2, in ms of emulated time: the reference and ours.

CLEAN-ROOM: black box: a BASIC program writes $E000 before and after; a watchpoint notes the times. (TIME itself misses
interrupts while a machine keeps them off.)

usage: drawspeed2_probe.py
"""
import multiprocessing
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CASES = [("empty loop", 200, "", ""), ("PSET", 200, "PSET(I,9),5", ""), ("PSET XOR", 200, "PSET(I,9),5,XOR", ""), ("POINT", 200, "A=POINT(I,9)", ""), ("LINE short", 200, "LINE(9,9)-(20,14)", ""),
         ("LINE long", 100, "LINE(0,I)-(255,99)", ""), ("LINE B", 100, "LINE(9,9)-(60,50),I/9,B", ""), ("LINE BF", 50, "LINE(9,9)-(60,50),I/5,BF", ""), ("PAINT box", 5, "PAINT(20,20),I+6,5", "LINE(9,9)-(110,110),5,B"),
         ("PAINT screen", 2, "PAINT(20,20),I+6", ""), ("PAINT 1 box", 1, "PAINT(20,20),5", "LINE(9,9)-(110,110),5,B"), ("PAINT 1 circle", 1, "PAINT(128,106),5", "CIRCLE(128,106),80,5"),
         ("PAINT 1 screen", 1, "PAINT(20,20),6", ""), ("CIRCLE 80", 5, "CIRCLE(128,106),80", ""), ("CIRCLE arc", 5, "CIRCLE(128,106),80,5,1,3", ""), ("CIRCLE radii", 5, "CIRCLE(128,106),80,5,-1,-3", ""),
         ("DRAW", 50, 'DRAW"BM99,99R9D9L9U9E5F5G5H5"', ""),
         ("PUT SPRITE", 200, "PUT SPRITE 3,(I,I),7,5", ""), ("SPRITE$=", 200, "SPRITE$(1)=A$", 'A$="abcdefgh"'), ("=SPRITE$", 200, "A$=SPRITE$(1)", ""), ("SPRITE$= 32", 200, "SPRITE$(1)=A$", 'SCREEN,2:A$=STRING$(32,"a")'),
         ("VDP(7)=", 200, "VDP(7)=4", ""), ("=VDP(7)", 200, "A=VDP(7)", ""), ("BASE(12)=", 200, "BASE(12)=0", ""), ("=BASE(12)", 200, "A=BASE(12)", "")]
PAIRS = [(2, "Philips_VG_8020", "zerobas_MSX1_EU"), (3, "Philips_VG_8020", "zerobas_MSX1_EU"), (5, "Philips_NMS_8250", "zerobas_MSX2_EU")]
ONCE = ("PAINT 1 box", "PAINT 1 circle", "PAINT 1 screen")
SKIP = {2: ("PSET XOR", "PAINT box", "PAINT screen"), 3: ("PSET XOR",) + ONCE, 5: ONCE}      # no operation on MSX1; SCREEN 2 fills up to one colour only


def times(screen, machine):
    log = probe_tmp.tmp(f"drawspeed2-{screen}-{machine}.log")
    open(log, "w").close()
    pro = (f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line\n'
           'debug set_watchpoint write_mem 0xE000 {} { puts $::ds "$::wp_last_value [machine_info time]" }\n')
    progs = [("stored", ["CLEAR200,&HDFFF:COLOR15,4,4:SCREEN" + str(screen) + ":" + (pre or "A=0"), f"POKE&HE000,{2 * i + 1}", f"FOR I=1TO {n}:" + (op + ":" if op else "") + "NEXT", f"POKE&HE000,{2 * i + 2}",
                         'SCREEN0:PRINT"T=1"']) for i, (name, n, op, pre) in enumerate(CASES) if name not in SKIP[screen]]
    omsx_repl.run_cases(machine, progs, batch=False, step=20.0, prologue=(pro,))
    at = {int(a): float(b) for a, b in (x.split() for x in open(log)) if 1 <= int(a) <= 2 * len(CASES)}
    return [round((at[2 * i + 2] - at[2 * i + 1]) * 1000) if 2 * i + 2 in at and 2 * i + 1 in at else None for i in range(len(CASES))]


if __name__ == "__main__":
    jobs = [(s, m) for s, *ms in PAIRS for m in ms]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        T = dict(zip(jobs, pool.starmap(times, jobs, chunksize=1)))
    print("# command: python3 evidence/drawspeed2_probe.py")
    for s, ref, ours in PAIRS:
        print(f"\nSCREEN {s:<8}{ref:>18}{ours:>18}   ours / the reference")
        for i, (name, *_r) in enumerate(CASES):
            if name not in SKIP[s]:
                a, b = T[s, ref][i], T[s, ours][i]
                print(f"{name:15}{a!s:>18}{b!s:>18}   {b / a:.2f}" if a and b else f"{name:15}{a!s:>18}{b!s:>18}")
