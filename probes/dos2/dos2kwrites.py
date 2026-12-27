#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2kwrites.py -- which addresses from $F1C9 to $F37F kernel 2.20 writes, and at what moment: where our kernel may keep something of its own.

    DOS2DISK=... [DOS2SYS=...] python3 probes/dos2/dos2kwrites.py          (the variables: dos2entry.py)
Two runs on an NMS 8250: with a system disk (start, commands, BASIC, CALL SYSTEM), and with no disk (start into BASIC).
CLEAN-ROOM (Joost, 2026-12-27: "Yes", the addresses in this range that kernel 2.20 writes, addresses only): no value and no code address is noted, and
nothing is read from the kernel. Left out: what the BIOS, BASIC, the machine's own disk ROM, MSXDOS2.SYS and programs write.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dos2entry as E  # noqa: E402  (puts probes/lib on the path)
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401

TCL = r"""
set throttle off
set ::phase INIT; set ::order INIT; set ::on 0
proc phase {p} { set ::phase $p; if {$p ni $::order} { lappend ::order $p } }
proc w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc kernel {} {
  set pc [reg pc]; set s [get_selected_slot [expr {$pc >> 14}]]
  if {$pc >= 0x4000 && $pc < 0x8000 && [lindex $s 0] in {1 2}} { set ::on 1; return 1 }
  if {!$::on || [lindex $s 0] == 0 || $s eq "3 3"} { return 0 }
  if {$pc < 0x4000 && ([debug read ioports 0xFC] & 7) == 3} { return 0 }
  if {$pc >= 0xD600 && $pc < [w16 0xFC4A]} { return 0 }
  return 1 }
debug set_watchpoint write_mem {0xF1C9 0xF37F} {[kernel]} { dict set ::w($::phase) $::wp_last_address 1 }
debug set_bp 0xFECB {$::on && $::phase eq "INIT"} { phase "the first H.RUNC, the kernel's start" }
debug set_bp 0xC01E {$::phase ne "INIT"} { phase "the boot sector called" }
debug set_bp 0x0100 {([debug read ioports 0xFC] & 7) == 3 && [string match "the boot*" $::phase]} { phase "MSXDOS2.SYS started" }
%(steps)s
after time %(end)d { set f [open {%(out)s} w]
  foreach p $::order { set l {}; if {[info exists ::w($p)]} { set l [lsort -integer [dict keys $::w($p)]] }
    set r {}; set a -1; set b -9
    foreach x $l { if {$x != $b + 1} { if {$a >= 0} { lappend r [format %%04X-%%04X $a $b] }; set a $x }; set b $x }
    if {$a >= 0} { lappend r [format %%04X-%%04X $a $b] }
    puts $f "$p: $r" }
  puts $f "SCREEN [string map {\n /} [get_screen]]"; close $f; exit }
"""
DISK = ["DIR", "COPY T.TXT U.TXT", "TYPE U.TXT", "VERIFY ON", "BASIC", "FILES", '10 OPEN"X.DAT"FOR OUTPUT AS#1:PRINT#1,1:CLOSE:SAVE"Y.BAS"', "RUN",
        'LOAD"Y.BAS"', "CALL SYSTEM", "DIR", "BASIC", "PRINT 1"]
NONE = ["PRINT 1", "FILES", "CALL RAMDISK(64)", 'SAVE"H:Z.BAS"', "CALL SYSTEM", "PRINT 2"]


def run(job):
    name, disk, steps, first, td = job
    out, tcl = (os.path.join(td, f"{name}.{x}") for x in ("out", "tcl"))
    s = "".join('after time %d { phase {typed: %s}; __key {%s}; __key "\\r" }\n' % (first + 7 * i, c, c) for i, c in enumerate(steps))
    open(tcl, "w").write(omsx_repl.key_proc() + TCL % {"out": out, "steps": s, "end": first + 7 * len(steps)})
    d = ["-diska", disk] if disk else []
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *E.KERNELS["220"], *d, "-command", "set renderer none; set sound_driver null",
                                               "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=100)
    return open(out).read().splitlines() if os.path.exists(out) else ["NO OUTPUT " + p.stderr.decode(errors="replace")[-400:]]


def main():
    td = tempfile.mkdtemp(prefix="dos2kwrites_")
    E.BATCH = []
    img, _ = E.disk(b"\xc9")
    dsk = os.path.join(td, "a.dsk")
    open(dsk, "wb").write(img)
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        for title, lines in zip(("a system disk", "no disk"), ex.map(run, [("a", dsk, DISK, 25, td), ("b", None, NONE, 40, td)])):
            print(f"===== kernel 2.20, {title}")
            for x in lines:
                print(x, file=sys.stderr if x.startswith("SCREEN") else sys.stdout)


if __name__ == "__main__":
    main()
