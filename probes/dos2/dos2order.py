#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2order.py -- which sectors does the kernel write at each call, and in which order?

    python3 probes/dos2/dos2order.py [--record | --rom build/dos2.rom] [--reads]     with --rom: does our kernel write the same?

The rows are sets of dos2calls. Every entry of the driver's DSKIO ($4010) is noted: read or write, the first sector and the number.
Only the writes are compared: they are what a program, or an Ignore at an error, can notice. --reads shows the reads of both too.
CLEAN-ROOM: registers at a published entry of the disk ROM; nothing of a ROM is read.
"""
import concurrent.futures
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(d.ROOT, "evidence", "dos2k_order_220.out")
SETS = ("order", "aborts", "abssec", "small", "ioerr", "lost", "hentry")
TCL = r"""
set ::l [open {%s} w]
debug set_bp 0x4010 {[pc_in_slot 3 3]} { puts $::l "$::n [expr {[reg F]&1?"W":"R"}][reg DE]/[reg B]"; flush $::l }
"""


def case(job):
    which, rom, reads = job
    log = os.path.join(tempfile.mkdtemp(prefix="dos2order_"), "log")
    rows = d.sets()[which]
    lines, _ = d.run(["-machine", "Philips_NMS_8250"] + (["-cart", rom, "-romtype", "MSXDOS2"] if rom else ["-ext", "msxdos2"]),
                     rom=True, which=which, table=rows, extra=TCL % log)
    ev = {}
    for x in open(log):
        n, s = x.split()
        ev.setdefault(int(n), []).append(s)
    out = [f"== {which}"] + [x for x in lines if x.startswith("NOT FINISHED")]
    return out + [f"{r[0]}: {' '.join(s)}" for i, r in enumerate(rows) for s in [[x for x in ev.get(i, []) if reads or x[0] == "W"]] if s]


def main():
    rom = os.path.abspath(sys.argv[sys.argv.index("--rom") + 1]) if "--rom" in sys.argv else None
    reads = "--reads" in sys.argv
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = [y for x in ex.map(case, [(s, rom, reads) for s in SETS]) for y in x]
    if any(x.startswith("NOT FINISHED") for x in got):
        print("\n".join(got))
        return 1
    if "--record" in sys.argv and not rom:
        open(OUT, "w").write("# command: python3 probes/dos2/dos2order.py --record; -machine Philips_NMS_8250 -ext msxdos2, kernel 2.20\n" + "\n".join(got) + "\n")
    if not rom or reads:
        print("\n".join(got))
        return 0
    want = open(OUT).read().split("\n")[1:-1]
    for a, b in ((a, b) for a, b in zip(want + [""] * 99, got + [""] * 99) if a != b):
        print(f"2.20: {a}\nnow:  {b}")
    print("the writes are the same as 2.20's" if want == got else "DIFFERENT")
    return want != got


if __name__ == "__main__":
    sys.exit(main())
