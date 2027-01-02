#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long COPY between the screen and a disk file takes on the MSX2 and up, with much and with little free memory.

CLEAN-ROOM: a BASIC program of our own writes a number to $D000 around each statement; the emulated machine's time at that write is kept.
With free memory the original machines read a picture in large pieces, without it in pieces smaller than a sector.

  python3 probes/disk/copyfiletime_probe.py --record     the originals -> evidence/copyfiletime_probe.out
  python3 probes/disk/copyfiletime_probe.py --check [OURS ...]     no slower than the slowest original
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "copyfiletime_probe.out")
REFS = ["Philips_NMS_8250", "Sony_HB-F700P", "Sony_HB-F900", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
STEPS = [(8, 'COPY(0,0)-(255,39) TO "A.PIC"'), (8, 'COPY"A.PIC" TO (0,40)'), (8, 'COPY"A.PIC" TO (0,40),,XOR'), (5, 'COPY(0,0)-(255,79) TO "B.PIC"'),
         (5, 'COPY"B.PIC" TO (0,40)')]
WATCH = """debug set_watchpoint write_mem 0xD000 {[machine_info time]>4 && $::wp_last_value>0 && $::wp_last_value<4} {
 mr_note [format "%d@%.3f;" $::wp_last_value [machine_info time]]; if {$::wp_last_value==3} {after time 0.2 mr_end} }"""
TURNS = 3      # each statement, at different places of the disk


def program(low):
    lines = ["10 CLEAR 300,&HCFFF:SCREEN 8:DEFINT A-Z:DEFSNG M", "20 " + ("M=FRE(0):DIM Z((M-900)/2)" if low else "REM")]
    for k, (mode, s) in enumerate(STEPS):
        n = 100 + 10 * k
        lines += [f"{n} SCREEN {mode}", f"{n + 1} FOR J=1 TO {TURNS}:FOR I=0 TO J*60:NEXT:POKE &HD000,1:{s}:POKE &HD000,2:NEXT"]
    return "\r\n".join(lines + ["900 POKE &HD000,3"]) + "\r\n"


def one(job):
    m, low = job
    s = msxrun.session(m, [""], disks={"a": msxrun.disk({"AUTOEXEC.BAS": program(low)})}, before=WATCH, silent=60, limit=220)
    marks = [x.split("@") for x in s.notes.split(";") if "@" in x]
    if len(marks) != 2 * TURNS * len(STEPS) + 1:
        return None
    t = [float(b) for _, b in marks]
    d = [t[i + 1] - t[i] for i in range(0, len(t) - 1, 2)]
    return [sum(d[i:i + TURNS]) / TURNS for i in range(0, len(d), TURNS)]


def main():
    record = sys.argv[1:2] == ["--record"]
    jobs = [(m, low) for m in (REFS if record else sys.argv[2:] or OURS) for low in (0, 1)]
    with ThreadPoolExecutor(8) as ex:
        got = dict(zip(jobs, ex.map(one, jobs)))
    if None in got.values():
        print("no complete answer:", [j for j in jobs if got[j] is None])
        return 1
    rows = [(low, k) for low in (0, 1) for k in range(len(STEPS))]
    name = lambda low, k: f"{'little' if low else 'much'}\t{STEPS[k][0]}\t{STEPS[k][1]}"  # noqa: E731
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/copyfiletime_probe.py --record\n# free memory, SCREEN, statement, seconds on: " + " ".join(REFS) + "\n")
            for low, k in rows:
                f.write(name(low, k) + "".join(f"\t{got[m, low][k]:.2f}" for m in REFS) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.split("\t")[:3]): max(map(float, x.split("\t")[3:])) for x in open(OUT).read().split("\n") if "\t" in x}
    bad = 0
    ours = list(dict.fromkeys(m for m, _ in jobs))
    for low, k in rows:
        most = want[tuple(name(low, k).split("\t"))]
        t = [got[m, low][k] for m in ours]
        slow = max(t) > most * 1.05
        bad += slow
        print(("SLOWER " if slow else "       ") + name(low, k).replace("\t", " "), " ".join(f"{x:.2f}" for x in t), f"originals at most {most:.2f}")
    print(f"copyfiletime: {len(rows) - bad} of {len(rows)} no slower than the slowest original")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
