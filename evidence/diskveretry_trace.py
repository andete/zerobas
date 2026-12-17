#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKVERETRY: what a Retry answer to the disk-error handler leads to, black box.

Runs a BDOSXV disk (probes/disk/build_bdosxv_disk.py) on one machine and logs, by openMSX
breakpoints, the registers at:
  * the published DSKIO entry $4010 (DSKIO-IN) and at the return address on the stack (DSKIO-OUT);
  * the probe's handler entry (HANDLER), and its `done` anchor (DONE).
Only registers, the stack word and work-area RAM are read; no reference code is read.

Modes:
  plain   the disk as built (write-protected)
  wpswap  at the handler's first call, the disk is replaced by a writable copy, then Retry
  eject   the disk is taken out when BDOSXV starts; at the handler's first call a writable
          copy goes in, then Retry

Usage: python3 evidence/diskveretry_trace.py IMAGE MACHINE MODE [HANDLER_ADDR]
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import omsx_preflight  # noqa: E402

img, machine, mode = sys.argv[1], sys.argv[2], sys.argv[3]
hand = sys.argv[4] if len(sys.argv) > 4 else "0x0152"
td = tempfile.mkdtemp(prefix="xvr_")
cp = os.path.join(td, "d.dsk")
shutil.copy2(img, cp)
wr = os.path.join(td, "w.dsk")
shutil.copyfile(img, wr)
os.chmod(wr, 0o644)
out = os.path.join(td, "o.txt")
tcl = r'''
set ::fh [open {@OUT@} w]
proc rr {name} {
  puts $::fh [format "%.4f %s AF=%04X BC=%04X DE=%04X HL=%04X SP=%04X ret=%04X" [machine_info time] $name [reg AF] [reg BC] [reg DE] [reg HL] [reg SP] [peek16 [reg SP]]]
}
proc din {} {
  rr DSKIO-IN
  set r [peek16 [reg SP]]
  set ::rid [debug set_bp $r {} {rr DSKIO-OUT; debug remove_bp $::rid}]
}
set ::sw 0
set ::ej 0
proc ej {} { if {$::ej == 0} { set ::ej 1; if {"@MODE@" eq "eject"} { diska eject; puts $::fh "ejected" } } }
proc hh {} {
  rr HANDLER
  if {$::sw == 0} { set ::sw 1; if {"@MODE@" ne "plain"} { diska {@WR@}; puts $::fh "writable disk in" } }
}
debug set_bp 0x4010 {} {din}
debug set_bp 0x0100 {[peek 0x0102] == 0x7A} {ej}
debug set_bp @H@ {[peek 0x0102] == 0x7A} {hh}
debug set_bp 0x0200 {[peek 0x0102] == 0x7A} {rr DONE; close $::fh; exit}
after time 120 { close $::fh; exit }
'''
for k, v in (("@OUT@", out), ("@H@", hand), ("@WR@", wr), ("@MODE@", mode)):
    tcl = tcl.replace(k, v)
sf = os.path.join(td, "s.tcl")
with open(sf, "w") as f:
    f.write(tcl)
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", cp, "-command",
               "set renderer none; set sound_driver null; set throttle off", "-script", sf]),
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
# From BDOSXV's start on; a DSKIO-OUT taken at a return address some other code passes through is dropped
# (its SP is far from the call's).
lines = open(out).read().splitlines()
start = next((i for i, l in enumerate(lines) if "HANDLER" in l or "ejected" in l), 0)
keep = lines[max(0, start - 1):]
print("\n".join(l for l in keep if not ("DSKIO-OUT" in l and "SP=DD8" in l)))
shutil.rmtree(td, ignore_errors=True)
