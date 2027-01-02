#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Does a machine read back what it writes, as it starts? Our MSX2+ and turbo R do, our MSX1 and MSX2 don't.

A BASIC program saves 16 KB, and the commands that reach the disk chip are counted. The originals differ: the FS-A1WSX and the FS-A1GT
read everything back, whatever VERIFY says, and the CF-3300 starts with VERIFY on; the VG-8020 with an NMS 1200 starts with it off.

CLEAN-ROOM: our own program on our own machines; the commands written to the disk chip's register are watched.

    python3 probes/disk/verifystart_probe.py
"""
import concurrent.futures as cf
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "dos2")]
import basrun  # noqa: E402
import probe_tmp  # noqa: E402,F401
from dos2verify_probe import TCL  # noqa: E402

READS_BACK = {"zerobas_MSX1_EU_DISK": False, "zerobas_MSX2_EU_DISK": False, "zerobas_MSX2P_JP_DISK": True, "zerobas_MSXTR_JP_DISK": True}
PROGRAM = '10 OUT &H2E,1:BSAVE"W.BIN",&H8000,&HBFFF:OUT &H2E,2:LPRINT"END"\n'


def one(machine):
    log = tempfile.mktemp(prefix="verifystart_")
    a = basrun.run(PROGRAM, [machine], before=TCL % log, limit=90)[machine]
    sent = open(log).read().split() if os.path.exists(log) else []
    return machine, a.error, sent.count("W"), sent.count("r")


def main():
    bad = 0
    with cf.ThreadPoolExecutor(4) as ex:
        for machine, error, written, read in ex.map(one, READS_BACK):
            ok = not error and written >= 32 and (read >= written if READS_BACK[machine] else read < 5)
            bad += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {machine}: {written} sectors written, {read} read {error or ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
