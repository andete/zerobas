#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""kernelyield_probe -- two MSX-DOS 2 kernels in one machine: when does the second one give way?

    python3 probes/bios/kernelyield_probe.py --record      kernels 2.20 and 2.31, into kernelyield_probe.out
    python3 probes/bios/kernelyield_probe.py --check       ours against that

A cartridge of our own in slot 1 stands in for the first kernel: its INIT leaves the published cells as such a kernel does, and a number in $F313.
What starts then is read from the screen: Disk BASIC 2 is the second kernel. With --check also: behind OUR kernel a cartridge prints $F313, the five
cells from $F318 on, $F2EF and $F2FD. They have to be our number and zeros: Nextor hangs or does not start from the disk otherwise.

CLEAN-ROOM: our own cartridges, and the text screen. No cell of an original is read.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "kernelyield_probe.out")
NUMBERS = [0x00, 0x21, 0x22, 0x23, 0x24, 0x30, 0x99, 0xFF]
REFS = {"2.20": ("Philips_NMS_8250", ["-ext", "msxdos2"]), "2.31": ("Panasonic_FS-A1GT", [])}
OURS = {"2.20": ("zerobas_MSX2_EU", ["-ext", "zerobas-dos2"]), "2.31": ("zerobas_MSXTR_JP_DISK", [])}
# the disk system's work area; DEVICE: one disk ROM is there; HIMEM; HOKVLD and DRVTBL; EXTBIO and the two behind it
CELLS = [(0xF1C9, bytes(0xF380 - 0xF1C9)), (0xFD99, b"\1"), (0xFC4A, b"\xc9\xf1"), (0xFB20, b"\1" + bytes(20)), (0xFFCA, b"\xc9" * 15)]
# what a disk ROM behind it needs besides, on a machine with a drive: the disk hooks, $F365, and a taken H.RUNC
DRIVE = [(0xF24F, b"\xc9" * 0x69), (0xF365, b"\xdb\xa8\xc9"), (0xFECB, b"\xf7\1\x0f\x40\xc9")]
SCRIPT = """set throttle off
proc ky_end {} { catch {puts $::out [get_screen]}; exit }
after time 26 ky_end
"""


def word(n):
    return n.to_bytes(2, "little")


def cart(code, data=b""):
    """A 16 KB cartridge: INIT at $4010, a RET at $400F, the data at $4200."""
    head = b"AB" + word(0x4010) + bytes(11) + b"\xc9" + code
    return (head + bytes(0x200 - len(head)) + data).ljust(0x4000, b"\0")


def first(number, drive):
    code, data = b"", b""
    for a, b in CELLS + (DRIVE if drive else []) + [(0xF313, bytes([number]))]:
        code += b"\x21" + word(0x4200 + len(data)) + b"\x11" + word(a) + b"\x01" + word(len(b)) + b"\xed\xb0"
        data += b
    return cart(code + b"\xc9", data)


LEFT = [0xF313, 0xF318, 0xF319, 0xF31A, 0xF31B, 0xF31C, 0xF2EF, 0xF2FD]


def second():
    """LD A,(cell) / LD ($D100 + n),A for each of LEFT: a BASIC line prints them."""
    code = b""
    for i, a in enumerate(LEFT):
        code += b"\x3a" + word(a) + b"\x32" + word(0xD100 + i)
    return cart(code + b"\xc9")


def rom(name, image):
    path = probe_tmp.tmp("kernelyield_" + name) + ".rom"
    with open(path, "wb") as f:
        f.write(image)
    return path


def disk():
    """With the mark of MSX-DOS 2 in its boot sector: a turbo R takes its MSX-DOS 1 mode for a disk without it."""
    d = msxrun.disk({"A.TXT": "A"})
    return d[:0x20] + b"VOL_ID\0\x12\x34\x56\x78" + d[0x2B:]


def run(job):
    version, (machine, ext), n = job
    drive = machine != "zerobas_MSX2_EU"
    cartridge = rom("%s_%02X" % (version, n), first(n, drive))
    got = msxrun.start(machine, SCRIPT, disks={"a": disk()} if drive else {}, args=["-carta", cartridge, *ext], timeout=70)
    text = str(got.out)
    return "starts" if "version 2.01" in text else "gives way" if "Ok" in text else "no prompt"


def rows(machines):
    jobs = [(v, machines[v], n) for v in machines for n in NUMBERS]
    with ThreadPoolExecutor(6) as ex:
        return ["%s behind a kernel with $F313 = %02Xh: %s" % (v, n, r) for (v, _, n), r in zip(jobs, ex.map(run, jobs))]


def left_behind():
    machine, ext = OURS["2.20"]
    line = "FOR I=0 TO 7:PRINT \"[\";HEX$(PEEK(&HD100+I));\"]\";:NEXT"
    s = msxrun.session(machine, [line], disks={}, args=[*ext, "-cart", rom("second", second())], limit=90, silent=8)
    text = "".join(r.strip() for r in s.screens[-1]) if s.screens else ""
    return "[22]" + "[0]" * 7 in text, text[-60:]


def main():
    if sys.argv[1:] == ["--record"]:
        got = rows(REFS)
        if any("no prompt" in r for r in got) or any(not r.endswith(": starts") for r in got if "= 00h" in r):
            print("\n".join(got))
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/kernelyield_probe.py --record\n# kernels 2.20 (Philips NMS 8250) and 2.31 (Panasonic FS-A1GT)\n")
            f.write("\n".join(got) + "\n")
        print("recorded %d rows" % len(got))
        return 0
    want = [x for x in open(OUT).read().splitlines() if not x.startswith("#")]
    got = rows(OURS)
    bad = [(w, g) for w, g in zip(want, got) if w != g]
    for w, g in bad:
        print("original: %s\nours:     %s" % (w, g))
    cells, text = left_behind()
    if not cells:
        print("the cells our kernel leaves behind are not its number and zeros: " + text)
    print("kernelyield: %d of %d as the originals; the cells for a newer kernel: %s" % (len(want) - len(bad), len(want), "ok" if cells else "WRONG"))
    return 1 if bad or not cells or len(want) != len(got) else 0


if __name__ == "__main__":
    sys.exit(main())
