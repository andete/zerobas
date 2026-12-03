#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which disk error TEXTS does MS-BASIC itself carry, and which does a disk ROM supply? (D-FOREIGNBASIC step 3a's
open question, 2026-12-03.) `ERROR n` typed for n = 50..71 on a VG-8020 with no disk ROM, then with a reference disk
interface (the Philips NMS 1200) -- the printed line read off the screen. Black box: the screen only.
    python3 -u scratchpad/xerrtexts.py"""
import os
import subprocess
import sys

CODES = [50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71]
SIDES = (("VG-8020, no disk ROM", ["--no-ext"]), ("VG-8020 + Philips NMS 1200", ["--ext", "Philips_NMS_1200"]),
         ("VG-8020 + zerobas disk ROM", []),
         ("zerobas DISK", ["--machine", "C-BIOS_MSX1_EU_REPACK_DISK", "--no-ext"]),
         ("zerobas NODISK", ["--machine", "C-BIOS_MSX1_EU_REPACK_NODISK", "--no-ext"]))
if len(sys.argv) > 1:                                   # e.g. `3 4 5`: only those sides (1-based)
    SIDES = tuple(SIDES[int(k) - 1] for k in sys.argv[1:])


def run(extra, codes):
    nodrive = "--no-ext" in extra and "C-BIOS_MSX1_EU_REPACK_DISK" not in extra
    disk = ["--no-disk"] if nodrive else ["--disk", "disk/test720.dsk"]   # no drive: no -diska
    cmd = [sys.executable, "-u", "scratchpad/xfbvg.py"] + extra + disk + ["--step", os.environ.get("XERR_STEP", "8"),
                                                                        "--line", "", "--line", ""]
    for n in codes:
        cmd += ["--line", f"ERROR {n}"]
    out = subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout.splitlines()
    got = {}
    for i, ln in enumerate(out):
        s = ln.strip()
        if s.startswith("ERROR ") and i + 1 < len(out):
            got[int(s.split()[1])] = out[i + 1].strip()
    return got


res = {}
for name, extra in SIDES:
    res[name] = {}
    step = int(os.environ.get("XERR_BATCH", "7"))       # 7 x 3 screen rows fit in 24; a slow host may need fewer
    for k in range(0, len(CODES), step):
        res[name].update(run(extra, CODES[k:k + step]))
for n in CODES:
    print(f"ERROR {n:2d}  " + "  |  ".join(f"{res[name].get(n, '<none>'):24s}" for name, _ in SIDES))
