#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW 2.4b-5 S6a, Joost 2026-12-01 "Channel #0, measure FDC": how many FDC commands do ASCII LOAD,
SAVE ,A and MERGE of a ~10 KB program issue on the CF-3300, and on ours -- and how long does each take?

A copy of disk/test720.dsk gets B.BAS, an ASCII program of 200 lines (~10 KB). Disk BASIC is then typed:
  POKE &HC000,1:LOAD "B.BAS"      phase 1  ASCII LOAD
  POKE &HC000,2:SAVE "C.BAS",A    phase 2  SAVE ,A of the same program
  POKE &HC000,3:MERGE "B.BAS"     phase 3  MERGE (every line replaced)
  POKE &HC000,4:OPEN ... PRINT #1 x 200 ... CLOSE    phase 4  the same ~10 KB through an OPENed channel (write)
  POKE &HC000,5:OPEN ... LINE INPUT #1 x 200 ... CLOSE phase 5  ... and read back
  POKE &HC000,6                   end
Phases 4 / 5 price today's channel engine (dout / din) on both machines, the engine Joost's ruling routes 1-3 through.
A write watchpoint on the WD2793's command register ($7FB8 on both machines, scratchpad/fdccount_probe.py) records
each command's TYPE -- read sector $80..$9F, write sector $A0..$BF, other (seek / restore / ...) -- binned by the
phase byte at $C000, with the emulated time of the phase's first and last command and of the phase marker itself.
Clean room: an I/O register write's VALUE and our own RAM marker; no PC, no ROM byte.
    python3 -u scratchpad/fdcchan_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
PROG = b"".join(f'{n * 10} REM {chr(65 + n % 26) * 40}\r\n'.encode() for n in range(1, 201)) + b"\x1a"
TYPED = ['POKE &HC000,1:LOAD "B.BAS"', 'POKE &HC000,2:SAVE "C.BAS",A', 'POKE &HC000,3:MERGE "B.BAS"',
         'POKE &HC000,4:OPEN "D.TXT" FOR OUTPUT AS #1:FOR I=1 TO 200:PRINT #1,"9990 REM ";STRING$(40,65):NEXT:CLOSE',
         'POKE &HC000,5:OPEN "D.TXT" FOR INPUT AS #1:FOR I=1 TO 200:LINE INPUT #1,A$:NEXT:CLOSE', "POKE &HC000,6"]
AT = [20, 140, 260, 380, 500, 620]   # emulated seconds at which each line is typed
END = 640


def esc(s):
    return s.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]")


for m in machines:
    td = tempfile.mkdtemp(prefix="fdcchan_", dir=probe_tmp.tmp(""))
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    fat12_add(img, "B", "BAS", PROG)
    open(dsk, "wb").write(img)
    fl = os.path.join(td, "out.txt")
    tcl = ["set throttle off", f"set ::fl [open {{{fl}}} w]", "array set ::fc {}", "array set ::t0 {}",
           "array set ::t1 {}",
           "debug set_watchpoint write_mem 0x7FB8 {} { set v $::wp_last_value; set p [debug read memory 0xC000]; "
           "set k [expr {$v >= 0x80 && $v < 0xA0 ? {R} : $v >= 0xA0 && $v < 0xC0 ? {W} : {O}}]; "
           "if {[info exists ::fc($p,$k)]} {incr ::fc($p,$k)} else {set ::fc($p,$k) 1}; "
           "set t [machine_info time]; if {![info exists ::t0($p)]} {set ::t0($p) $t}; set ::t1($p) $t }",
           "debug set_watchpoint write_mem 0xC000 {} { puts $::fl \"MARK $::wp_last_value [machine_info time]\" }",
           'after time 14 { type "\\r" }']
    for a, line in zip(AT, TYPED):
        tcl.append(f'after time {a} {{ type "{esc(line)}\\r" }}')
    tcl.append(f"after time {END} {{ foreach k [lsort [array names ::fc]] {{ puts $::fl \"FDC $k $::fc($k)\" }}; "
               "foreach p [lsort [array names ::t0]] { puts $::fl \"SPAN $p $::t0($p) $::t1($p)\" }; "
               "if {[debug read memory 0xFCAF] == 0} {set b [expr {[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}]; set w 40} "
               "else {set b [expr {[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}]; set w 32}; "
               "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $::fl \"SCREEN $w $h\"; "
               "close $::fl; exit }")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write("\n".join(tcl))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800)
    print(f"== {m}   (log {td})")
    if not os.path.exists(fl):
        print("   NO READING")
        continue
    for ln in open(fl).read().splitlines():
        if ln.startswith("SCREEN "):
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            txt = "".join(chr(c) if 32 <= c < 127 else " " for c in b)
            print("   screen: " + " / ".join(r.strip() for r in (txt[i:i + w] for i in range(0, len(txt), w)) if r.strip()))
        else:
            print("   " + ln)
