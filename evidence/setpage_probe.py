#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""SETPAG in SCREEN 5-8 with random NAMBAS, ATRBAS and PATBAS and with display pages up to 255, and the pages after CHGMOD: MSX2 and MSX2+ machines and ours.

CLEAN-ROOM: black box. Our own code calls the published sub-ROM entries SETPAG and CHGMOD; read are the VDP's registers, their copies and
work-area cells after the return. No ROM byte is read.

The FS-A1WX runs SETPAG only: in the CHGMOD cases it returns to BASIC after some cases, not always the same one, so this probe has no
readings of CHGMOD from it.

usage: setpage_probe.py [-v]     -v: every case that differs
"""
import concurrent.futures as cf, os, random, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
REFS = ["Philips_NMS_8250", "Panasonic_FS-A1", "Sony_HB-F1XD", "Panasonic_FS-A1WX"]
OURS = ["zerobas_CBIOS_MSX2_EU", "zerobas_CBIOS_MSX2+_JP"]


PAGES = (3, 4, 5, 7, 8, 11, 31, 32, 64, 127, 128, 129, 192, 254, 255)


def cases():
    r = random.Random(2312)
    out = [(m, 0x13D, m, r.choice([0, 0x8000, r.randrange(0x10000)]), r.randrange(0x10000), r.randrange(0x10000), r.randrange(4), r.randrange(4))
           for m in (5, 6, 7, 8) for _ in range(40)]
    out += [(m, 0x13D, m, n, 0x7600, 0x7800, 0, d) for m in (5, 6, 7, 8) for n in (0, 0x8000) for d in PAGES]
    return out + [(m, 0xD1, t, 0, 0x7600, 0x7800, a, d) for m in (0, 1, 2, 4, 5, 8) for t in range(9) for a, d in ((0, 1), (3, 2), (1, 3))]


TCL = """set renderer none; set sound_driver null; set throttle off
set o [open {OUT} w]; set i -1; set scr -1; set bp {}; set C {CASES}
proc w16 {a v} { poke $a [expr {$v&255}]; poke [expr {$a+1}] [expr {$v>>8}] }
proc code {h} { debug write_block memory 0xC000 [binary format H* $h]; reg sp 0xD000; reg pc 0xC000 }
proc next {} { incr ::i; if {$::i>=[llength $::C]} { close $::o; exit }
  set m [lindex $::C $::i 0]
  if {$m!=$::scr} { set ::scr $m; code f33100d03e[format %02x $m]cd5f00f318fe; after time 0.6 go } else go }
proc go {} { lassign [lindex $::C $::i] m entry a nam atr pat ac dp
  if {$entry==0x13D} { w16 0xF922 $nam; w16 0xF928 $atr; w16 0xF926 $pat } else { set ::scr -1 }
  poke 0xFAF6 $ac; poke 0xFAF5 $dp
  code dd21[format %02x%02x [expr {$entry&255}] [expr {$entry>>8}]]cd5f01f318fe; reg a $a
  set ::bp [debug set_bp 0xC007 {} back] }
proc back {} { debug remove_bp $::bp; set r {}; foreach n {2 5 6 11} { lappend r [format %02X [vdpreg $n]] }
  set q {}; foreach a {0xF3E1 0xF3E4 0xF3E5 0xFFEA} { lappend q [format %02X [peek $a]] }
  puts $::o "$::i R#2,5,6,11 [join $r { }] copies [join $q { }] DPPAGE=[peek 0xFAF5] ACPAGE=[peek 0xFAF6] SCRMOD=[peek 0xFCAF]"; after time 0.001 next }
after time 22 next
after time 400 {close $o; exit}
"""


def run(m):
    td = tempfile.mkdtemp(prefix="sp_"); out = os.path.join(td, "o"); f = os.path.join(td, "s.tcl")
    open(f, "w").write(TCL.replace("OUT", out).replace("CASES", " ".join("{%s}" % " ".join(map(str, c)) for c in cases() if m != REFS[3] or c[1] == 0x13D)))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=110)
    return [ln.split(" ", 1)[1] for ln in open(out).read().splitlines()]


def main():
    C = cases(); ms = REFS + OURS
    print("# command: python3 evidence/setpage_probe.py")
    with cf.ThreadPoolExecutor(6) as p: R = dict(zip(ms, p.map(run, ms)))
    bad = 0
    for m in ms:
        want = [c for c in C if m != REFS[3] or c[1] == 0x13D]
        if len(R[m]) != len(want): print(m, "only", len(R[m]), "of", len(want)); bad += 1; continue
        for name, entry in (("SETPAG", 0x13D), ("CHGMOD", 0xD1)):
            d = [i for i, c in enumerate(want) if c[1] == entry and R[m][i] != R[REFS[0]][i]]; bad += len(d)
            print(f"{m:24} {name}: {sum(c[1] == entry for c in want)} cases, {len(d)} not as the {REFS[0]}")
            if "-v" in sys.argv:
                for i in d[:12]: print("   ", C[i], R[REFS[0]][i], "|", R[m][i])
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
