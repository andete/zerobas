#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""DSKCHG ($4013) after a disk swap, with another disk format, a disk without a format byte, an empty drive and a wrong media byte in C; GETDPB
($4016) for the media bytes; the time DSKCHG says "unchanged" without a look at the disk, and what starts it again; the slot $402D answers;
CHOICE's text. Called by an MSX-DOS program, where MSX-DOS's disk-error handler is installed.

CLEAN-ROOM: our own program (probes/disk/diskentry.asm) and disk images of our own; the registers after published entries, and the block GETDPB and
DSKCHG write. That block is read only where the published layout holds: some makers' GETDPB copies other bytes of its ROM for media bytes that
its table does not have, and those are neither shown nor kept.

usage: python3 probes/disk/diskentry_probe.py MACHINE...              prints the rows
       python3 probes/disk/diskentry_probe.py --check MACHINE...      also fails when a machine's rows are not WANT (all six originals)
A row's answers, one per call: the carry, A, B, and the media byte in the block (-- when nothing was written).
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

DOS = os.path.join(HERE, "..", "..", "build", "zerobas-dos-720k.dsk")
KEYS = b"\1\0" * 2                                                       # the program waits for x and Return: the swap comes before them


def entry(address, a, b, c):
    return address.to_bytes(2, "little") + bytes([a, b, c])


def chg(c, drive=0):
    return entry(0x4013, drive, 0, c)


def wait(n):
    return b"\2\0" + bytes([n])


READ = b"\3\0"
RESTARTS = {"Philips_VG_8020+Sony_HBD-F1": ["0", "0", "0"], "Sony_HB-F700P": ["1", "1", "1"]}   # the first says unchanged far longer, the second always looks
# the disk put in after the start (its boot sector's media byte, its FAT's first byte, KB), the calls, the answers. In a row where the makers differ
# the value is a set.
F9 = (0xF9, 0xF9, 720)
CASES = [
    ("the same format", F9, chg(0xF9), ["0 F9 00 F9"]),
    ("boot sector F8, FAT F9", (0xF8, 0xF9, 720), chg(0xF9), ["0 F9 00 F9"]),
    ("boot sector F9, FAT F8", (0xF9, 0xF8, 720), chg(0xF9), ["0 F8 FF F8"]),
    ("a 360 KB disk", (0xF8, 0xF8, 360), chg(0xF9), ["0 F8 FF F8"]),
    ("FAT 00: no format byte", (0xF9, 0, 720), chg(0xF9), ["1 0A or 0C"]),
    ("no disk", None, chg(0xF9), ["1 02 01 --"]),
    ("C = 00", F9, chg(0), ["1 0C 01 --"]),
    ("C = 05", F9, chg(5), ["1 0C 01 --"]),
    ("C = F7", F9, chg(0xF7), ["1 0C 01 --"]),
    ("C = FB", F9, chg(0xFB), ["0 F9 FF F9"]),
    ("C = 00, just after a read", F9, chg(0xF9) + chg(0), ["0 F9 00 F9", None]),
    ("GETDPB F9, F8, FA, F7, 00, 80", F9, b"".join(entry(0x4016, 0, b, 0) for b in (0xF9, 0xF8, 0xFA, 0xF7, 0, 0x80)),
     ["DPB F9", "DPB F8", "DPB FA", "1 --", "1 --", "1 --"]),
    # C = 00 is refused (carry) when DSKCHG looks at the disk, so the carry tells whether it did
    ("window: 30 interrupts; 90; 90 with a BDOS read halfway", F9, chg(0xF9) + wait(30) + chg(0) + wait(90) + chg(0xF9) + wait(90) + chg(0) + wait(90) + chg(0xF9) +
     wait(45) + READ + wait(45) + chg(0), [None, "0", None, "1", None, "0"]),
    ("slot: $402D", F9, entry(0x402D, 0, 0x55, 0x55), ["by the rule"]),
    ("CHOICE", F9, entry(0x4019, 0, 0x55, 0x55), ["a text, BC kept"]),
]
SHAPES = {"F9": "00020F040102010002700E00CA02030700", "F8": "00020F040102010002700C006301020500", "FA": "00020F040102010002700A003C01010300"}


def image(boot, fat, size):
    b = bytearray(msxrun.disk({"A.TXT": "a"}))[:size * 1024]
    b[0x15] = boot
    b[512] = b[512 * (4 if size == 720 else 3)] = fat
    return bytes(b)


def answer(line, name):
    """`BBCC:0cAA BBCC HL block` -> the row's words"""
    regs, bc, hl, block = line.split(":")[1].split()
    if name.startswith("window"):
        return regs[1]
    if name == "CHOICE":
        return ("a text" if hl != "0000" else "no text") + (", BC kept" if bc == "5555" else ", BC changed")
    if name.startswith("slot"):                                          # C and HL follow from the slot in A
        slot = int(regs[2:], 16)
        rule = (slot & 0x83, (0xFCC5 if slot & 0x80 else 0xFCC1) + (slot & 3))
        return "by the rule" if (int(bc, 16), int(hl, 16)) == rule else f"slot {slot:02X}, BC {bc}, HL {hl}"
    carry, a, b, media = regs[1], regs[2:], bc[:2], block[2:4]
    media = "--" if set(block) == {"E"} else media if block[4:] == SHAPES.get(media) else "other"
    if name.startswith("GETDPB"):
        return f"{carry} --" if carry == "1" else f"DPB {media}"
    if name.startswith("FAT 00"):
        return "1 0A or 0C" if carry == "1" and a in ("0A", "0C") and media == "--" else f"{carry} {a}"
    return f"{carry} {a} {b} {media}"


def run(job):
    machine, (name, disk, calls, want) = job
    work = tempfile.mkdtemp()
    swap = "!diska eject"
    if disk:
        with open(work + "/s.dsk", "wb") as f:
            f.write(image(*disk))
        swap = "!diska {%s/s.dsk}" % work
    com = msxrun.disk({"T.COM": CODE + KEYS + calls + b"\0\0"}, base=DOS)
    s = msxrun.session(machine, ["", "", "T", swap, "x"], disks={"a": com}, limit=150, silent=8)
    got = [answer(x, name) for x in s.printer.decode("latin-1").replace("\r", "").split("\n") if x.count(" ") == 3]
    if name.startswith("window") and machine in RESTARTS:
        want = [None, RESTARTS[machine][0], None, RESTARTS[machine][1], None, RESTARTS[machine][2]]
    return [g for i, g in enumerate(got) if i >= len(want) or want[i] is not None] or ["NOTHING"], [w for w in want if w]


def main(argv):
    global CODE
    machines = [a for a in argv if not a.startswith("--")]
    com = os.path.join(tempfile.mkdtemp(), "t.com")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "diskentry.asm"), com], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    with open(com, "rb") as f:
        CODE = f.read()
    jobs = [(m, c) for m in machines for c in CASES]
    with ThreadPoolExecutor(9) as ex:
        got = list(ex.map(run, jobs))
    bad = 0
    for m in machines:
        rows = [(c[0], *r) for (mm, c), r in zip(jobs, got) if mm == m]
        diff = [f"   {n}: {', '.join(g)}   on the originals: {', '.join(w)}" for n, g, w in rows if g != w]
        bad += len(diff)
        print(f"{m}: {len(rows) - len(diff)} of {len(rows)} as WANT", *diff, sep="\n")
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
