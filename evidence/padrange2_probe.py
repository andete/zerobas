#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PAD(0) to PAD(22), 255, 256 and -1 on MSX2 and up, nothing plugged in.

CLEAN-ROOM: one BASIC program and what it sends to the printer; no ROM byte is read.

    python3 -u evidence/padrange2_probe.py [MACHINE ...]
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "programs")]
import run_programs                         # noqa: E402

MACHINES = ["Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK",
            "zerobas_MSXTR_JP_DISK"]
PROGRAM = """10 ON ERROR GOTO 50:FOR I=0 TO 22:N=I:GOSUB 40:NEXT
20 N=255:GOSUB 40:N=256:GOSUB 40:N=-1:GOSUB 40:LPRINT:END
40 A=PAD(N):LPRINT A;:RETURN
50 LPRINT " E";MID$(STR$(ERR),2);:RESUME 60
60 RETURN
"""


def run(m):
    return " ".join(run_programs.run(m, "padrange", PROGRAM, disk_load=True)[1].split())


if __name__ == "__main__":
    ms = sys.argv[1:] or MACHINES
    with ThreadPoolExecutor(4) as ex:
        for m, r in zip(ms, ex.map(run, ms)):
            print(f"{m:24s}{r}")
