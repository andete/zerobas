#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long PLAY takes to read its strings, in ms of emulated time, and what PLAY(n) says on the statement right behind it: the reference and ours.

CLEAN-ROOM: black box: a BASIC program writes $E000 before and after; a watchpoint notes the times. A BEEP before each PLAY empties the
queues, and no string here fills one.

usage: playspeed_probe.py
"""
import multiprocessing
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CASES = [("empty loop", "A=0"), ("one note", 'PLAY"C"'), ("24 notes", 'PLAY"CDEFGABCDEFGABCDEFGABCDE"'), ("24 with a length", 'PLAY"' + "C16D16E16F16" * 6 + '"'), ("three voices", 'PLAY"CDEFGAB","CDEFGAB","CDEFGAB"'),
         ("settings", 'PLAY"T120O4L8V9S8M900T99O5L4V8"'), ("variables", 'PLAY"T=T;O=O;L=L;V=V;C"'), ("X", 'PLAY"XA$;XA$;XA$;"'), ("strings", "PLAYA$,A$,A$")]
READ = ['PLAY"L1CDEFGAB"', 'PLAY"","L1CDEFGAB"', 'PLAY"","","L1C"', 'PLAY"",""', 'PLAY"L1C","","L1C"']
MACHINES = ["Philips_VG_8020", "zerobas_MSX1_EU", "Philips_NMS_8250", "zerobas_MSX2_EU"]
N = 10


def run(machine):
    log = probe_tmp.tmp(f"playspeed-{machine}.log")
    open(log, "w").close()
    pro = (f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line\n'
           'debug set_watchpoint write_mem 0xE000 {} { puts $::ds "$::wp_last_value [machine_info time] [debug read memory 0xE001]" }\n')
    progs = [("stored", ["CLEAR200,&HDFFF:T=99:O=5:L=8:V=9:A$=\"CDEF\"", f"FOR I=1TO {N}:BEEP", f"POKE&HE000,{2 * i + 1}", op, f"POKE&HE000,{2 * i + 2}", "NEXT:BEEP:PRINT\"T=1\""]) for i, (_, op) in enumerate(CASES)]
    progs += [("stored", ["CLEAR200,&HDFFF", "BEEP:" + op, "A=PLAY(0)*8+PLAY(1)*4+PLAY(2)*2+PLAY(3):POKE&HE001,-A", f"POKE&HE000,{100 + i}", "BEEP:PRINT\"T=1\""]) for i, op in enumerate(READ)]
    omsx_repl.run_cases(machine, progs, batch=False, step=20.0, prologue=(pro,))
    spent, begun, says = {}, {}, {}
    for v, t, w in (x.split() for x in open(log)):
        v = int(v)
        if v >= 100:
            says[v - 100] = format(int(w), "04b")
        elif v % 2:
            begun[v] = float(t)
        elif v and v - 1 in begun:
            spent[v // 2 - 1] = spent.get(v // 2 - 1, 0) + float(t) - begun[v - 1]
    return spent, says


if __name__ == "__main__":
    with multiprocessing.get_context("fork").Pool(4) as pool:
        R = pool.map(run, MACHINES, chunksize=1)
    print("# command: python3 evidence/playspeed_probe.py")
    print(f"{'ms a PLAY':20}" + "".join(f"{m:>18}" for m in MACHINES))
    for i, (name, _) in enumerate(CASES):
        print(f"{name:20}" + "".join(f"{s.get(i, -1) * 1000 / N:18.2f}" for s, _ in R))
    print("PLAY(0) to PLAY(3) on the statement right behind, 1 = playing")
    for i, op in enumerate(READ):
        print(f"{op:20}" + "".join(f"{w.get(i, 'none'):>18}" for _, w in R))
