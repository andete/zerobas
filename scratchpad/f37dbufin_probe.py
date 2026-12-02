#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CTLOUTPUT (2), 2026-12-02: the line-editing keys through $F37D's BUFIN ($0A) called from a DISK BASIC program,
CF-3300 vs zerobas.

A copy of disk/test720.dsk gets an ASCII AUTOEXEC.BAS: it fills a 10-character BUFIN buffer at $D100 with $EE (its
size byte 10), POKEs `LD DE,$D100 / LD C,$0A / CALL $F37D / RET` at $D000, calls it (USR), then POKEs $5A at $D0F0
-- "BUFIN came back" -- and loops. At 30 s the harness types `AB`, the key (CTRL held in the key matrix, row 6
bit 1, around the letter), `CD` and Enter, as disk_probe_bufinctl.py does under MSX-DOS; at 45 s it reads $D0F0 and
the buffer, and the screen's last rows.
    RETURNED <count> <chars>   BUFIN came back with that line
    LEFT                       no marker: the program did not get past the call (the screen says why)
Black box: our disk image, our program; typed keys in, RAM and the screen out.
    python3 -u scratchpad/f37dbufin_probe.py [KEY ...]     (default C S X E P U)
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk")]
import omsx_preflight  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

KEYS = sys.argv[1:] or ["C", "S", "X", "E", "P", "U"]
MACHINES = (("CF", "National_CF-3300"), ("ZB", "C-BIOS_MSX1_EU_REPACK_DISK"))
PROG = (b"10 FOR I=0 TO 31:POKE &HD100+I,&HEE:NEXT:POKE &HD100,10:POKE &HD0F0,0\r\n"
        b"20 FOR I=0 TO 8:READ A$:POKE &HD000+I,VAL(\"&H\"+A$):NEXT\r\n"
        b"30 DATA 11,00,D1,0E,0A,CD,7D,F3,C9\r\n"
        b"40 DEFUSR=&HD000:X=USR(0):POKE &HD0F0,&H5A\r\n"
        b"50 GOTO 50\r\n\x1a")


def run(machine, key):
    td = tempfile.mkdtemp(prefix="f37dbuf_")
    dsk = os.path.join(td, "d.dsk")
    img = bytearray(open(os.path.join(REPO, "disk", "test720.dsk"), "rb").read())
    fat12_add(img, "AUTOEXEC", "BAS", PROG)
    open(dsk, "wb").write(img)
    out = os.path.join(td, "o.txt")
    t = 31.0
    tcl = ["set throttle off", 'after time 30.00 {type "AB"}',
           f"after time {t:.2f} {{keymatrixdown 6 2}}", f"after time {t + 0.1:.2f} {{type {key.lower()}}}",
           f"after time {t + 0.5:.2f} {{keymatrixup 6 2}}", f'after time {t + 1.0:.2f} {{type "CD\\r"}}',
           f"after time 45 {{ set f [open {{{out}}} w]; binary scan [debug read_block memory 0xD0F0 48] H* m; "
           "puts $f $m; if {[debug read memory 0xFCAF] == 0} {set b [expr {[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}]; set w 40} "
           "else {set b [expr {[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}]; set w 32}; "
           "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $f \"$w $h\"; close $f; exit }"]
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write("\n".join(tcl) + "\n")
    subprocess.run(omsx_preflight.guarded([shutil.which("openmsx") or "openmsx", "-machine", machine, "-diska", dsk,
                                           "-command", "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    if not os.path.exists(out):
        return "NO READING", []
    ln = open(out).read().split("\n")
    mem = bytes.fromhex(ln[0].strip())
    w, h = ln[1].split()
    txt = "".join(chr(c) if 32 <= c < 127 else " " for c in bytes.fromhex(h))
    rows = [r.rstrip() for r in (txt[i:i + int(w)] for i in range(0, len(txt), int(w))) if r.strip()]
    buf = mem[16:]
    if mem[0] == 0x5A:
        n = buf[1]
        return f"RETURNED {n} {buf[2:2 + n].hex(' ')}", rows[-7:]
    return "LEFT", rows[-7:]


for k in KEYS:
    got = {tag: run(m, k) for tag, m in MACHINES}
    same = got["CF"][0] == got["ZB"][0]
    print(f"{'SAME    ' if same else 'DIVERGES'} ^{k}  CF {got['CF'][0]:28s} ZB {got['ZB'][0]}")
    for tag in ("CF", "ZB"):
        print(f"            {tag} screen: " + " / ".join(got[tag][1]))
