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
# the first byte of a few hook CELLS (RAM, the MSX2 TH hook table: $F7 = claimed by a CALLF stub, $C9 = a bare RET;
# never followed): H.KEYI, H.TIMI, H.CHPU, H.RUNC, H.STKE, $FF9D
lines.append('proc ::cells {} { set r ""; foreach a {0xFD9A 0xFD9F 0xFDA4 0xFECB 0xFEDA 0xFF9D} { append r [format %02X [debug read memory $a]] }; return $r }')
# XBANNER_BUFW: every WRITE to BUF+10 .. +13 ($F568..$F56B): time, SP, IFF, the value -- never the PC
if os.environ.get("XBANNER_BUFW"):
    lines.append('debug set_watchpoint write_mem {0xF568 0xF56B} {} {puts $::f "BUFW t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff] '
                 'addr=[format %04X $::wp_last_address] val=[format %02X $::wp_last_value] [::scr]"}')
# XBANNER_WAW "T0,T1": every WRITE to the work area $F39A..$FD99 (MSX2 TH work area -- NOT the inter-slot code at
# $F380..$F399, NOT the hooks, NOT the stack page) in the window: address, value, time, SP, IFF -- never the PC
waw = os.environ.get("XBANNER_WAW")
if waw:
    w0, w1 = (float(x) for x in waw.split(","))
    lines.append(f'debug set_watchpoint write_mem {{0xF39A 0xFD99}} {{[machine_info time] > {w0} && [machine_info time] < {w1}}} '
                 '{puts $::f "WAW t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff] '
                 'addr=[format %04X $::wp_last_address] val=[format %02X $::wp_last_value]"}')
# XBANNER_STKW "T0,T1,LO,HI": every WRITE into the stack range LO..HI in the window -- address, time, SP, IFF ONLY.
# The VALUE IS NEVER LOGGED: in a stack it is a return address, i.e. a PC (clean room).
stkw = os.environ.get("XBANNER_STKW")
if stkw:
    s0, s1, lo, hi = stkw.split(",")
    lines.append(f'debug set_watchpoint write_mem {{0x{lo} 0x{hi}}} {{[machine_info time] > {s0} && [machine_info time] < {s1}}} '
                 '{puts $::f "STKW t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff] addr=[format %04X $::wp_last_address] [::scr]"}')
# XBANNER_STKR "T0,T1,LO,HI": every READ of the stack range LO..HI in the window -- address, time, SP, IFF ONLY.
# Like STKW: the VALUE (a return address, a PC) is never logged (clean room).
stkr = os.environ.get("XBANNER_STKR")
if stkr:
    r0, r1, rlo, rhi = stkr.split(",")
    lines.append(f'debug set_watchpoint read_mem {{0x{rlo} 0x{rhi}}} {{[machine_info time] > {r0} && [machine_info time] < {r1}}} '
                 '{puts $::f "STKR t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff] addr=[format %04X $::wp_last_address] [::scr]"}')
