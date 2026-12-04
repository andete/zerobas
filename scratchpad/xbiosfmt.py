#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BIOSFORMAT (2026-12-04, D-FOREIGNBASIC step 2's measuring run): BIOS FORMAT ($0147) called from an MSX-DOS
program on a machine -- default the National CF-3300 -- with no BASIC around it. FMTB.COM (scratchpad/biosfmt.asm,
our own code) runs from AUTOEXEC.BAT on a copy of the DOS disk; this driver answers the dialogue by what the SCREEN
shows (VRAM text, the name table at NAMBAS), snapshots the screen at each answer, and between FMTB's two marks
(MARK $01EA := $A1 / $A2, written by our code; the gate also needs t > the AUTOEXEC start) counts the CPU's writes per
256-byte page -- ADDRESSES ONLY, never a value, never a PC. At the end: the registers FMTB kept ($01E0, our data).
Usage: python3 -u scratchpad/xbiosfmt.py [--machine National_CF-3300] [--answers A,2,K] [--dos-disk PATH]"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

OMSX = shutil.which("openmsx") or "/opt/homebrew/bin/openmsx"
ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="National_CF-3300")
ap.add_argument("--dos-disk", default=os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"))
ap.add_argument("--answers", default="A,2,K", help="the keys for: the drive prompt, the menu, 'strike a key'")
ap.add_argument("--end", type=float, default=300.0)
a = ap.parse_args()
drv, menu, key = a.answers.split(",")

td = tempfile.mkdtemp(prefix="xbiosfmt_", dir=probe_tmp.tmp(""))
com = os.path.join(td, "fmtb.com")
subprocess.run(["pasmo", "--bin", os.path.join(REPO, "scratchpad", "biosfmt.asm"), com], check=True)
img = bytearray(open(a.dos_disk, "rb").read())
fat12_add(img, "FMTB", "COM", open(com, "rb").read())
fat12_add(img, "AUTOEXEC", "BAT", b"FMTB\r\n")
dsk = os.path.join(td, "v.dsk")
open(dsk, "wb").write(img)
out = os.path.join(td, "log.txt")
tcl = r"""
set throttle off
set ::f [open {%(out)s} w]
set ::on 0
set ::pg [dict create]
set ::st 0
proc ::scr {} {
  set mode [peek 0xFCAF]
  set nam [peek16 0xF922]
  set w [expr {$mode == 0 ? 40 : 32}]
  binary scan [debug read_block VRAM $nam [expr {$w * 24}]] c* b
  set s ""
  set i 0
  foreach c $b { set c [expr {$c & 0xFF}]
    append s [expr {$c >= 32 && $c < 127 ? [format %%c $c] : " "}]
    incr i; if {$i %% $w == 0} { append s "\n" } }
  return "mode $mode nam [format %%04X $nam] w $w\n$s"
}
proc ::snap {why} { puts $::f "SNAP $why t=[machine_info time]\n[::scr]\nENDSNAP" ; flush $::f }
set ::ret 0
debug set_watchpoint write_mem 0x01EA {$::wp_last_value == 0xA1 || $::wp_last_value == 0xA2} {
  set ::on [expr {$::wp_last_value == 0xA1}]
  puts $::f "MARK [format %%02X $::wp_last_value] t=[machine_info time] SP=[format %%04X [reg SP]]"; flush $::f
  if {$::wp_last_value == 0xA2} {
    # read OUR data HERE, in the callback: this write is FMTB's own `ld ($01EA),a`, so page 0 is RAM at this instant.
    # Not later: MSX-DOS may sit in a BIOS call (page 0 = the main ROM) -- twice the bytes read were the reference
    # BIOS's (2026-12-04, scrubbed)
    binary scan [debug read_block memory 0x01E0 10] H* ::regs
    set ::ret 1; ::snap mark2 }
}
debug set_watchpoint write_mem {0x0000 0xFFFF} {$::on == 1} {
  dict incr ::pg [expr {$::wp_last_address >> 8}]
}
proc ::poll {} {
  set s [::scr]
  if {$::st == 0 && [string match "*rive name*" $s]} { ::snap drive; type "%(drv)s"; set ::st 1 }
  if {$::st == 1 && [string match "*1 - *" $s]} {
    ::snap menu; type "%(menu)s"; set ::st 2 }
  if {$::st == 2 && [string match "*trike a key*" $s]} { ::snap key; type "%(key)s"; set ::st 3 }
  after time 0.5 ::poll
}
after time 6 ::poll
after time %(end)s {
  ::snap end
  puts $::f "STATE $::st ON $::on"
  # OUR data at $01E0 -- ONLY once FMTB's end mark has fired: before it page 0 may still be the main ROM (the
  # call not returned), and the bytes there would be the reference BIOS's (the slip of 2026-12-04's first run)
  if {$::ret} { puts $::f "REGS $::regs" } else {
    puts $::f "REGS <not returned: not read>" }
  set ks [lsort -integer [dict keys $::pg]]
  set line ""
  foreach k $ks { append line [format "%%02X:%%d " $k [dict get $::pg $k]] }
  puts $::f "PAGES $line"
  close $::f
  exit
}
""" % {"out": out, "drv": drv, "menu": menu, "key": key, "end": a.end}
open(os.path.join(td, "s.tcl"), "w").write(tcl)
subprocess.run(omsx_preflight.guarded([OMSX, "-machine", a.machine, "-diska", dsk,
               "-command", "set renderer none; set sound_driver null", "-script", os.path.join(td, "s.tcl")]),
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
print(f"== {a.machine} answers {a.answers}")
print(open(out).read() if os.path.exists(out) else "<NO LOG>")
shutil.rmtree(td, ignore_errors=True)
