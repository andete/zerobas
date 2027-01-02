#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CIRCLE's error sum at each step, for small radii and for those where its 16 bits run over (from 8192 up).

CLEAN-ROOM: black box: the published work-area cell CRCSUM when the published BIOS entry SCALXY ($010E) is called; no ROM byte is read.

usage: circsum_probe.py --record              the originals, to circsum_probe.out; they have to agree
       circsum_probe.py --check [MACHINE ...] CRCSUM on ours against that; exit 1 on a difference
"""
import concurrent.futures
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "circsum_probe.out")
REFS = ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX2_EU"]
RADII = [1, 2, 5, 10, 29, 57, 100, 211, 5000, 8193, 11000, 16000, 20000, 26000, 30000, 32763, 32767]
STEPS = 300
WATCH = """
proc cell {a} { set v [expr {[debug read memory $a]+256*[debug read memory [expr {$a+1}]]}]; if {$v>32767} {incr v -65536}; return $v }
set ::k 0; set ::was ""
debug set_bp 0x010E {1} {
  set x [cell 0xF93D]
  if {$x ne $::was && $::k<%d} { incr ::k; set ::was $x; mr_note "$x;"; if {$::k==%d} { after time 0.01 mr_end } }
}""" % (STEPS, STEPS)


def run(job):
    machine, r = job
    return msxrun.session(machine, [f"SCREEN2:CIRCLE(100,{96 - r}),{r}"], limit=60, silent=50, before=WATCH).notes.strip(";\n ")


def line(r, steps):
    sums = steps.split(";")
    return f"r={r}: {len(sums)} sums, crc {zlib.crc32(' '.join(sums).encode()):08x}: {' '.join(sums[:12])}"


def main(argv):
    machines = REFS if argv[:1] == ["--record"] else argv[1:] or OURS
    jobs = [(m, r) for r in RADII for m in machines]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    if machines is REFS:
        for r in RADII:
            assert len({line(r, got[m, r]) for m in REFS}) == 1, f"radius {r}: the originals differ"
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/basic/circsum_probe.py --record\n# the same on " + ", ".join(REFS) + "\n")
            f.write("".join(line(r, got[REFS[0], r]) + "\n" for r in RADII))
        return 0
    want = [x for x in open(OUT).read().split("\n") if x.startswith("r=")]
    bad = [(m, w, line(r, got[m, r])) for r, w in zip(RADII, want) for m in machines if line(r, got[m, r]) != w]
    for m, w, g in bad:
        print(f"{m}\n  originals {w}\n  here      {g}")
    print(f"circsum: {len(jobs) - len(bad)} of {len(jobs)} circles step as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
