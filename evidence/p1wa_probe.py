#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW (Joost "investigated further"): how does the reference store a sector into PAGE-1 RAM when the call
comes from BASIC (zerobas's P1_BLIT case)? p1multi's own USR code (a 2-sector DSKIO through CALSLT into $7E00, the
first sector in page 1) with two marker stores around the call; while between them, every ADDRESS written in
$C000-$F37F outside the probe's own $D000-$D7FF is recorded -- never a value, never a PC (clean room). A RAM-code
span the reference lays per call would show as a run written there; its buffers as 512 B runs.
    python3 -u scratchpad/p1wa_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
SECTOR = 1300
PAT = bytes(((i * 29) + 7) & 0xFF for i in range(512))
CODE = [0x21, 0x00, 0x80, 0x11, 0x00, 0xD4, 0x01, 0x00, 0x02, 0xED, 0xB0,
        0x3E, 0x01, 0x32, 0xF0, 0xD3,                                        # marker ON
        0x3E, 0x00, 0x06, 0x02, 0x0E, 0xF9,
        0x11, SECTOR & 255, SECTOR >> 8, 0x21, 0x00, 0x7E, 0xB7,
        0xFD, 0x21, 0x00, 0x00,
        0xDD, 0x21, 0x10, 0x40, 0xCD, 0x1C, 0x00, 0xFB,
        0x32, 0xF1, 0xD3,                                                    # marker OFF
        0xF5, 0xE1, 0x22, 0x00, 0xD2,
        0x21, 0x00, 0x80, 0x11, 0x00, 0xD6, 0x01, 0x00, 0x02, 0xED, 0xB0,   # $8000 -> $D600 (the 2nd sector)
        0x21, 0x00, 0xD4, 0x11, 0x00, 0x80, 0x01, 0x00, 0x02, 0xED, 0xB0,
        0xC9]
IYH = CODE.index(0xFD) + 3
LINES = ["10 CLEAR 200,&HCFFF",
         f"20 FOR I=0 TO {len(CODE) - 1}:READ X:POKE &HD000+I,X:NEXT",
         f"30 POKE &HD000+{IYH},PEEK(&HFB22):DEFUSR=&HD000:Q=USR(0)",
         '40 PRINT "[F";HEX$(PEEK(&HD201));" ";HEX$(PEEK(&HD200));" ";HEX$(PEEK(&HD600));" ";HEX$(PEEK(&HD7FF));"]"',

         "60 DATA " + ",".join(str(b) for b in CODE), "RUN"]


def runs(addrs):
    out, st, pv = [], None, None
    for a_ in sorted(addrs):
        if st is None or a_ != pv + 1:
            if st is not None:
                out.append((st, pv))
            st = a_
        pv = a_
    if st is not None:
        out.append((st, pv))
    return " ".join(f"${lo:04X}-${hi:04X}({hi - lo + 1})" if hi > lo else f"${lo:04X}" for lo, hi in out)


for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    img[(SECTOR + 1) * 512:(SECTOR + 2) * 512] = PAT
    open(dsk, "wb").write(img)
    fl = os.path.join(td, "cells.txt")
    typed = "".join(ln.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]") + "\\r"
                    for ln in LINES)
    tcl = "\n".join([
        "set throttle off", f"set ::fl [open {{{fl}}} w]", "set ::on 0", "set ::cells [dict create]",
        "set ::onc 0; set ::offc 0",
        "debug set_watchpoint write_mem 0xD3F0 {} { set ::on 1; incr ::onc; puts $::fl \"ON $::onc [machine_info time] [format %02X [debug read memory 0x8000]] n=$::n\" }",
        "debug set_watchpoint write_mem 0xD3F1 {} { incr ::offc; puts $::fl \"OFF $::onc $::offc $::on [format %04X [reg SP]] [machine_info time] [format %02X [debug read memory 0x8000]] n=$::n\"; set ::on 0; puts $::fl \"CELLS $::n/$::all/A8=$::a8 [dict keys $::cells]\"; flush $::fl }",
        "set ::n 0",
        "set ::all 0",
        "set ::a8 0",
        "debug set_watchpoint write_io 0xA8 {} { if {$::on} { incr ::a8 } }",
        "debug set_watchpoint write_mem {0x4000 0xFFFF} {} { incr ::all; if {!$::on} return; incr ::n; set a $::wp_last_address; "
        "if {($a < 0xD000 || $a > 0xD7FF) && ($a < 0x7E00 || $a > 0x81FF) && $a < 0xF380} { dict set ::cells $a 1 } }",
        "after time 14 { type \"\\r\" }",
        f"after time 22 {{ type \"{typed}\" }}",
        "proc rd16 {a} { expr {[debug read memory $a] + 256*[debug read memory [expr {$a+1}]]} }",
        "after time 120 { if {[debug read memory 0xFCAF] == 0} {set b [rd16 0xF3B3]; set w 40} else {set b [rd16 0xF3BD]; set w 32}; "
        "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $::fl \"SCREEN $w $h\"; "
        "close $::fl; exit }"])
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=open(os.path.join(td, "err.txt"), "w"), stderr=subprocess.STDOUT, timeout=900)
    print(f"== {m}   (log {td})")
    for ln in open(fl).read().splitlines():
        if ln.startswith("SCREEN ") and os.environ.get("SCREEN") == "1":
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            for r in range(24):
                t = "".join(chr(c) if 32 <= c < 127 else "." for c in b[r * w:(r + 1) * w]).rstrip()
                if t:
                    print("   |", t)
    # the LAST window: on the CF-3300 $D3F0 / $D3F1 are also written in pairs during boot (SP $3000, $F374)
    cl = next((ln for ln in reversed(open(fl).read().splitlines()) if ln.startswith("CELLS")), None)
    if cl is None:
        print("   THE CALL NEVER COMPLETED (no OFF marker) -- instrument failed, not a finding")
        continue
    print(f"   {cl.split()[1]} writes in $4000-$FFFF during the page-1 DSKIO; addresses outside the probe's own and the"
          f" two destinations, below $F380: {runs(int(x) for x in cl.split()[2:]) or '-'}")
