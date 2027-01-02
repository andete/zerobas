#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CIRCLE's radius lines, last point and default shape, and POINT in every mode, on MSX1: video memory and the graphics cells.

CLEAN-ROOM: black box: a BASIC program runs the statement and writes $E000; the emulator then notes the error number that the
program poked, $FCB3-$FCBA (GXPOS, GYPOS, GRPACX, GRPACY), POINT's value, and a checksum of the video memory
that SCREEN 2 and 3 draw in.

usage: circgrp1_probe.py [--check MACHINE | MACHINE ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CIRCLES = ("20,5,-1,-3", "20,5,-5,-4", "20,5,-1", "20,5,,-3", "20,16", "20,5,-2,-2", "20,5,-1.5,-1.6", "20", "20,5,-1,-3,.3")
T = [(f"SCREEN{m}:PSET(200,100),7{p}", f"CIRCLE(50,50),{c}") for m in (2, 3) for p in ("", ":LINE(30,30)-(70,70),9,B") for c in CIRCLES]
T += [(f"SCREEN{m}:PSET(200,100),7", t) for m in (2, 3) for t in ("LINE(10,20)-(50,60),5", "LINE(50,60)-(11,21),5", "LINE(50,60)-(311,21),5,B", 'DRAW"A0S4BM51,62C5R9"', 'DRAW"BM51,62U9"', 'DRAW"BM51,62M300,300"', 'DRAW"BM50,50M20,99"', 'DRAW"BM50,50"', "PSET(51,62)", "LINE(40,50)-(60,70),7,B:PAINT(51,62),7")]
T += [(f"SCREEN{m}:PSET(200,100),7", f"A=POINT({x})") for m in (2, 3) for x in ("200,100", "5,5", "5,192", "-1,5", "256,5")]
T += [(f"SCREEN{m}", f"A=POINT({x})") for m in (0, 1) for x in ("5,5", "300,5", "5,200")]
T += [(f"SCREEN2:POKE&HF40E,{a}:POKE&HF40D,{b}:POKE&HF40C,{c}:POKE&HF40B,{d}", "CIRCLE(50,50),20,5") for a, b, c, d in ((0, 64, 1, 0), (2, 0, 0, 128), (1, 255, 0, 9), (1, 0, 0, 128), (0, 255, 0, 9), (1, 0, 0, 0), (0, 0, 1, 0))]


def run(machine):
    log = probe_tmp.tmp(f"circgrp1-{machine}.log")
    open(log, "w").close()
    pro = (f'set ::cg [open "{log}" a]; fconfigure $::cg -buffering line\n'
           'debug set_watchpoint write_mem 0xE000 {$::wp_last_value>0} { set n [lindex {0 0 0x3800 0x600} [debug read memory 0xFCAF]]; set v [debug read_block VRAM 0 [expr {$n ? $n : 1}]]; binary scan [debug read_block memory 0xFCB3 8] H* g\n'
           ' binary scan [debug read_block memory 0xE001 2] H* e; puts $::cg "$::wp_last_value $e $g [format %08X [zlib crc32 $v]]" }\n')
    progs = [("stored", ["CLEAR200,&HDFFF:COLOR15,4,4:A=7:POKE&HE001,0:ON ERROR GOTO 50", f"{s}", t, f"GOTO 60", "POKE&HE001,ERR:RESUME 60",
                         f"POKE&HE002,A+1:POKE&HE000,{i + 1}", 'SCREEN0:PRINT"T=1"']) for i, (s, t) in enumerate(T)]
    omsx_repl.run_cases(machine, progs, batch=False, step=12.0, prologue=(pro,))
    got = {int(x.split()[0]): " ".join(x.split()[1:]) for x in open(log) if len(x.split()) == 4}
    return [got.get(i + 1, "no answer") for i in range(len(T))]


def main():
    args = sys.argv[1:]
    out = os.path.join(HERE, "..", "..", "evidence", "circgrp1_probe.out")
    if args[:1] == ["--check"]:
        want = [x.rstrip("\n").split(" | ")[1] for x in open(out) if x.startswith("SCREEN")]
        got = run(args[1])
        bad = [(t, w, g) for t, w, g in zip(T, want, got) if w != g]
        for (s, t), w, g in bad: print(f"{s}|{t}\n   {w}\n   {g}")
        print(f"RESULT: {len(T)} lines on {args[1]}, {len(bad)} differ from the VG-8020")
        return bool(bad) or len(want) != len(T)
    R = {m: run(m) for m in args}
    print("# command: python3 probes/basic/circgrp1_probe.py " + " ".join(args))
    print("# the error number and POINT's value + 1 (hex); GXPOS, GYPOS, GRPACX, GRPACY; a checksum of video memory -- per machine")
    for i, (s, t) in enumerate(T): print(f"{s}:{t} | " + " | ".join(R[m][i] for m in args))


sys.exit(main())
