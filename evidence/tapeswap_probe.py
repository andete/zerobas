#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Tapes that go from one machine to another: what ours writes has to load on an original, and on ours.

    python3 evidence/tapeswap_probe.py [--write MACHINE...] [--read MACHINE...]

At 1200 and at 2400 baud each machine of --write puts a tokenised program, bytes and three text files on a new tape. Each machine of --read
loads all of it and compares every line. Without names: ours write; two originals and ours read. CLEAN-ROOM: our own programs, and what
they print.
"""
import argparse
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import basrun  # noqa: E402
import probe_tmp  # noqa: E402

OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK"]
REFS = ["Philips_NMS_8250", "Philips_VG_8020+Sony_HBD-F1"]
TCL = r"""proc sw_go {v} {
  if {$v == 1} {cassetteplayer new {%s}}
  if {$v == 2} {cassetteplayer insert {%s}; cassetteplayer play}
  if {$v == 3} {cassetteplayer eject}
}
debug set_watchpoint write_io 0x2E {} {sw_go $::wp_last_value}
"""
TEXT = 'STRING$(200,32+I*13+F)+"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"'
FILL = "FOR I=0 TO 700:POKE &HC000+I,(I*7+I\\256) AND 255:NEXT"


def tape(machine, baud):
    return probe_tmp.tmp("tapeswap" + "".join(c for c in machine if c.isalnum()) + str(baud)) + ".wav"


def write(job):
    machine, baud = job
    program = [f"10 CLEAR 1000,&HBFFF:SCREEN ,,,{baud // 1200}:{FILL}:OUT &H2E,1", '20 BSAVE"CAS:B",&HC000,&HC2BC',
               f'30 FOR F=1 TO 3:OPEN"CAS:F"FOR OUTPUT AS#1:FOR I=1 TO 6:PRINT#1,{TEXT}:NEXT:CLOSE:NEXT', '40 OUT &H2E,3:LPRINT"written"']
    return job, basrun.one(machine, program, {}, 900, TCL % ((tape(*job),) * 2)).printer == ["written"]


def read(job):
    machine, writer, baud = job
    program = ["10 CLEAR 1000,&HBFFF:ON ERROR GOTO 90:OUT &H2E,2", '20 BLOAD"CAS:B":FOR I=0 TO 700:IF PEEK(&HC000+I)<>((I*7+I\\256) AND 255) THEN LPRINT"byte"I',
               '30 NEXT:FOR F=1 TO 3:E=0:OPEN"CAS:F"FOR INPUT AS#1:FOR I=1 TO 6:LINE INPUT#1,A$', f'40 IF A$<>{TEXT} THEN LPRINT"file"F;"line"I',
               '50 NEXT:CLOSE:NEXT:LPRINT"good":END', '90 LPRINT"error"ERR"in"ERL:END']
    a = basrun.one(machine, program, {}, 600, TCL % ((tape(writer, baud),) * 2))
    return job, " ".join(a.printer) or "never came back"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", nargs="+", default=OURS)
    ap.add_argument("--read", nargs="+", default=REFS + OURS)
    a = ap.parse_args()
    jobs = [(m, b) for m in a.write for b in (1200, 2400)]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        unwritten = [j for j, ok in pool.map(write, jobs) if not ok]
        for m, b in unwritten:
            print(f"{m} at {b} baud: did not write its tape")
        got = list(pool.map(read, [(r, m, b) for m, b in jobs if (m, b) not in unwritten for r in a.read]))
    bad = len(unwritten)
    for (reader, writer, baud), text in got:
        if text != "good":
            bad += 1
            print(f"{writer} at {baud} baud, read on {reader}: {text}")
    print(f"tapes swapped: {len(got)} readings, {bad} wrong")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
