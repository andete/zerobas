#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""SETTXT, SETT32, SETGRP and SETMLT with another page on display: R#0-R#23 and their copies after the call, by DPPAGE.

CLEAN-ROOM: black box. Our own code in RAM calls the published entries of the main ROM, and those of the sub-ROM through EXTROM;
read are the VDP's registers and the work-area copies. No ROM byte is read.

usage: setpage_probe.py
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
PAIRS = [("Philips_NMS_8250", "zerobas_CBIOS_MSX2_EU"), ("Panasonic_FS-A1WX", "zerobas_CBIOS_MSX2+_JP"), ("Panasonic_FS-A1GT", "zerobas_CBIOS_MSXTR_JP_DISK")]
CALLS = [("SETTXT", 0x78, 0xE5), ("SETT32", 0x7B, 0xE9), ("SETGRP", 0x7E, 0xED), ("SETMLT", 0x81, 0xF1)]
CASES = [(n, w, m if w == "main" else s, dp, ac, ll) for n, m, s in CALLS for w in ("main", "sub") for ll in ((39, 80) if n == "SETTXT" else (29,))
         for dp in (0, 1, 2, 3) for ac in (0, 2)]
# the tables the calls read, $F3B3-$F3DA, five words for each mode: the published start values
TABS = b"".join(v.to_bytes(2, "little") for v in (0, 0, 0x800, 0, 0, 0x1800, 0x2000, 0, 0x1B00, 0x3800, 0x1800, 0x2000, 0, 0x1B00, 0x3800,
                                                  0x800, 0, 0, 0x1B00, 0x3800)).hex()


def run(m):
    td = tempfile.mkdtemp(); out = os.path.join(td, "o"); rows = []
    for n, w, e, dp, ac, ll in CASES:
        call = bytes([0xCD, e, 0, 0, 0, 0, 0]) if w == "main" else bytes([0xDD, 0x21, e, 0, 0xCD, 0x5F, 1])
        rows.append("{%d %d %d %s}" % (dp, ac, ll, (b"\xf3\x31\x00\xd0\xcd\x6c\x00\xf3\x00" + call + b"\xf3\x00\x18\xfe").hex()))
    t = f'''set renderer none; set sound_driver null; set throttle off; set power on
set T {{{" ".join(rows)}}}; set o [open {{{out}}} w]; set i -1; set bpa {{}}
proc start {{dp ac ll}} {{ debug write_block memory 0xF3B3 [binary format H* {TABS}]; 
  foreach {{r v}} {{7 0xF4 9 2 18 0}} {{ debug write {{VDP regs}} $r $v; poke [expr {{$r<8 ? 0xF3DF+$r : 0xFFE7+$r-8}}] $v }}
  poke 0xFAF5 $dp; poke 0xFAF6 $ac; poke 0xF3B0 $ll }}
proc done {{}} {{ set l {{}}; for {{set r 0}} {{$r<24}} {{incr r}} {{ if {{$r!=14 && $r!=15 && $r!=16 && $r!=17}} {{
   lappend l $r=[format %02X/%02X [debug read {{VDP regs}} $r] [peek [expr {{$r<8 ? 0xF3DF+$r : 0xFFE7+$r-8}}]]] }} }}
  puts $::o "$::i $l DP=[peek 0xFAF5] AC=[peek 0xFAF6] MODE=[peek 0xFCAF] NAM=[peek16 0xF922] CGP=[peek16 0xF924] AF=[format %04X [reg AF]]"; after time 0.01 next }}
proc next {{}} {{
  foreach b $::bpa {{debug remove_bp $b}}; set ::bpa {{}}; incr ::i
  if {{$::i>=[llength $::T]}} {{ close $::o; exit }}
  lassign [lindex $::T $::i] a b c hex; debug write_block memory 0xC000 [binary format H* $hex]
  lappend ::bpa [debug set_bp 0xC008 {{}} [list start $a $b $c]] [debug set_bp 0xC011 {{}} done]
  reg pc 0xC000; set j $::i; after time 3 [list late $j]
}}
proc late {{j}} {{ if {{$j==$::i}} {{ puts $::o "$::i hang"; next }} }}
after time 16 next
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(t)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=110)
    return m, {CASES[int(l.split()[0])]: l.split()[1:] for l in open(out)}


def main():
    ms = [m for p in PAIRS for m in p]
    with cf.ThreadPoolExecutor(3) as p: R = dict(p.map(run, ms))
    print("# command: python3 evidence/setpage_probe.py\n# register=VDP/copy; what differs from the same call with DPPAGE 0 and ACPAGE 0 on the NMS 8250, then where ours differs from its reference")
    bad = 0
    for c in CASES:
        n, w, e, dp, ac, ll = c; base = R[ms[0]][(n, w, e, 0, 0, ll)]
        line = f"{n} {w:4} LINLEN={ll} DPPAGE={dp} ACPAGE={ac}: " + (" ".join(x for x, y in zip(R[ms[0]][c], base) if x != y) or "-")
        for r, o in PAIRS:
            d = [f"{x}|{y}" for x, y in zip(R[r][c], R[o][c]) if x != y]; bad += any(not x.startswith("AF") for x in d)
            line += f"  [{r.split('_')[1]}: {' '.join(d) or 'same'}]"
        print(line)
    print(f"{len(CASES) * 3} cases, {bad} where ours differs in a register or a cell (reference|ours); AF is listed and not counted")


if __name__ == "__main__": main()
