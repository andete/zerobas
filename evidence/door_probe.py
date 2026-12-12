#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW, Joost 2026-11-28 "Is there no way to figure this out correctly?": what does the reference's 5-byte
$F37D door need from PAGE 0? Our own code (door_probe.asm) calls $F37D (BDOS 12, the version) twice from BASIC: once with
page 0 the BIOS (the control) and once with page 0 switched to RAM -- the SDSNAT1C situation -- holding OUR trap at
$0030 (a CALLF through RST 30h would run it) and our interrupt acknowledger at $0038. Recorded: did the call return
and with what HL, did our trap run, the interrupts taken, the ADDRESSES read in $0000-$003F and the VALUES written
to the slot port $A8 during the call. Our bytes, addresses and I/O values only -- no reference code byte, no PC.
    python3 -u scratchpad/door_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
binf = os.path.join(tempfile.mkdtemp(), "door.bin")
subprocess.run(["pasmo", "--bin", os.path.join(HERE, "door_probe.asm"), binf], check=True)
CODE = open(binf, "rb").read()
LINES = ["10 CLEAR 200,&HCFFF",
         f"20 FOR I=0 TO {len(CODE) - 1}:READ X:POKE &HD000+I,X:NEXT:DEFUSR=&HD000",
         "30 FOR M=1 TO 0 STEP -1:POKE &HD3DC,M:Q=USR(0)",
         '40 PRINT "[M";M;PEEK(&HD3D9);PEEK(&HD3DA);PEEK(&HD3DB);HEX$(PEEK(&HD3D6)*256+PEEK(&HD3D5));"]":NEXT']
for i in range(0, len(CODE), 40):
    LINES.append(f"{100 + i // 40} DATA " + ",".join(str(b) for b in CODE[i:i + 40]))
LINES.append("RUN")
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    fl = os.path.join(td, "out.txt")
    typed = "".join(ln.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]") + "\\r"
                    for ln in LINES)
    tcl = "\n".join([
        "set throttle off", f"set ::fl [open {{{fl}}} w]", "set ::on 0", "set ::rd [dict create]", "set ::a8 {}",
        "proc rd16 {a} { expr {[debug read memory $a] + 256*[debug read memory [expr {$a+1}]]} }",
        "debug set_watchpoint write_mem 0xD3C0 {} { set ::on 1; set ::rd [dict create]; set ::a8 {} }",
        "debug set_watchpoint write_mem 0xD3C1 {} { if {$::on} { set ::on 0; "
        "puts $::fl \"WIN mode=[debug read memory 0xD3DC] reads=[dict keys $::rd] a8=$::a8\"; flush $::fl } }",
        "debug set_watchpoint read_mem {0x0000 0x003F} {} { if {$::on} { dict incr ::rd [format %02X $::wp_last_address] } }",
        "debug set_watchpoint write_io 0xA8 {} { if {$::on && [llength $::a8] < 40} { lappend ::a8 [format %02X $::wp_last_value] } }",
        "after time 14 { type \"\\r\" }",
        f"after time 22 {{ type \"{typed}\" }}",
        "after time 140 { if {[debug read memory 0xFCAF] == 0} {set b [rd16 0xF3B3]; set w 40} else {set b [rd16 0xF3BD]; set w 32}; "
        "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $::fl \"SCREEN $w $h\"; close $::fl; exit }"])
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=open(os.path.join(td, "err.txt"), "w"), stderr=subprocess.STDOUT, timeout=900)
    print(f"== {m}   (log {td})")
    for ln in open(fl).read().splitlines():
        if ln.startswith("WIN "):
            print("   " + ln)
        if ln.startswith("SCREEN "):
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            for r in range(24):
                t = "".join(chr(c) if 32 <= c < 127 else "." for c in b[r * w:(r + 1) * w])
                if "[M" in t or "rror" in t:
                    print("   |", t.rstrip())
