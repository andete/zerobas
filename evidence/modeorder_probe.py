#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The order in which INITXT and INIT32 fill the VRAM tables, and whether the display is on meanwhile.

CLEAN-ROOM: black box. Watched are the writes to the VDP's data port, with the VRAM address and R#1's display bit at that moment.
The bytes themselves are not recorded, nor is the PC. No ROM byte is read.

usage: modeorder_probe.py
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MS = ["Philips_VG_8020", "National_CF-3300", "zerobas_MSX1_EU", "Philips_NMS_8250", "zerobas_CBIOS_MSX2_EU", "Panasonic_FS-A1WX", "zerobas_CBIOS_MSX2+_JP"]


def run(m):
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    body = lambda e: (b"\xf3\x31\x00\xd0\x00\xcd" + bytes([e, 0]) + b"\xf3\x00\x18\xfe").hex()
    t = f'''set renderer none; set sound_driver null; set throttle off; set power on
set T {{{{INITXT {body(0x6C)}}} {{INIT32 {body(0x6F)}}}}}; set i -1; set o [open {{{out}}} w]; set seq {{}}; set last {{}}; set on 0
proc area {{a}} {{
  if {{$::i==0}} {{ if {{$a<0x398}} {{return names}}; if {{$a<0x3C0}} {{return keyline}}; if {{$a>=0x800 && $a<0x1000}} {{return font}} }} else {{
    if {{$a<0x800}} {{return font}}; if {{$a>=0x1800 && $a<0x1AE0}} {{return names}}; if {{$a>=0x1AE0 && $a<0x1B00}} {{return keyline}}
    if {{$a>=0x1B00 && $a<0x1B80}} {{return sprattr}}; if {{$a>=0x2000 && $a<0x2020}} {{return colour}}; if {{$a>=0x3800}} {{return sprpat}} }}
  return other }}
proc w {{}} {{ if {{!$::on}} return; set k "[area [expr {{[debug read {{VRAM pointer}} 0]+256*([debug read {{VRAM pointer}} 1]&0x3F)}}]][expr {{[debug read {{VDP regs}} 1]&0x40 ? {{(on)}} : {{}}}}]"
  if {{$k ne $::last}} {{ lappend ::seq $k; set ::last $k }} }}
debug set_watchpoint write_io 0x98 {{}} w
proc done {{}} {{ set ::on 0; puts $::o "[lindex $::T $::i 0]: [join $::seq {{ > }}]"; after time 0.01 next }}
proc next {{}} {{ incr ::i; if {{$::i>=2}} {{ close $::o; exit }}
  debug write_block memory 0xC000 [binary format H* [lindex $::T $::i 1]]; poke 0xF3DE 1; set ::seq {{}}; set ::last {{}}
  debug set_bp 0xC004 {{}} {{set ::on 1}}; debug set_bp 0xC009 {{}} done; reg pc 0xC000 }}
after time 16 next
after time 60 exit
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(t)
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, text=True, timeout=110)
    s = open(out).read() if os.path.exists(out) else ""
    return m, s or r.stderr[-300:]


def main():
    with cf.ThreadPoolExecutor(4) as p: R = dict(p.map(run, MS))
    print("# command: python3 evidence/modeorder_probe.py\n# (on) = the display is on while those bytes are written; the function key line is on")
    for i in (0, 1):
        for m in MS: print(f"{m:26}{(R[m].splitlines() + ['-', '-'])[i]}")


if __name__ == "__main__": main()
