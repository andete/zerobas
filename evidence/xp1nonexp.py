#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-P1NONEXP (2026-12-03): the disk ROM in a NON-EXPANDED cartridge slot (openMSX extension zerobas-disk, which
loads build/disk.rom) vs the expanded slot 3-1 (C-BIOS_MSX1_EU_REPACK_DISK). MSX-DOS 1 disk + a 32 KB random
SRC.BIN; `COPY SRC.BIN BIG.ROM` at A>; the image read back on the host: BIG.ROM == SRC.BIN?
  python3 -u scratchpad/xp1nonexp.py [--machine M] [--ext E | --no-ext] [--size N]"""
import argparse
import hashlib
import os
import random
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
from disk_probe_bdos import fat12_add  # noqa: E402
from diskbasic_probe_copy import fat12_read  # noqa: E402

DOS = os.path.expanduser("~/Documents/msx/msx/disks/msxdos103-cmd111.dsk")

ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="C-BIOS_MSX1_EU")
ap.add_argument("--ext", default="zerobas-disk")
ap.add_argument("--no-ext", action="store_true")
ap.add_argument("--size", type=int, default=32768)
ap.add_argument("--run", type=float, default=120.0, help="emulated seconds before exit")
a = ap.parse_args()

rom = open(os.path.join(REPO, "build/disk.rom"), "rb").read()
print("build/disk.rom sha1", hashlib.sha1(rom).hexdigest())
src = bytes(random.Random(330).getrandbits(8) for _ in range(a.size))
img = bytearray(open(DOS, "rb").read())
fat12_add(img, "SRC", "BIN", src)
tmp = tempfile.mkdtemp(prefix="xp1nonexp_")
dsk = os.path.join(tmp, "a.dsk")
open(dsk, "wb").write(img)
tcl = os.path.join(tmp, "s.tcl")
scr = os.path.join(tmp, "screen.txt")
open(tcl, "w").write(f"""set renderer none
set sound_driver null
set throttle off
after time 20 {{ type "\\r" }}
after time 30 {{ type "COPY SRC.BIN BIG.ROM\\r" }}
after time {a.run - 1} {{ set f [open "{scr}" w]; puts $f [get_screen]; close $f }}
after time {a.run} {{ exit }}
""")
cmd = ["/opt/homebrew/bin/openmsx", "-machine", a.machine]
if not a.no_ext:
    cmd += ["-ext", a.ext]
cmd += ["-diska", dsk, "-script", tcl]
print(" ".join(cmd))
r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
print("openmsx rc", r.returncode, (r.stderr or "").strip()[-400:])
print("SCREEN:"); print(open(scr).read() if os.path.exists(scr) else "<no screen dump>")
out = open(dsk, "rb").read()
big = fat12_read(out, "BIG     ROM")
if big is None:
    print("RESULT: BIG.ROM absent")
    sys.exit(1)
bad = [i for i in range(min(len(big), len(src))) if big[i] != src[i]]
print("BIG.ROM", len(big), "B; SRC.BIN", len(src), "B; differing bytes", len(bad),
      ("first %04X last %04X" % (bad[0], bad[-1])) if bad else "")
print("RESULT:", "IDENTICAL" if (not bad and len(big) == len(src)) else "WRONG")
