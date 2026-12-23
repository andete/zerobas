#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which calls end SCREEN 10-12 and reset the V9958's scroll: R#25-R#27 and their copies after each mode call.

CLEAN-ROOM: black box. Our own code in RAM calls the published entries of the main ROM, and those of the sub-ROM through
EXTROM; read are the VDP's registers and the copies RG25SAV-RG27SAV. No ROM byte is read.

usage: yjkleave_probe.py
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
PAIRS = [("Panasonic_FS-A1WX", "zerobas_CBIOS_MSX2+_JP"), ("Panasonic_FS-A1GT", "zerobas_CBIOS_MSXTR_JP_DISK")]
CALLS = [("CHGMOD", 0x5F, 0xD1, range(0, 11)), ("INITXT", 0x6C, 0xD5, [0]), ("INIT32", 0x6F, 0xD9, [0]), ("INIGRP", 0x72, 0xDD, [0]),
         ("INIMLT", 0x75, 0xE1, [0]), ("SETTXT", 0x78, 0xE5, [0]), ("SETT32", 0x7B, 0xE9, [0]), ("SETGRP", 0x7E, 0xED, [0]),
         ("SETMLT", 0x81, 0xF1, [0]), ("CHGMDP", 0, 0x1B5, range(0, 11)), ("SETPAG", 0, 0x13D, [0])]
START = [(0x18, 0, 0), (0xFF, 0x2A, 5), (0x03, 0x11, 7), (0x5C, 0x3F, 1)]
CASES = [(n, w, a, v) for n, m, s, As in CALLS for w in ("main", "sub") if m or w == "sub" for a in As for v in START]
ADDR = {n: dict(main=m, sub=s) for n, m, s, _ in CALLS}


def run(m):
    td = tempfile.mkdtemp(); out = os.path.join(td, "o"); rows = []
    for n, w, a, v in CASES:
        e = ADDR[n][w]
        c = bytes([0x3E, a]) + (bytes([0xCD, e & 255, e >> 8]) if w == "main" else bytes([0xDD, 0x21, e & 255, e >> 8, 0xCD, 0x5F, 0x01]))
        rows.append("{%d %d %d %s}" % (*v, (b"\xf3\x31\x00\xd0\x3e\x08\xcd\x5f\x00\xf3\x00" + c + b"\x00\xf3\x18\xfe").hex()))
    t = f'''set renderer none; set sound_driver null; set throttle off; set power on
set T {{{" ".join(rows)}}}; set o [open {{{out}}} w]; set i -1; set bpa {{}}
proc start {{a b c}} {{ foreach r {{25 26 27}} v [list $a $b $c] {{ debug write {{VDP regs}} $r $v; poke [expr {{0xFFFA+$r-25}}] $v }} }}
proc done {{}} {{ set l {{}}; foreach r {{25 26 27}} {{ lappend l [format %02X/%02X [debug read {{VDP regs}} $r] [peek [expr {{0xFFFA+$r-25}}]]] }}; puts $::o "$::i $l"; after time 0.01 next }}
proc next {{}} {{
  foreach b $::bpa {{debug remove_bp $b}}; set ::bpa {{}}; incr ::i
  if {{$::i>=[llength $::T]}} {{ close $::o; exit }}
  lassign [lindex $::T $::i] a b c hex; debug write_block memory 0xC000 [binary format H* $hex]; set n [expr {{[string length $hex]/2}}]
  lappend ::bpa [debug set_bp 0xC00A {{}} [list start $a $b $c]] [debug set_bp [expr {{0xC000+$n-4}}] {{}} done]
  reg pc 0xC000; set j $::i; after time 3 [list late $j]
}}
proc late {{j}} {{ if {{$j==$::i}} {{ puts $::o "$::i hang"; next }} }}
after time 16 next
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(t)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=110)
    return m, {CASES[int(l.split()[0])]: " ".join(l.split()[1:]) for l in open(out)}


def main():
    ms = [m for p in PAIRS for m in p]
    with cf.ThreadPoolExecutor(4) as p: R = dict(p.map(run, ms))
    print("# command: python3 evidence/yjkleave_probe.py")
    print("# R#25-R#27 before -> register/copy after; 1, 2 = " + ", ".join(p[0] for p in PAIRS) + "; `same` = ours gives the same as both")
    bad = 0
    for c in CASES:
        g = [R[m].get(c) for m in ms]; ok = g[0] == g[1] and g[2] == g[3]; bad += not ok
        n, w, a, v = c
        print(f"{n:7}{w:5}A={a:<3}{v[0]:02X} {v[1]:02X} {v[2]:02X} -> 1: {g[0]}  2: {g[2]}  " + ("same" if ok else f"OURS {g[1]} | {g[3]}"))
    print(f"{len(CASES)} cases, {bad} where ours differs")


if __name__ == "__main__": main()