# XBANNER_TARGET "T0,T1,ADDR": JOOST'S RULING 2026-12-03 -- the ONE call target of the reference's hand-over into the
# HOST's BASIC may be recorded (a platform interface fact), on these terms: exactly one value; only if the page it lies
# in is mapped to slot 0 (the main ROM) per port $A8; never the bytes there, no stepping, no trace, never the return
# address pushed at ADDR (that one points into the reference disk ROM). A write to ADDR at SP == ADDR in the window
# arms a one-shot condition; the first instruction fetched from a slot-0 page < $8000 is logged, then it disarms.
# If that is the documented CALSLT ($001C) or CALBAS ($0159), the target is its documented IX argument; RST $30 (CALLF) carries the
# target inline in ROM -- then nothing more is read.
tgt = os.environ.get("XBANNER_TARGET")
if tgt:
    g0, g1, gad = tgt.split(",")
    lines.append("set ::arm 0; set ::done 0")
    lines.append(f'debug set_watchpoint write_mem 0x{gad} {{$::done == 0 && [reg SP] == 0x{gad} && [machine_info time] > {g0} && [machine_info time] < {g1}}} '
                 '{set ::arm 1; puts $::f "ARMED t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff]"}')
    lines.append('debug set_condition {$::arm == 1 && [reg PC] < 0x8000 && (([debug read ioports 0xA8] >> (2*([reg PC] >> 14))) & 3) == 0} '
                 '{set ::arm 0; set ::done 1; set pc [reg PC]; set a8 [format %02X [debug read ioports 0xA8]]; '
                 'if {$pc == 0x1C || $pc == 0x159} { puts $::f "TARGET via [expr {$pc == 0x1C ? {CALSLT} : {CALBAS}}](IX)=[format %04X [reg IX]] SP=[format %04X [reg SP]] IFF=[reg iff] A8=$a8 t=[machine_info time]" } '
                 'elseif {$pc == 0x30} { puts $::f "TARGET via CALLF (inline, not read) SP=[format %04X [reg SP]] A8=$a8 t=[machine_info time]" } '
                 'else { puts $::f "TARGET PC=[format %04X $pc] SP=[format %04X [reg SP]] IFF=[reg iff] A8=$a8 t=[machine_info time] [::scr]" }}')
# XBANNER_HANDBACK "T0,T1,ADDR": JOOST'S SECOND RULING 2026-12-03 ("yes"): the ONE entry by which the reference hands
# BUF back to the HOST's BASIC after its line, on the same terms (one value; a slot-0 page only; no bytes, no stepping,
# no trace, no return address). Armed by the READ of ADDR at SP == ADDR+2 in the window (the reference's own
# continuation popped, the stack empty). Then the first slot-0 fetch: a documented BIOS jump-table entry (< $0160) is
# logged by ADDRESS only and NOT taken -- the probe waits until SP is back above it (that call / interrupt returned) and
# re-arms; CALSLT / CALBAS give their documented IX argument; anything else is the hand-back entry. One value, disarm.
hb = os.environ.get("XBANNER_HANDBACK")
if hb:
    h0, h1, had = hb.split(",")
    hsp = int(had, 16) + 2
    lines.append("set ::harm 0; set ::hdone 0; set ::hwait -1; set ::hbios 0")
    lines.append(f'debug set_watchpoint read_mem 0x{had} {{$::hdone == 0 && $::harm == 0 && [reg SP] == {hsp} && [machine_info time] > {h0} && [machine_info time] < {h1}}} '
                 '{set ::harm 1; puts $::f "HB-ARMED t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff]"}')
    lines.append('proc ::hbstep {} { set pc [reg PC]; set sp [reg SP]; '
                 'if {$::hwait >= 0} { if {$sp > $::hwait} { set ::hwait -1 }; return }; '
                 'if {$pc >= 0x8000 || (([debug read ioports 0xA8] >> (2*($pc >> 14))) & 3) != 0} { return }; '
                 'set a8 [format %02X [debug read ioports 0xA8]]; '
                 'if {$pc == 0x1C || $pc == 0x159} { set ::harm 0; set ::hdone 1; puts $::f "HANDBACK via [expr {$pc == 0x1C ? {CALSLT} : {CALBAS}}](IX)=[format %04X [reg IX]] SP=[format %04X $sp] IFF=[reg iff] A8=$a8 t=[machine_info time]"; return }; '
                 'if {$pc < 0x160} { incr ::hbios; if {$::hbios <= 20} { puts $::f "HB-BIOS [format %04X $pc] SP=[format %04X $sp] IFF=[reg iff] t=[machine_info time]" }; set ::hwait $sp; return }; '
                 'set ::harm 0; set ::hdone 1; puts $::f "HANDBACK PC=[format %04X $pc] SP=[format %04X $sp] IFF=[reg iff] A8=$a8 AF=[format %04X [reg AF]] BC=[format %04X [reg BC]] DE=[format %04X [reg DE]] HL=[format %04X [reg HL]] t=[machine_info time]" }')
    lines.append('debug set_condition {$::harm == 1} {::hbstep}')
