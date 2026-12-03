#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC (2026-12-03, Joost: "measure and comply only"): WHEN does a reference disk ROM print its banner line
(`Disk BASIC version 1.0`), relative to BASIC's own banner, and which hook cell is BASIC entering around it? A
breakpoint on each start-up hook CELL (RAM, the MSX2 TH hook table -- the cell's address only, never where it leads)
logs the machine time and whether "Bytes free" / "Disk BASIC" are already on the screen (VRAM name table, MSX1 screen 0).
Black box: no reference ROM byte, no reference PC.
    python3 -u scratchpad/xbanner.py [--ext Philips_NMS_1200] [--machine Philips_VG_8020]"""
import argparse
import os
import subprocess
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="Philips_VG_8020")
ap.add_argument("--ext", default="Philips_NMS_1200")
ap.add_argument("--disk", default="disk/test720.dsk")
a = ap.parse_args()
HOOKS = {"RUNC": 0xFECB, "STKE": 0xFEDA, "CLEA": 0xFED0, "LOPD": 0xFED5, "ISFL": 0xFEDF, "READ": 0xFF07,
         "INIP": 0xFDC7, "MAIN": 0xFF0C, "FINI": 0xFEE4, "ERRP": 0xFEFD, "PHYD": 0xFFA7, "FORM": 0xFFAC}
tmp = tempfile.mkdtemp(prefix="xbanner_")
dsk, tcl, out = (os.path.join(tmp, n) for n in ("a.dsk", "s.tcl", "o.txt"))
if a.disk:
    open(dsk, "wb").write(open(a.disk, "rb").read())
lines = ["set renderer none", "set sound_driver null", "set throttle off", f'set ::f [open "{out}" w]',
         "proc ::scr {} { set v [debug read_block VRAM 0 960]; "
         "return \"bytesfree=[expr {[string first {Bytes free} $v] >= 0}] diskbasic=[expr {[string first {Disk BASIC} $v] >= 0}]\" }"]
# (A RAM-dump mode was here and was REMOVED 2026-12-03: pointed at a reference disk ROM's own claimed RAM it printed
# bytes of its RAM-resident code -- against the clean room. Diff work-area CELLS by name only, never a claim area.)
lines.append('proc ::pokev {ad v} { if {[string match INC* $v]} { set n [string range $v 3 end]; '
             'debug write memory $ad [expr {([debug read memory $ad] + $n) & 255}] } else { debug write memory $ad [expr 0x$v] } }')
spw = os.environ.get("XBANNER_SP")                      # at each H.TIMI in the window: SP, STKTOP ($F674), SAVSTK ($F6B1)
if spw:
    t0, t1 = (float(x) for x in spw.split(","))
    lines.append(f'debug set_bp 0xFD9F {{[machine_info time] > {t0} && [machine_info time] < {t1}}} '
                 '{puts $::f "SP [format %04X [reg SP]] STKTOP [format %02X%02X [debug read memory 0xF675] [debug read memory 0xF674]] '
                 'SAVSTK [format %02X%02X [debug read memory 0xF6B2] [debug read memory 0xF6B1]] '
                 'KEYI0 [format %02X [debug read memory 0xFD9A]] TIMI0 [format %02X [debug read memory 0xFD9F]] '
                 'HIMEM [format %02X%02X [debug read memory 0xFC4B] [debug read memory 0xFC4A]] t=[machine_info time] [::scr]"}')
poke = os.environ.get("XBANNER_POKE")                   # "T,ADDR,VAL[;...]": at the first H.TIMI after machine time T, poke
if poke:                                                 # a work-area cell (an experiment: does the line come earlier?)
    for k, item in enumerate(poke.split(";")):
        t, ad, v = item.split(",")
        lines.append(f'set ::pk{k} 0')
        lines.append(f'debug set_bp 0xFD9F {{$::pk{k} == 0 && [machine_info time] > {t}}} '
                     f'{{set ::pk{k} 1; ::pokev 0x{ad} {v}; puts $::f "POKE {ad}={v} t=[machine_info time] [::scr]"}}')
# BASIC's file table (work-area RAM, MSX2 TH: FILTAB $F860 -> the FCB pointers) and each FCB's first 5 bytes (mode ..
# device, data in BASIC's file area -- not code; a pointer below $8000 is NOT followed: pages 0/1 can be a ROM, and on
# 2026-12-03 a stale FILTAB led into the reference disk ROM's page 1 -- 10 bytes printed, scrubbed), plus the PPI port C ($AA: bit 4 = cassette motor off)
lines.append('proc ::fcbs {} { set ft [expr {[debug read memory 0xF860] + 256*[debug read memory 0xF861]}]; set r "FILTAB=[format %04X $ft]"; '
             'for {set i 0} {$i < 2} {incr i} { set p [expr {[debug read memory [expr {$ft+2*$i}]] + 256*[debug read memory [expr {$ft+2*$i+1}]]}]; '
             'append r " F$i@[format %04X $p]="; if {$p < 0x8000 || $p > 0xFFFB} { append r "(not read: page 0/1 / wraps)"; continue }; '
             'for {set j 0} {$j < 5} {incr j} { append r [format %02X [debug read memory [expr {($p+$j)&0xFFFF}]]] } }; '
             'append r " AA=[format %02X [debug read ioports 0xAA]]"; return $r }')
ap2 = os.environ.get("XBANNER_ALL")                     # every hook cell $FDA4..$FFC9 (not KEYI / TIMI), window only
if ap2:
    t0, t1 = (float(x) for x in ap2.split(","))
    for addr in range(0xFD9A, 0xFFCA, 5):
        lines.append(f'debug set_bp 0x{addr:04X} {{[machine_info time] > {t0} && [machine_info time] < {t1}}} '
                     f'{{puts $::f "HOOK {addr:04X} A=[format %02X [reg A]] SP=[format %04X [reg SP]] [::fcbs] t=[machine_info time] [::scr]"}}')
gap = os.environ.get("XBANNER_GAP")                     # "T0,T1,OURSLOT": every 0.25 s, SP + the page-1/0 slots; the PC
if gap:                                                  # ONLY when page 1 is OUR cartridge's slot (our own code; a host /
    g0, g1, gs = gap.split(",")                          # reference PC is never recorded -- clean room)
    lines.append('proc ::samp {} { set a8 [debug read ioports 0xA8]; set p0 [expr {$a8 & 3}]; set p1 [expr {($a8 >> 2) & 3}]; '
                 f'set pc [reg PC]; set w "host"; if {{$pc >= 0x4000 && $pc < 0x8000 && $p1 == {gs}}} {{ set w [format "ours PC=%04X" $pc] }}; '
                 'puts $::f "GAP SP=[format %04X [reg SP]] [::fcbs] P0=$p0 P1=$p1 IFF=[reg iff] $w t=[machine_info time]" }')
    lines.append('after time 1 { puts $::f "SLOTMAP [string map {\\n { | }} [slotmap]]" }')
    t = float(g0)
    while t < float(g1):
        lines.append(f'after time {t:.2f} ::samp')
        t += 0.25
else:
    for name, addr in HOOKS.items():
        lines.append(f'debug set_bp 0x{addr:04X} {{}} {{puts $::f "HOOK {name} t=[machine_info time] [::scr]"}}')
lines += [f'after time {os.environ.get("XBANNER_RET", "12")} {{ type "\\r" }}',
          'after time 25 { puts $::f "END t=[machine_info time] [::scr]"; close $::f; exit }']
open(tcl, "w").write("\n".join(lines) + "\n")
subprocess.run(["/opt/homebrew/bin/openmsx", "-machine", a.machine] + (["-ext", a.ext] if a.ext else []) +
               (["-diska", dsk] if a.disk else []) + ["-script", tcl], capture_output=True, timeout=300)
seen = []
for ln in open(out).read().splitlines():
    key = ln.split(" t=")[0] + ln.split("]")[-1] if False else ln
    seen.append(ln)
# collapse repeats of the same hook with the same screen state
last = None
for ln in seen:
    sig = (ln.split(" t=")[0], ln.split(" ", 2)[-1])
    if sig != last:
        print(ln)
    last = sig
