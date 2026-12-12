#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSSTANDIN (2026-12-03): what happens to an MSXDOS.SYS that CALLS before it lays a page 0 of its own?
Our own program, assembled for $0100 (where the boot loads and enters MSXDOS.SYS: MSX2 TH ch.3 1.3), replaces
MSXDOS.SYS's data on a copy of an MSX-DOS 1 disk. It counts its entries at $C000, keeps the registers it was
entered with, then makes ONE call (the --call row) and stores what came back, then a done marker, and loops:
  rdslt  A := (RAMAD3 $F344), HL := $C030 -> call $000C (RDSLT): A comes back at $C011
  f37d   C := $0C (version) -> call $F37D: A / HL at $C011 / $C012
  bdos   C := $0C -> call $0005: A / HL at $C011 / $C012
After --wait seconds the probe reads OUR markers ($C000..$C01F) and the slot selection -- black box: no ROM byte is
read, no reference RAM code.   python3 -u scratchpad/dosstandin_probe.py [--machine M] [--call rdslt|f37d|bdos]"""
import argparse
import os
import struct
import subprocess
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="C-BIOS_MSX1_EU_REPACK_DISK")
ap.add_argument("--call", default="f37d", choices=("rdslt", "f37d", "bdos", "none"))
ap.add_argument("--wait", type=float, default=25.0)
ap.add_argument("--disk", default=os.path.expanduser("~/Documents/msx/msx/disks/msxdos103-cmd111.dsk"))
ap.add_argument("--sample", action="store_true", help="every second from 2 s: the slot selection and the markers read "
                "through slot 3-0 ('slotted memory' $CC000 -- RAM, readable with any slot selected)")
a = ap.parse_args()

CALL = {"rdslt": ["  ld a, ($F344)", "  ld hl, $C030", "  call $000C", "  ld ($C011), a"],
        "f37d": ["  ld c, $0C", "  call $F37D", "  ld ($C011), a", "  ld ($C012), hl"],
        "bdos": ["  ld c, $0C", "  call $0005", "  ld ($C011), a", "  ld ($C012), hl"],
        "none": []}[a.call]
asm = ["  org $0100",
       "  ld ($C002), sp", "  ld ($C004), hl", "  ld ($C006), bc", "  ld ($C008), de",
       "  push af", "  pop hl", "  ld ($C00A), hl",
       "  ld hl, ($C01C)", "  ld de, $4B5A", "  or a", "  sbc hl, de", "  jr z, counted",   # signature 'ZK' at $C01C
       "  ld hl, $4B5A", "  ld ($C01C), hl", "  xor a", "  ld ($C000), a", "  ld ($C01F), a",
       "counted:", "  ld hl, $C000", "  inc (hl)",            # the entry count (RAM is not zeroed at power-on)
       "  ld a, $5A", "  ld ($C030), a",          # the byte RDSLT is to read back
       "  ld a, $11", "  ld ($C010), a"] + CALL + [   # $C010 = 'about to call'
       "  ld a, $AA", "  ld ($C01F), a",          # done
       "loop: jr loop"]
tmp = tempfile.mkdtemp(prefix="dosstandin_")
src, bin_, dsk, tcl, out = (os.path.join(tmp, n) for n in ("p.asm", "p.bin", "a.dsk", "s.tcl", "o.txt"))
open(src, "w").write("\n".join(asm) + "\n")
subprocess.run(["pasmo", src, bin_], check=True, capture_output=True)
prog = open(bin_, "rb").read()

img = bytearray(open(a.disk, "rb").read())
bps, spc, rsv, nf, nroot, _, _, spf = struct.unpack_from("<HBHBHHBH", img, 11)
root = (rsv + nf * spf) * bps
data = root + nroot * 32
for i in range(nroot):
    o = root + 32 * i
    if img[o:o + 11] == b"MSXDOS  SYS":
        clus = struct.unpack_from("<H", img, o + 26)[0]
        off = data + (clus - 2) * spc * bps
        assert len(prog) <= spc * bps, "one cluster"
        img[off:off + len(prog)] = prog
        struct.pack_into("<I", img, o + 28, len(prog))
        break
else:
    raise SystemExit("no MSXDOS.SYS on the disk")
open(dsk, "wb").write(img)
samp = []
if a.sample:
    samp = ['proc ::smp {n} { global ::f; puts $::f "T $n [slotselect] M [debug read_block {slotted memory} 0xCC000 32]"; '
            f'if {{$n < {int(a.wait)}}} {{ after time 1 [list ::smp [expr {{$n + 1}}]] }} }}',
            f'set ::f [open "{out}.s" w]', 'fconfigure $::f -translation binary', 'after time 2 {::smp 2}']
open(tcl, "w").write("\n".join(samp + [
    "set renderer none", "set sound_driver null", "set throttle off",
    f'after time {a.wait} {{ set f [open "{out}" w]; fconfigure $f -translation binary; '
    'puts $f "MARK [debug read_block memory 0xC000 32]"; '
    'puts $f "SLOTS [slotselect]"; close $f }',
    f"after time {a.wait + 1} {{ exit }}"]) + "\n")
r = subprocess.run(["/opt/homebrew/bin/openmsx", "-machine", a.machine, "-diska", dsk, "-script", tcl],
                   capture_output=True, text=True, timeout=300)
if not os.path.exists(out):
    raise SystemExit(f"no reading (openmsx rc {r.returncode}): {r.stderr[-300:]}")
t = open(out, "rb").read().decode("latin1")
mark = t.split("MARK ", 1)[1].split("\nSLOTS", 1)[0].encode("latin1")
m = mark[:32]
w = lambda k: m[k] | m[k + 1] << 8
print(f"{a.machine:30s} call={a.call:5s} entries={m[0]} SP={w(2):04X} HL={w(4):04X} BC={w(6):04X} DE={w(8):04X} "
      f"AF={w(10):04X} called={m[16] == 0x11} done={m[31] == 0xAA} A={m[17]:02X} HL'={w(18):04X}")
print("  slots:", " ".join(t.split("SLOTS ", 1)[1].split()))
if a.sample and os.path.exists(out + ".s"):
    raw = open(out + ".s", "rb").read().decode("latin1")
    for row in raw.split("T ")[1:]:
        head, mm = row.split(" M ", 1)
        mb = mm.encode("latin1")[:32]
        print(f"  t={' '.join(head.split()[:1])}s {' '.join(head.split()[1:])} | n={mb[0]} called={mb[16] == 0x11} "
              f"done={mb[31] == 0xAA} A={mb[17]:02X} HL={mb[18] | mb[19] << 8:04X}")
