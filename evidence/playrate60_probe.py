#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How many ticks of TIME a PLAY takes on 50 Hz and 60 Hz machines.

CLEAN-ROOM: one BASIC program and what it sends to the printer; no ROM byte is read.

    python3 -u evidence/playrate60_probe.py [MACHINE ...]

Each tune starts on a fresh tick and is played three times.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "programs")]
import run_programs                         # noqa: E402

TUNES = ["T120O4L8CDEFGABO5C", "T120L4C", "T120L4CC", "T120L1C", "T255L64CCCC", "T32L4C", "T120R4C", "T150L4CCCC", "T120L4C.", "T120L4C..",
         "T100L16CCCC", "T77L7CC", "T200L12CCC", "T32L1CC"]
MACHINES = ["Philips_NMS_8250", "Sony_HB-F1XD", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK",
            "zerobas_MSXTR_JP_DISK"]
PROGRAM = "10 CLEAR 500:DEFINT A-Z\n" + "".join(f'{20 + i} DATA "{t}"\n' for i, t in enumerate(TUNES)) + \
    f"50 FOR I=1 TO {len(TUNES)}:READ A$:FOR J=1 TO 3:T=TIME\n60 IF T=TIME THEN 60\n70 TIME=0:PLAY A$\n80 IF PLAY(0) THEN 80\n" \
    "90 LPRINT TIME;:NEXT:LPRINT:NEXT\n"


def run(m):
    return run_programs.run(m, "playrate", PROGRAM, disk_load=True)[1].replace("\r", "").split("\n")


if __name__ == "__main__":
    ms = sys.argv[1:] or MACHINES
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(run, ms))
    print("| tune | " + " | ".join(m if m[0] == "z" else m.split("_", 1)[1] for m in ms) + " |")
    for i, t in enumerate(TUNES):
        print(f"| {t} | " + " | ".join(" ".join(r[i].split()) if i < len(r) else "?" for r in res) + " |")
