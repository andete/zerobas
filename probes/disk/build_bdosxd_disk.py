#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Build the disk for BDOSXD.COM (D-DOSDRVBX2, 2026-12-02): a sequence of BDOS calls through $0005.

    python3 probes/disk/build_bdosxd_disk.py --dos-disk ~/Documents/msx/msx/disks/test.dsk --out /tmp/x.dsk \\
        --step 0x11:B --step 0x0F:A --step 0x12:B [--fcba 1:COMMAND.COM] [--fcbb 2:????????.???]
        [--fcba-ex N] [--add NAME.EXT:SIZE ...]

A step is FN:SEL[:DE]: SEL A = fcbA, B = fcbB, D = the DTA, N = DE as given (a number). Up to 8 steps. The capture
block is `recs`: 8 B per step (fn, A, B, C, D, E, H, L); then the DTA (128 B). Prints the capture command; a
drive-B prompt on a one-drive machine wants a key (`--keys " " --keys-at T`).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
from disk_probe_bdos import fat12_add  # noqa: E402
import probe_tmp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.join(HERE, "bdosxd.asm")
SYM_NAMES = ("done", "steps", "fcbA", "fcbB", "recs", "dta")
SEL = {"N": 0, "A": 1, "B": 2, "D": 3}


def name11(spec: str) -> bytes:
    base, _, ext = spec.upper().partition(".")
    return (base.ljust(8)[:8] + ext.ljust(3)[:3]).encode("ascii")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", action="append", default=[], help="FN:SEL[:DE], e.g. 0x11:B")
    ap.add_argument("--fcba", default="1:COMMAND.COM", help="DRIVE:NAME for fcbA")
    ap.add_argument("--fcbb", default="2:????????.???", help="DRIVE:NAME for fcbB")
    ap.add_argument("--fcba-ex", type=int, default=0, help="fcbA's +12, the extent (D-FCBEXTENT, 2026-12-03)")
    ap.add_argument("--add", action="append", default=[], help="NAME.EXT:SIZE -- a file of SIZE bytes ($5A) on the disk")
    a = ap.parse_args()
    if not 1 <= len(a.step) <= 8:
        sys.exit("give 1..8 --step")
    tmp = probe_tmp.tmp("bdosxd")
    os.makedirs(tmp, exist_ok=True)
    com, sym = os.path.join(tmp, "bdosxd.com"), os.path.join(tmp, "bdosxd.sym")
    subprocess.run(["pasmo", "--bin", ASM, com, sym], check=True, capture_output=True)
    addrs = {}
    for line in open(sym):
        name, _, rest = line.strip().partition("\t")
        if name.strip() in SYM_NAMES:
            addrs[name.strip()] = int(rest.strip().split()[-1].rstrip("H"), 16)
    b = bytearray(open(com, "rb").read())
    for i, st in enumerate(a.step):
        parts = st.split(":")
        fn, sel = int(parts[0], 0), SEL[parts[1].upper()]
        de = int(parts[2], 0) if len(parts) > 2 else 0
        o = addrs["steps"] - 0x100 + 4 * i
        b[o:o + 4] = bytes([fn, sel, de & 0xFF, de >> 8])
    for key, spec in (("fcbA", a.fcba), ("fcbB", a.fcbb)):
        drv, _, nm = spec.partition(":")
        o = addrs[key] - 0x100
        b[o] = int(drv)
        b[o + 1:o + 12] = name11(nm)
        if key == "fcbA":
            b[o + 12] = a.fcba_ex & 0xFF
    shutil.copyfile(a.dos_disk, a.out)
    img = bytearray(open(a.out, "rb").read())
    fat12_add(img, "BDOSXD", "COM", bytes(b))
    for spec in a.add:
        nm, _, size = spec.partition(":")
        base, _, ext = nm.upper().partition(".")
        fat12_add(img, base, ext, bytes([0x5A]) * int(size, 0))
    fat12_add(img, "AUTOEXEC", "BAT", b"BDOSXD\r\n")
    open(a.out, "wb").write(img)
    n = len(a.step)
    print(f"built {a.out}: {n} step(s); recs = {addrs['recs']:#06x} ({8 * n} B), dta = {addrs['dta']:#06x}")
    print("next: python3 probes/disk/disk_probe_diff.py capture "
          f"--at {addrs['done']:#06x} --arm-check-val 0x5d --settle 90 --machine both "
          f"--mem {addrs['recs']:#06x}:{8 * n:#x} --diska {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
