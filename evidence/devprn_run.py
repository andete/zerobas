#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DEVPRNOUT: boot a disk on one machine with an openMSX printer logger plugged, and after SECONDS dump
the registers, the 17 bytes at $0210 (DEVNX4's call answers and its end mark), the SCREEN 1 name table as
text, and every byte the printer received. Black box: registers, RAM, VRAM and the printer port's output.

Usage: python3 evidence/devprn_run.py IMAGE MACHINE [SECONDS] [END]
END (hex, default 0221) ends the dump at $0210; past 17 bytes it prints 16 a line, each with its address.
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import omsx_preflight  # noqa: E402

img, machine = sys.argv[1], sys.argv[2]
secs = sys.argv[3] if len(sys.argv) > 3 else "60"
end = sys.argv[4] if len(sys.argv) > 4 else "0221"
td = tempfile.mkdtemp(prefix="prn_")
cp = os.path.join(td, "d.dsk"); shutil.copy2(img, cp)
log = os.path.join(td, "p.log"); out = os.path.join(td, "o.txt")
tcl = r'''
set printerlogfilename {@LOG@}
catch { plug printerport @DEV@ }
set ::fh [open {@OUT@} w]
after time @SECS@ {
  puts $::fh [format "PC=%04X SP=%04X AF=%04X BC=%04X DE=%04X HL=%04X" [reg PC] [reg SP] [reg AF] [reg BC] [reg DE] [reg HL]]
  set s ""
  if {0x@END@ <= 0x0221} {
    for {set i 0x0210} {$i < 0x@END@} {incr i} { append s [format "%02X " [peek $i]] }
    puts $::fh "outv: $s"
  } else {
    for {set a 0x0210} {$a < 0x@END@} {incr a 16} {
      set s [format "%04X:" $a]
      for {set i $a} {$i < $a + 16 && $i < 0x@END@} {incr i} { append s [format " %02X" [peek $i]] }
      puts $::fh $s }
  }
  for {set r 0} {$r < 24} {incr r} { set l ""; for {set c 0} {$c < 32} {incr c} { set b [vpeek [expr {(([vdpreg 2] & 15) << 10) + $r*32+$c}]]; if {$b < 32 || $b > 126} {set b 46}; append l [format %c $b] }; puts $::fh "|$l|" }
  close $::fh; exit }
'''.replace("@LOG@", log).replace("@OUT@", out).replace("@DEV@", "logger").replace("@SECS@", secs).replace("@END@", end)
sf = os.path.join(td, "s.tcl"); open(sf, "w").write(tcl)
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", cp, "-command",
    "set renderer none; set sound_driver null; set throttle off", "-script", sf]),
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
print(open(out).read())
print("printer:", repr(open(log, "rb").read()) if os.path.exists(log) else "no log")
shutil.rmtree(td, ignore_errors=True)
