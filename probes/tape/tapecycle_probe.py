#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The halves of the tone around the boundary of two bytes, for callers of TAPOUT ($00ED) that take longer and longer.

    python3 probes/tape/tapecycle_probe.py --record         four originals, to evidence/tapecycle_probe.out
    python3 probes/tape/tapecycle_probe.py --check [OURS]   ours against that: the same halves high and low, each within 8 %

A program of ours writes a short leader and twelve bytes $55 with TAPOON and TAPOUT, and waits between two bytes, longer each time. On the
originals every cycle is low first, and the line goes low before TAPOUT returns: the wait is in the start bit's low half. CLEAN-ROOM: our
own program; what comes back are the writes to the PPI's cassette output, with their time.
"""
import concurrent.futures
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import basrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "tapecycle_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK"]
WAITS = [1, 1, 1, 5, 9, 13, 17, 21, 25, 30, 40, 60]             # rounds of djnz, 14 T each
CODE = [0xAF, 0xCD, 0xEA, 0x00,                                 # xor a / call TAPOON
        0x21, 0x60, 0xC0,                                       # ld hl,the waits
        0x46, 0x23, 0x10, 0xFE,                                 # next: ld b,(hl) / inc hl / djnz $
        0x3E, 0x55, 0xE5, 0xCD, 0xED, 0x00, 0xE1,               # ld a,$55 / push hl / call TAPOUT / pop hl
        0x7E, 0xB7, 0x20, 0xF1,                                 # ld a,(hl) / or a / jr nz,next
        0xCD, 0xF0, 0x00, 0xC9]                                 # call TAPOOF / ret
CLOCK = 3579545
BYTE = 2 + 4 * 4 + 4 * 2 + 8                                    # halves of a byte $55: start bit, ones, zeros, stop bits
TCL = r"""set ::tc_f [open {%s} w]
proc tc_put {p} { puts $::tc_f "[format %%.9f [machine_info time]] $p $::wp_last_value" }
proc tc_go {v} {
  if {$v != 1} { close $::tc_f; return }
  cassetteplayer new {%s.wav}
  debug set_watchpoint write_io 0xAA {} {catch {tc_put AA}}
  debug set_watchpoint write_io 0xAB {} {catch {tc_put AB}}
}
debug set_watchpoint write_io 0x2E {} {tc_go $::wp_last_value}
"""


def one(job):
    machine, baud = job
    log = probe_tmp.tmp("tapecycle" + "".join(c for c in machine if c.isalnum()) + str(baud))
    program = [f'10 CLEAR 200,&HBFFF:SCREEN ,,,{baud // 1200}:FOR I=0 TO {len(CODE) - 1}:READ A:POKE &HC000+I,A:NEXT',
               f"20 FOR I=0 TO {len(WAITS)}:READ A:POKE &HC060+I,A:NEXT:DEFUSR=&HC000:OUT &H2E,1:A=USR(0):OUT &H2E,2",
               "30 DATA " + ",".join(map(str, CODE)), "40 DATA " + ",".join(map(str, WAITS)) + ",0"]
    basrun.one(machine, program, {}, 120, TCL % (log, log))
    edges, level = [], None
    for line in open(log):
        when, port, value = line.split()
        value = int(value)
        new = value >> 5 & 1 if port == "AA" else value & 1 if value & 0x8E == 0x0A else level
        if new != level:
            edges.append((float(when), new))
            level = new
    halves = [(round((b[0] - a[0]) * CLOCK), "LH"[a[1]]) for a, b in zip(edges, edges[1:])]
    start = next(i for i, (t, _) in enumerate(halves) if i > 50 and t > 1.5 * (740 * 1200 / baud))
    data = halves[start:]

    def show(x):
        return " ".join(f"{t}{y}" for t, y in x)
    return [f"{baud} leader: {show(halves[start - 4:start])}", f"{baud} byte: {show(data[BYTE:2 * BYTE])}",
            f"{baud} waits: " + ", ".join(show(data[i * BYTE - 1:i * BYTE + 2]) for i in range(1, len(WAITS)))]


def run(machines):
    jobs = [(m, b) for m in machines for b in (1200, 2400)]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        got = dict(zip(jobs, pool.map(one, jobs)))
    return {m: got[m, 1200] + got[m, 2400] for m in machines}


def like(a, b):
    x, y = (re.findall(r"(\d+)([LH])", t) for t in (a, b))
    return [p[1] for p in x] == [q[1] for q in y] and all(abs(int(p[0]) - int(q[0])) <= 0.08 * int(q[0]) for p, q in zip(x, y))


def main():
    if sys.argv[1:] == ["--record"]:
        got = run(REFS)
        if any(got[m] != got[REFS[0]] for m in REFS):
            raise SystemExit("the originals differ: " + str(got))
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/tape/tapecycle_probe.py --record; the same on " + ", ".join(REFS) + "\n# T-states of each half, L = low, H = high\n" + "\n".join(got[REFS[0]]) + "\n")
        print("\n".join(got[REFS[0]]))
        return 0
    if sys.argv[1:2] != ["--check"]:
        raise SystemExit(__doc__)
    want = [x for x in open(OUT).read().split("\n") if x and x[0] != "#"]
    bad = 0
    for m, rows in run(sys.argv[2:] or OURS).items():
        wrong = [(a, b) for a, b in zip(rows, want) if not like(a, b)]
        bad += len(wrong)
        print(f"{m}: {len(rows)} rows, {len(wrong)} not as the originals")
        for a, b in wrong:
            print(f"   ours:      {a}\n   originals: {b}")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
