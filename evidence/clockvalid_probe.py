#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When the start replaces the clock chip's settings by the defaults, and what SDFSCR leaves in ATRBYT.

CLEAN-ROOM: black box. The clock chip's memory is filled before the machine starts and read after it; our own code calls the
published SDFSCR entry through EXTROM; read are work-area cells. No ROM byte is read.

usage: clockvalid_probe.py
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight, openmsx_paths  # noqa: E401,F401
REFS = ["Philips_NMS_8250", "Sony_HB-F1XD", "Panasonic_FS-A1WX"]
OURS = ["zerobas_CBIOS_MSX2_EU", "zerobas_CBIOS_MSX2+_JP"]
CASES = [(10, m, w) for m in (0, 1, 2, 3) for w in (0, 1, 31, 32, 33, 40, 41, 80, 81, 128, 255)] + [(9, 0, 40), (10, 14, 80), (10, 15, 33)]


def run(j):
    m, (ident, mode, w) = j
    td = tempfile.mkdtemp(); out = os.path.join(td, "o"); os.makedirs(td + "/h")
    env = dict(os.environ, OPENMSX_HOME=td + "/h"); env.setdefault("OPENMSX_USER_DATA", openmsx_paths.find_user_share())
    # block 2: ID, adjust X Y, mode, width low high, colours 7 11 4, switches, beep, title, 0
    regs = [ident, 0, 0, mode, w & 15, w >> 4, 7, 11, 4, 0, 1, 2, 0]
    code = "f33100d0dd218501cd5f01f30018fe"
    t = f'''set renderer none; set sound_driver null; set throttle off
set n {{Real time clock SRAM}}
after time 0.02 {{ set k 26; foreach v {{{" ".join(map(str, regs))}}} {{ debug write $n $k $v; incr k }} }}
after time 15 {{ set l {{}}; for {{set k 26}} {{$k<39}} {{incr k}} {{ lappend l [expr {{[debug read $n $k]&15}}] }}
  debug write_block memory 0xC000 [binary format H* {code}]; poke 0xF3F2 0x99; reg pc 0xC000
  debug set_bp 0xC00C {{}} {{ set f [open {{{out}}} w]; puts $f "[join $::l ,] [peek 0xF3F2] [peek 0xF3E9]"; close $f; exit }} }}
after time 25 exit
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(t)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=60, env=env)
    r = open(out).read().split() if os.path.exists(out) else ["", "?", "?"]
    kept = r[0] == ",".join(map(str, regs))
    return j, ("kept" if kept else "defaults" if r[0] else "none") + ("" if r[1] == r[2] else f" ATRBYT={r[1]}/FORCLR={r[2]}")


def main():
    with cf.ThreadPoolExecutor(6) as p: R = dict(p.map(run, [(m, c) for c in CASES for m in REFS + OURS]))
    print("# command: python3 evidence/clockvalid_probe.py\n# the settings after the start: kept or replaced by the defaults; ATRBYT is named when SDFSCR does not leave it equal to FORCLR")
    print("# machines: " + ", ".join(REFS + OURS)); bad = 0
    for c in CASES:
        g = [R[(m, c)] for m in REFS + OURS]; ok = len(set(g)) == 1; bad += not ok
        print(f"ID {c[0]:2} mode {c[1]:2} width {c[2]:3}: " + " | ".join(g) + ("" if ok else "   <--"))
    print(f"{len(CASES)} cases, {bad} where the machines are not all alike")


if __name__ == "__main__": main()
