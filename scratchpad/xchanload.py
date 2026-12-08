#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN, the LOAD-only piece (2026-12-04, for D-FOREIGNBASIC's AUTOEXEC): which channel hooks a LOAD of a
disk file enters on MS-BASIC, in what order, with what registers -- on the reference (the VG-8020 + NMS 1200) and on
the VG-8020 + ours (which stops at "Internal error" past H.GETP).

A breakpoint on each hook CELL of the MSX2 TH table from H.GETP ($FE4E) to H.GEND ($FEC6), plus H.ERRP ($FEFD) --
cells are RAM, executed, never read as code -- logs AF / BC / DE / HL / IX / IY / SP, PTRFIL ($F864) and, when they
point at RAM >= $8000, 8 bytes at HL and at PTRFIL (a file block). With --exits, also the cell's own RET (cell + 4,
RAM too): a handler that returns normally comes back through it, so that line ("<NAME") is its exit state. NO stack word is read (one may be a reference PC);
no address below $8000 is read. Capped at 160 entries per run.
A --line may hold several typed lines separated by " || " (a program line, then the statement under test).
Usage: python3 -u scratchpad/xchanload.py [--machine M ...] [--line 'LOAD"AUTO.BAS"'] ..."""
import argparse
import os
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

NAMES = ["GETP", "SETF", "NOFO", "NULO", "NTFL", "MERG", "SAVE", "BINS", "BINL", "FILE", "DGET", "FILO", "INDS",
         "RSLF", "SAVD", "LOC", "LOF", "EOF", "FPOS", "BAKU", "PARD", "NODE", "POSD", "DEVN", "GEND"]
CELLS = {0xFE4E + 5 * i: n for i, n in enumerate(NAMES)}
CELLS[0xFEFD] = "ERRP"

ap = argparse.ArgumentParser()
ap.add_argument("--machine", action="append", default=[])
ap.add_argument("--line", action="append", default=[])
ap.add_argument("--step", type=float, default=6.0)
ap.add_argument("--exits", action="store_true")
a = ap.parse_args()
machines = a.machine or ["REF_VG_8020_NMS_1200", "ZB_FOREIGN_VG_8020"]
lines = a.line or ['LOAD"AUTO.BAS"']

for m in machines:
    for ln in lines:
        tag = f"{m}_{abs(hash(ln)) % 10000}"
        img = bytearray(open(os.path.join(REPO, "disk", "test720.dsk"), "rb").read())
        fat12_add(img, "AUTO", "BAS", b'10 PRINT "AUTO";FRE(0)\r\n20 PRINT "TWO"\r\n\x1a')
        dsk = probe_tmp.tmp(f"xchanload_{tag}.dsk")
        open(dsk, "wb").write(img)
        out = probe_tmp.tmp(f"xchanload_{tag}.log")
        if os.path.exists(out):
            os.remove(out)
        conds = "".join(f"debug set_condition {{[reg PC] == 0x{c:04X} && $::armed}} {{ hk {n} }}; "
                        for c, n in CELLS.items())
        if a.exits:
            conds += "".join(f"debug set_condition {{[reg PC] == 0x{c + 4:04X} && $::armed}} {{ hk <{n} }}; "
                             for c, n in CELLS.items())
        pro = (f"set ::armed 0; set ::n 0; set ::hf [open {{{out}}} w]; "
               "proc rw {a} { return [expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]}] }; "
               "proc ram8 {a} { if {$a < 0x8000 || $a > 0xFFF7} { return - }; set s {}; "
               "for {set i 0} {$i < 8} {incr i} { append s [format %02X [debug read memory [expr {$a + $i}]]] }; "
               "return $s }; "
               "proc hk {n} { if {$::n >= 160} { return }; incr ::n; set hl [reg HL]; set pf [rw 0xF864]; "
               "puts $::hf \"$n AF=[format %04X [reg AF]] BC=[format %04X [reg BC]] DE=[format %04X [reg DE]] "
               "HL=[format %04X $hl] IX=[format %04X [reg IX]] IY=[format %04X [reg IY]] SP=[format %04X [reg SP]] "
               "PTRFIL=[format %04X $pf] (HL)=[ram8 $hl] (PTRFIL)=[ram8 $pf]\"; flush $::hf }; "
               + conds + "after time 16 { set ::armed 1 }")
        scr = omsx_repl.run_cases(m, [("direct", ln.split(" || ") + ["LIST"])], batch=False, reset=("", "SCREEN 0:WIDTH 40", "CLS"),
                                  boot=14.0, step=a.step, diska=dsk, prologue=(pro,))[0] or ""
        rows = [r.rstrip() for r in open(out)] if os.path.exists(out) else []
        print(f"== {m}  {ln}: {len(rows)} hook entries")
        for r in rows:
            print("  " + r)
        print("  -- screen --")
        sl = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)] if "\n" not in scr else scr.splitlines()
        for r in sl:
            if r.strip():
                print("  | " + r)
