#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PLAY after a program switches between 50 and 60 Hz with VDP(10): does a note's number of ticks change?

CLEAN-ROOM: one BASIC program and what it sends to the printer; no ROM byte is read.

    python3 -u evidence/playswitch_probe.py [MACHINE ...]

Each row: bit 1 of VDP(10) (2 = 50 Hz), then the ticks of TIME for T120L4C, T120L1C and T120O4L8CDEFGABO5C.
The order is as started, 60 Hz, 50 Hz, 60 Hz.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "programs")]
import run_programs                         # noqa: E402

MACHINES = ["Philips_NMS_8250", "Sony_HB-F700P", "Sony_HB-F1XD", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2_EU_DISK",
            "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
PROGRAM = """10 CLEAR 500:DEFINT A-Z:GOSUB 100
20 VDP(10)=VDP(10) AND 253:GOSUB 100
30 VDP(10)=VDP(10) OR 2:GOSUB 100
40 VDP(10)=VDP(10) AND 253:GOSUB 100:END
100 LPRINT VDP(10) AND 2;:RESTORE:FOR I=1 TO 3:READ A$:T=TIME
110 IF T=TIME THEN 110
120 TIME=0:PLAY A$
130 IF PLAY(0) THEN 130
140 LPRINT TIME;:NEXT:LPRINT:RETURN
200 DATA "T120L4C","T120L1C","T120O4L8CDEFGABO5C"
"""


def run(m):
    return run_programs.run(m, "playswitch", PROGRAM, disk_load=True)[1].replace("\r", "").split("\n")


if __name__ == "__main__":
    ms = sys.argv[1:] or MACHINES
    with ThreadPoolExecutor(4) as ex:
        for m, r in zip(ms, ex.map(run, ms)):
            print(f"{m:24s}" + " | ".join(" ".join(x.split()) for x in r if x.strip()))
