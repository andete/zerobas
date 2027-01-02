#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""shiftstart_probe -- SHIFT held at the start: does a disk ROM that stays out leave the drives of a ROM before it alone?

    python3 probes/start/shiftstart_probe.py --record         the originals, into shiftstart_probe.out
    python3 probes/start/shiftstart_probe.py --check          ours against that

A cartridge of our own in slot 1 stands in for the first disk ROM: its INIT leaves one drive in DRVTBL, a number in DEVICE ($FD99) and the other cells that
a disk ROM behind it needs, and at H.RUNC it closes BASIC's two files. A BASIC line prints DRVTBL's first two entries, DEVICE and HIMEM's high byte. The rows
without a cartridge are the disk ROM alone.

CLEAN-ROOM: a cartridge of our own, and published cells in the work area.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "shiftstart_probe.out")
REFS = ["National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK"]
LINE = 'PRINT "[";PEEK(&HFB21)>0;PEEK(&HFB23)>0;PEEK(&HFD99);HEX$(PEEK(&HFC4B));"]"'
CASES = [(None, 1), (1, 0), (1, 1), (5, 1), (127, 1), (128, 0), (128, 1), (255, 1)]       # DEVICE, SHIFT held
BEFORE = "keymatrixdown 6 1\nproc sh_up {} { keymatrixup 6 1 }\nafter time 12 sh_up\n"


def word(n):
    return n.to_bytes(2, "little")


def cart(device):
    code, data = b"", b""
    for a, b in [(0xF1C9, bytes(0xF380 - 0xF1C9)), (0xF24F, b"\xc9" * 0x26), (0xF365, b"\xdb\xa8\xc9"), (0xFD99, bytes([device])), (0xFC4A, b"\xc9\xf1"),
                 (0xFB20, b"\1\1\1" + bytes(18)), (0xFFCA, b"\xc9" * 15), (0xFECB, b"\xf7\1\x0d\x40\xc9")]:
        code += b"\x21" + word(0x4200 + len(data)) + b"\x11" + word(a) + b"\x01" + word(len(b)) + b"\xed\xb0"
        data += b
    runc = b"\x2a\x60\xf8\xaf" + b"\x5e\x23\x56\x23\x12" * 2 + b"\xc9"                 # LD HL,(FILTAB) / XOR A / twice: DE = the block, (DE) = 0
    head = b"AB\x20\x40" + bytes(9) + b"\xc3\x00\x41" + bytes(16) + code + b"\xc9"
    return ((head + bytes(0x100 - len(head)) + runc).ljust(0x200, b"\0") + data).ljust(0x4000, b"\0")


def name(case):
    device, shift = case
    return ("alone" if device is None else "behind a disk ROM, DEVICE = %d" % device) + (", SHIFT" if shift else "")


def run(job):
    machine, case = job
    args = []
    if case[0] is not None:
        path = probe_tmp.tmp("shiftstart_%s_%d_%d" % (machine, *case)) + ".rom"
        with open(path, "wb") as f:
            f.write(cart(case[0]))
        args = ["-carta", path]
    got = msxrun.session(machine, [LINE], disks={"a": msxrun.disk({"A.TXT": "A"})}, args=args, before=BEFORE if case[1] else "", limit=45, silent=6)
    rows = [" ".join(x.split()) for x in (got.screens[-1] if got.screens else []) if x.strip().startswith("[")]
    return "%s: %s" % (name(case), rows[0] if rows else "no answer")


def main():
    record = sys.argv[1:] == ["--record"]
    machines = REFS if record else OURS
    jobs = [(m, c) for m in machines for c in CASES]
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    want = [got[REFS[0], c] for c in CASES] if record else [x for x in open(OUT).read().splitlines() if not x.startswith("#")]
    bad = [(m, w, got[m, c]) for m in machines for c, w in zip(CASES, want) if got[m, c] != w or "no answer" in w]
    for m, w, g in bad:
        print("%s\n   expected: %s\n   answer:   %s" % (m, w, g))
    if record and not bad:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/shiftstart_probe.py --record\n# is there a first and a second disk ROM in DRVTBL (-1: yes), DEVICE, HIMEM's high byte, the same on %s\n" % ", ".join(REFS))
            f.write("\n".join(want) + "\n")
    print("shiftstart: %d of %d as the originals" % (len(jobs) - len(bad), len(jobs)))
    return 1 if bad or len(want) != len(CASES) else 0


if __name__ == "__main__":
    sys.exit(main())
