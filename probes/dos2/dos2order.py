#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2order.py -- which sectors does the kernel write at each call, and in which order?

    python3 probes/dos2/dos2order.py [--record | --rom build/dos2.rom] [--reads]     with --rom: does our kernel write the same?

The rows are sets of dos2calls. Every entry of the driver's DSKIO ($4010) is noted: read or write, the first sector and the number.
Only the writes are compared: they are what a program, or an Ignore at an error, can notice. --reads shows the reads of both too.
The set `twodrives` runs on a machine with two drives: a new file on A: waits while each call works on B:; the drive stands in front of the sector.
CLEAN-ROOM: registers at a published entry of the disk ROM; nothing of a ROM is read.
"""
import concurrent.futures
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d  # noqa: E402
import dos2fcb  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(d.ROOT, "evidence", "dos2k_order_220.out")
SETS = ("twodrives", "order", "aborts", "abssec", "small", "ioerr", "lost", "hentry")
TCL = r"""
set ::l [open {%s} w]
debug set_bp 0x4010 {[pc_in_slot 3 3]} { puts $::l "$::n [expr {[reg F]&1?"W":"R"}][reg DE]/[reg B]"; flush $::l }
"""


def twodrives():
    s, fcb = d.S, dos2fcb.F(0)
    name = lambda n: dict(DE=fcb, poke=[(fcb, dos2fcb.block(n, 2))])  # noqa: E731
    rows = [("SETDTA", 0x1A, dict(DE=dos2fcb.DTA))]
    for text, fn, k in [
            ("FFIRST B:", 0x40, dict(DE=s("B:*.*"), IX=d.F1)), ("OPEN B:ONE", 0x43, dict(DE=s("B:ONE.TXT"), save=2)), ("ENSURE B:, unchanged", 0x46, dict(b=2)),
            ("HATTR B:", 0x55, dict(b=2, A=0)), ("CLOSE B:, unchanged", 0x45, dict(b=2)), ("CREATE B:", 0x44, dict(DE=s("B:NEW.TXT"), save=2)),
            ("WRITE B:", 0x49, dict(b=2, DE=0xC000, HL=9)), ("ENSURE B:, changed", 0x46, dict(b=2)), ("CLOSE B:, changed", 0x45, dict(b=2)),
            ("RENAME B:", 0x4E, dict(DE=s("B:NEW.TXT"), HL=s("K.TXT"))), ("DELETE B:", 0x4D, dict(DE=s("B:K.TXT"))), ("DPARM B:", 0x31, dict(DE=0xD000, HL=2)),
            ("RDABS B:", 0x2F, dict(DE=20, HL=0x0101)), ("FOPEN B:", 0x0F, name("ONE.TXT")), ("RDSEQ B:", 0x14, dict(DE=fcb)), ("SFIRST B:", 0x11, name("*.*")), ("FMAKE B:", 0x16, name("F.TXT")),
            ("FCLOSE B:", 0x10, dict(DE=fcb)), ("FDEL B:", 0x13, name("F.TXT")), ("FLUSH B:", 0x5F, dict(B=2)), ("FLUSH A:", 0x5F, dict(B=1)), ("FLUSH all", 0x5F, dict(B=0xFF)), ("ALLOC B:", 0x1B, dict(E=2)), ("DSKRST", 0x0D, {})]:
        rows += [("CREATE A:N", 0x44, dict(DE=s("A:N.TXT"), save=1)), ("WRITE A:N", 0x49, dict(b=1, DE=0xC000, HL=700)), (text, fn, k),
                 ("CLOSE A:N", 0x45, dict(b=1)), ("DELETE A:N", 0x4D, dict(DE=s("A:N.TXT"))), ("FLUSH", 0x5F, dict(B=0xFF))]
    return rows


def case(job):
    which, rom, reads = job
    folder = tempfile.mkdtemp(prefix="dos2order_")
    log, two, extra = os.path.join(folder, "log"), which == "twodrives", ""
    if two:
        img = bytearray(open(os.path.join(d.ROOT, "disk", "empty720.dsk"), "rb").read())
        d.fat12_add(img, "ONE", "TXT", bytes(range(100)) * 30)
        with open(os.path.join(folder, "b.dsk"), "wb") as f:
            f.write(img)
        extra = "diskb {%s}\n" % f.name + TCL.replace("[reg DE]/", "[string index AB [reg A]][reg DE]/")
    rows = twodrives() if two else d.sets()[which]
    lines, _ = d.run(["-machine", "Philips_NMS_8255" if two else "Philips_NMS_8250"] + (["-cart", rom, "-romtype", "MSXDOS2"] if rom else ["-ext", "msxdos2"]),
                     rom=True, which="aborts" if two else which, table=rows, extra=(extra or TCL) % log)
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
