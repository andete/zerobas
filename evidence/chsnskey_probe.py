#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Does CHSNS ($009C) itself show the other five function keys while SHIFT is held?

CLEAN-ROOM: black box. A program of our own in RAM waits 30 interrupts, calls the published entry (or nothing) and returns. SHIFT is held
by the emulator meanwhile. Read afterwards: FNKSWI ($FBCD), the bytes of the key line's row that changed, and the registers.

usage: chsnskey_probe.py [MACHINE ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own
import omsx_repl, probe_tmp                              # noqa: E402

MACHINES = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
# name, set-up, SHIFT held, FNKSWI before, the call (0 = none)
CASES = [("no call, SHIFT", "KEY ON", 1, 1, 0), ("CHSNS, SHIFT", "KEY ON", 1, 1, 0x9C), ("CHSNS, no SHIFT", "KEY ON", 0, 1, 0x9C), ("CHSNS, no SHIFT, FNKSWI 0", "KEY ON", 0, 0, 0x9C),
         ("CHSNS, SHIFT, FNKSWI 0", "KEY ON", 1, 0, 0x9C), ("CHSNS, SHIFT, KEY OFF", "KEY OFF", 1, 1, 0x9C), ("CHSNS, SHIFT, SCREEN 1", "SCREEN 1:KEY ON", 1, 1, 0x9C), ("CHSNS, SHIFT, SCREEN 2", "KEY ON:SCREEN 2", 1, 1, 0x9C),
         ("BREAKX, SHIFT", "KEY ON", 1, 1, 0xB7), ("CHSNS, SHIFT, CNSDFG 1", "KEY ON:POKE&HF3DE,1", 1, 1, 0x9C)]
# ld b,30 / ei / halt / djnz / ld a,$5A / ld bc,$1234 / ld de,$5678 / ld hl,$9ABC / ld ix,$DEF0 / call / ld ($E010),sp-less stores
def code(call):
    c = [0x06, 30, 0xFB, 0x76, 0x10, 0xFC, 0x01, 0x34, 0x12, 0x11, 0x78, 0x56, 0x21, 0xBC, 0x9A, 0xDD, 0x21, 0xF0, 0xDE, 0xFD, 0xE5, 0xFD, 0x21, 0x33, 0x44]
    c += [0xCD, call, 0] if call else [0, 0, 0]
    return c + [0xED, 0x43, 0x10, 0xE0, 0xED, 0x53, 0x12, 0xE0, 0x22, 0x14, 0xE0, 0xDD, 0x22, 0x16, 0xE0, 0xFD, 0x22, 0x18, 0xE0, 0xF5, 0xE1, 0x22, 0x1A, 0xE0, 0xFD, 0xE1, 0xC9]


def run(m):
    log = probe_tmp.tmp(f"chsnskey-{m}.log"); open(log, "w").close()
    pro = (f'set ::ck [open "{log}" a]; fconfigure $::ck -buffering line\n'
           'proc row {} { set r ""; set b [expr {[debug read memory 0xF922]+256*[debug read memory 0xF923]}]; for {set i 0} {$i<960} {incr i} { append r [format %02X [debug read VRAM [expr {$b+$i}]]] }; return $r }\n'
           'debug set_watchpoint write_mem 0xE000 {($::wp_last_value & 127)>0 && ($::wp_last_value & 127)<11} { set v $::wp_last_value; if {$v>=128} { keymatrixdown 6 1 }; set ::r0 [row] }\n'
           'debug set_watchpoint write_mem 0xE001 {$::wp_last_value>0} { set r [row]; set s ""; set n 0; for {set i 0} {$i<960} {incr i} { set c [string range $r [expr {2*$i}] [expr {2*$i+1}]]; if {$c ne [string range $::r0 [expr {2*$i}] [expr {2*$i+1}]]} { incr n; if {$n<9} { append s $c } } }\n'
           ' set g ""; for {set i 0} {$i<12} {incr i} { append g [format %02X [debug read memory [expr {0xE010+$i}]]] }; keymatrixup 6 1\n'
           ' puts $::ck "$::wp_last_value FNKSWI=[debug read memory 0xFBCD] CNSDFG=[debug read memory 0xF3DE] changed=$n/$s regs=$g" }\n')
    progs = []
    for i, (_n, pre, sh, sw, call) in enumerate(CASES):
        d = ",".join(map(str, code(call)))
        progs.append(("stored", ["CLEAR200,&HBFFF:RESTORE 90:FOR I=0TO " + str(len(code(call)) - 1) + ":READ A:POKE&HC000+I,A:NEXT", f"{pre}:POKE&HFBCD,{sw}:DEFUSR=&HC000", f"POKE&HE000,{i + 1 + 128 * sh}:A=USR(0):POKE&HE001,{i + 1}", 'SCREEN0:PRINT"T=1":END', "REM", "REM", "REM", "REM", "DATA " + d]))
    omsx_repl.run_cases(m, progs, batch=False, step=14.0, prologue=(pro,))
    return {int(x.split()[0]): " ".join(x.split()[1:]) for x in open(log) if x.strip()}


R = {m: run(m) for m in MACHINES}
print("# command: python3 evidence/chsnskey_probe.py " + " ".join(MACHINES))
print("# FNKSWI and CNSDFG afterwards, how many cells of the screen changed and the first eight, BC DE HL IX IY and F A (low byte first)")
for i, c in enumerate(CASES):
    print("\n" + c[0])
    for m in MACHINES: print(f"   {m:20} {R[m].get(i + 1, 'no answer')}")
