#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC (2026-12-03): a machine + the zerobas-disk extension (build/disk.rom in a cartridge slot), booted
from a COPY of msxdos103-cmd111.dsk -- with --nodos its MSXDOS.SYS entry deleted, so it starts in BASIC. Types the
--line strings (one per --step seconds, after --at) and dumps the screen text at the end. Black box: the screen only.
  python3 -u scratchpad/xfbvg.py [--machine Philips_VG_8020] [--nodos] --line 'PRINT 1' --line 'FILES' ..."""
import argparse
import os
import struct
import subprocess
import tempfile

DOS = os.path.expanduser("~/Documents/msx/msx/disks/msxdos103-cmd111.dsk")
ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="Philips_VG_8020")
ap.add_argument("--ext", default="zerobas-disk")
ap.add_argument("--no-ext", action="store_true")
ap.add_argument("--nodos", action="store_true")
ap.add_argument("--no-disk", action="store_true", help="no -diska (a machine with no drive refuses it)")
ap.add_argument("--disk", default=DOS, help="the image (copied)")
ap.add_argument("--line", action="append", default=[])
ap.add_argument("--at", type=float, default=20.0)
ap.add_argument("--step", type=float, default=8.0)
a = ap.parse_args()

img = bytearray(open(a.disk, "rb").read())
if a.nodos:
    bps, spc, rsv, nf, nroot, _, _, spf = struct.unpack_from("<HBHBHHBH", img, 11)
    root = (rsv + nf * spf) * bps
    for i in range(nroot):
        o = root + 32 * i
        if img[o:o + 11] == b"MSXDOS  SYS":
            img[o] = 0xE5
tmp = tempfile.mkdtemp(prefix="xfbvg_")
dsk, tcl, scr = (os.path.join(tmp, n) for n in ("a.dsk", "s.tcl", "screen.txt"))
open(dsk, "wb").write(img)
t = a.at
lines = ["set renderer none", "set sound_driver null", "set throttle off"]
for ln in a.line:
    esc = ln.replace("\\", "\\\\").replace("$", "\\$").replace('"', '\\"').replace("[", "\\[")
    lines.append(f'after time {t} {{ type "{esc}\\r" }}')
    t += a.step
lines.append(f'after time {t + a.step} {{ set f [open "{scr}" w]; fconfigure $f -translation binary; '
             f'puts -nonewline $f [format %c [debug read memory 0xFCAF]]; '
             f'puts -nonewline $f [debug read_block VRAM [expr {{[debug read memory 0xF922] + 256 * [debug read memory 0xF923]}}] 960]; '
             f'close $f }}')   # get_screen threw on zerobas's machine; byte 0 = SCRMOD, then from NAMBAS (2026-12-04: SCREEN 1)
lines.append(f"after time {t + a.step + 1} {{ exit }}")
open(tcl, "w").write("\n".join(lines) + "\n")
cmd = ["/opt/homebrew/bin/openmsx", "-machine", a.machine] + ([] if a.no_ext else ["-ext", a.ext]) + \
      ([] if a.no_disk else ["-diska", dsk]) + ["-script", tcl]
print(" ".join(cmd))
r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
print("openmsx rc", r.returncode, (r.stderr or "").strip()[-300:])
if os.path.exists(scr):
    raw = open(scr, "rb").read()
    mode, raw = raw[0], raw[1:]
    w = 40 if mode == 0 else 32
    raw = raw[:24 * w]
    print(f"SCRMOD {mode}")
    print("\n".join(raw[r:r + w].decode("latin1").rstrip() for r in range(0, len(raw), w)))
else:
    print("<no screen dump>")
