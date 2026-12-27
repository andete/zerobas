#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2cells.py -- which cells ASCII's MSXDOS2.SYS takes its place, its stack and its drive from, found on OUR kernel.

    DOS2DISK=... [DOS2SYS=...] python3 probes/dos2/dos2cells.py [--rom build/dos2.rom]
When our kernel jumps to MSXDOS2.SYS at $0100, a cell gets another value. Then is noted: the return address of its first call of $F37D (its place), the
stack pointer at its first call of $F37A, and the first letter of the path it opens there. The cells were found by giving every unset word of
$F238-$F363 a value of its own; the rows show the three that matter, and two that do not.
CLEAN-ROOM: only our kernel runs. No byte of MSXDOS2.SYS is read; the path is read from our kernel's own copy of its parameter.
"""
import argparse
import os
import subprocess
import tempfile

import dos2entry as E
import probe_tmp  # noqa: F401

TCL = r"""
set throttle off
proc w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
set ::st 0; set ::seg 0; set ::r {}
proc say {} { set f [open {%(out)s} w]; puts $f $::r; close $f; exit }
debug set_bp 0x100 {} {
  if {!$::st && [reg sp] == 0xC1F8} { set ::st 1; foreach {a v} {%(poke)s} { debug write memory $a $v } 
  } elseif {[reg sp] > 0xE900 && [reg sp] < 0xEB40} { set ::seg [debug read ioports 0xFE] } }
debug set_bp 0xF37D {} { if {$::st == 1 && [reg c] == 2} { set ::st 2; append ::r [format "place %%04X" [w16 [reg sp]]] } }
debug set_bp 0xF37A {} { if {$::st == 2} { set ::st 3; append ::r [format "  stack %%04X" [reg sp]] }
  if {$::st == 3 && [reg c] != 0x43 && $::open} { append ::r [format "  drive %%c" [debug read {Main RAM} [expr {($::seg & 7) * 0x4000 + 0xD00}]]]; say }
  if {[reg c] == 0x43} { set ::open 1 } }
set ::open 0
after time 25 { append ::r "  (no more)"; say }
"""
ROWS = [("as our kernel sets them", ()), ("$F34B = $D800", (0xF34B, 0, 0xF34C, 0xD8)), ("$F2FE = $CAE0", (0xF2FE, 0xE0, 0xF2FF, 0xCA)), ("$F2FD = 2", (0xF2FD, 2)),
        ("$F349 = $D700", (0xF349, 0, 0xF34A, 0xD7)), ("HIMEM = $DA00", (0xFC4A, 0, 0xFC4B, 0xDA))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=os.path.join(E.ROOT, "build", "dos2.rom"))
    a = ap.parse_args()
    img, said = E.disk(b"\xc9")
    print("\n".join(said))
    for what, poke in ROWS:
        td = tempfile.mkdtemp(prefix="dos2cells_")
        dsk, out, tcl = (os.path.join(td, x) for x in ("d.dsk", "o", "t.tcl"))
        open(dsk, "wb").write(img)
        open(tcl, "w").write(TCL % {"out": out, "poke": " ".join(str(x) for x in poke)})
        subprocess.run(E.omsx_preflight.guarded([E.omsx_preflight.find_omsx(), "-machine", "Philips_NMS_8250", "-cart", a.rom, "-romtype", "MSXDOS2", "-diska", dsk,
                                                 "-command", "set renderer none; set sound_driver null", "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
        print(f"{what:26}{open(out).read().strip() if os.path.exists(out) else 'NO OUTPUT'}")


if __name__ == "__main__":
    main()
