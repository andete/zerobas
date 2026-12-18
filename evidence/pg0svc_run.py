#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSDEFACTO (5): which page-0 services the disk system calls under MSX-DOS. Boots a PG0SVC disk
(probes/disk/pg0svc.asm) on one machine with breakpoints at the published entries $0024 (ENASLT) and $001C
(CALSLT); while the program's window byte $0300 is 1, each hit logs the phase ($0301), A, H (ENASLT's page),
IX / IY (CALSLT's target), and the word on top of the stack (the caller's return address). Registers and stack
words only. The run ends when the program reaches its end ($0302 = $A5 at `done`, $0200).

Usage: python3 evidence/pg0svc_run.py IMAGE MACHINE [SECONDS]
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import omsx_preflight  # noqa: E402

img, machine = sys.argv[1], sys.argv[2]
secs = sys.argv[3] if len(sys.argv) > 3 else "40"
td = tempfile.mkdtemp(prefix="pg0_")
cp = os.path.join(td, "d.dsk"); shutil.copy2(img, cp)
out = os.path.join(td, "o.txt")
tcl = r'''
set ::fh [open {@OUT@} w]
proc ::hit {name} {
  puts $::fh [format "phase %d %s A=%02X H=%02X IX=%04X IY=%04X ret=%04X" [peek 0x0301] $name [expr {[reg AF] >> 8}] [expr {[reg HL] >> 8}] [reg IX] [reg IY] [peek16 [reg SP]]]
}
debug set_bp 0x0024 {[peek 0x0300] == 1} {::hit ENASLT}
debug set_bp 0x001C {[peek 0x0300] == 1} {::hit CALSLT}
debug set_bp 0x0200 {[peek 0x0302] == 0xA5} {puts $::fh "end: the program's last phase done"; close $::fh; exit}
after time @SECS@ {
  puts $::fh "end: not reached in @SECS@ s"
  close $::fh; exit }
'''.replace("@OUT@", out).replace("@SECS@", secs)
sf = os.path.join(td, "s.tcl"); open(sf, "w").write(tcl)
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", cp, "-command",
    "set renderer none; set sound_driver null; set throttle off", "-script", sf]),
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
print(open(out).read(), end="")
shutil.rmtree(td, ignore_errors=True)