# XBANNER_WADUMP: at the FIRST H.CRUN ($FF20) entry, the work area $F3AE..$FD99 as hex (MSX2 TH work area: data). NOT
# $F380..$F39F (RAM-resident inter-slot code), NOT USRTAB $F39A..$F3AD (default main-ROM addresses), NOT the hook table
# $FD9A.. (CALLF stubs naming reference code). For diffing two machines' BASIC state at the same moment.
if os.environ.get("XBANNER_WADUMP"):
    lines.append("set ::wad 0")
    lines.append('debug set_bp 0xFF20 {$::wad == 0} {set ::wad 1; for {set a 0xF3AE} {$a < 0xFD9A} {incr a 16} { set r ""; '
                 'for {set j 0} {$j < 16 && $a + $j < 0xFD9A} {incr j} { append r [format %02X [debug read memory [expr {$a+$j}]]] }; '
                 'puts $::f "WA [format %04X $a] $r" }; puts $::f "WADONE t=[machine_info time] SP=[format %04X [reg SP]]"; '
                 'set tt [expr {[debug read memory 0xF676] + 256 * [debug read memory 0xF677]}]; set r ""; '
                 'for {set j -1} {$j < 8} {incr j} { append r [format %02X [debug read memory [expr {$tt+$j}]]] }; '
                 'puts $::f "TXT [format %04X $tt] (from TXTTAB-1) $r"}')   # the program area: data (2026-12-04)
# XBANNER_CELLW "T0,T1,A1[,A2..]": every WRITE to the listed work-area cells in the window -- time, SP, IFF, the cell,
# the value (work-area data; never a stack cell, never a PC).
cw = os.environ.get("XBANNER_CELLW")
if cw:
    c0, c1, *cells = cw.split(",")
    for c in cells:
        lines.append(f'debug set_watchpoint write_mem 0x{c} {{[machine_info time] > {c0} && [machine_info time] < {c1}}} '
                     '{puts $::f "CELLW t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff] '
                     'addr=[format %04X $::wp_last_address] val=[format %02X $::wp_last_value] [::scr]"}')
# XBANNER_BUF: at each H.CRUN ($FF20) entry, BASIC's line buffer BUF ($F55E, MSX2 TH work area; page-3 RAM, data)
if os.environ.get("XBANNER_BUF"):
    lines.append('debug set_bp 0xFF20 {} {set r ""; for {set j 0} {$j < 48} {incr j} { append r [format %02X [debug read memory [expr {0xF55E+$j}]]] }; '
                 'set hl [reg HL]; set h ""; if {$hl >= 0x8000 && $hl <= 0xFFD0} { for {set j 0} {$j < 32} {incr j} { append h [format %02X [debug read memory [expr {$hl+$j}]]] } } else { set h "(HL not read: page 0/1)" }; '
                 'puts $::f "BUF@CRUN t=[machine_info time] SP=[format %04X [reg SP]] IFF=[reg iff] HL=[format %04X $hl] AT_HL=$h BUF=$r"}')
ap2 = os.environ.get("XBANNER_ALL")                     # every hook cell $FDA4..$FFC9 (not KEYI / TIMI), window only
if ap2:
    t0, t1 = (float(x) for x in ap2.split(","))
    for addr in range(0xFD9A, 0xFFCA, 5):
        lines.append(f'debug set_bp 0x{addr:04X} {{[machine_info time] > {t0} && [machine_info time] < {t1}}} '
                     f'{{puts $::f "HOOK {addr:04X} A=[format %02X [reg A]] SP=[format %04X [reg SP]] IFF=[reg iff] CELLS=[::cells] [::fcbs] t=[machine_info time] [::scr]"}}')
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
          'after time 25 { puts $::f "END t=[machine_info time] [::scr]"; '
          'if {[info exists ::env(XBANNER_SCREEN)]} { set v [debug read_block VRAM 0 960]; '
          'for {set r 0} {$r < 24} {incr r} { puts $::f "SCR|[string map {\\0 { }} [string range $v [expr {$r*40}] [expr {$r*40+39}]]]|" } }; '
          'close $::f; exit }']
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
