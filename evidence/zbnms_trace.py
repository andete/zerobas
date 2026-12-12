#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# zerobas main + a disk ROM: which of OUR main ROM's addresses run, and when, through omsx_repl.run_cases.
# Breakpoints only on zerobas main addresses, conditioned on [pc_in_slot 0] (main's slot): a hit is our code.
# Logs time and registers; never a stack word, never a byte of the disk ROM.
# usage: M=machine python3 zbnms_trace.py name,name [HEXADDR ...]   (env LINE: the typed line, default PRINT 1)
import os, sys
sys.path.insert(0, "probes/lib")
import omsx_repl, probe_tmp
syms = {}
for l in open("build/basic-reloc.sym"):
    p = l.split()
    if len(p) >= 3 and p[1] == "EQU": syms[p[0]] = int(p[2].rstrip("H"), 16)
bps = [(n, syms[n]) for n in sys.argv[1].split(",") if n] + [(x, int(x, 16)) for x in sys.argv[2:]]
out = probe_tmp.tmp("zbnms_trace.log")
if os.path.exists(out): os.remove(out)
dsk = probe_tmp.tmp("zbnms_trace.dsk"); open(dsk, "wb").write(open(os.environ.get("DSK", "disk/test720.dsk"), "rb").read())
pro = ("set ::zn 0; set ::zf [open {%s} w]; proc zh {t} { if {$::zn >= 3000} return; incr ::zn; "
       "puts $::zf [format {%%-20s t=%%7.3f af=%%04X bc=%%04X de=%%04X hl=%%04X ix=%%04X iy=%%04X} $t [machine_info time] [reg af] [reg bc] [reg de] [reg hl] [reg ix] [reg iy]]; binary scan [debug read_block memory 0xF567 20] H* b; puts $::zf [format {  BUF+9: %%s} $b]; flush $::zf }; " % out
       + os.environ.get("TCL", "") + "; " + "set ::arm %d; after time %s { set ::arm 1 }; " % (0 if os.environ.get("ARM") else 1, os.environ.get("ARM", "0"))
       + "".join(f"debug set_bp 0x{a:04X} {{$::arm && [pc_in_slot 0]}} {{ zh {t} }}; " for t, a in bps))
scr = omsx_repl.run_cases(os.environ.get("M", "ZB_NMS_1200"), [("direct", os.environ.get("LINE", "PRINT 1").split(" || "))],
                          batch=False, boot=14.0, diska=(None if os.environ.get("NODSK") else dsk), prologue=(pro,))[0] or ""
print(open(out).read() if os.path.exists(out) else "<NO HITS>", end="")
sl = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)] if "\n" not in scr else scr.splitlines()
print("-- screen --"); [print("| " + r) for r in sl if r.strip()]
