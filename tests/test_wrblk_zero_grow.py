# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: D-WRBLK0STALE (2026-12-02) -- WRBLK with HL = 0 grows the chain and
seeds the FCB's cluster cache.

BDOS WRBLK ($26) with a record count of 0 sets the file's size to RR x RS. The
zero path held the chain when the size grew ("grow-or-hold, no chain change"):
a size with no clusters behind it. And it stamped the PREVIOUS WRBLK's cursor
(WRBLK_CURVALID / FAT_CURCLUS / WRBLK_CURSEC, possibly another file's) into this
FCB's +28..+31. Measured 2026-12-02 on the VG-8020 + NMS 1200 and the CF-3300
(1024 B clusters): both allocate the chain the new size needs (empty -> 100 B:
one cluster, +26 = it; 100 -> 3000: 3; a 4-cluster file -> 6000: 6), and both
leave +28/+29 = +26 and +30/+31 = 0 after every HL-0 call.

Cases (record size 1, so RR is the size; 2 sectors = 1024 B a cluster):
  (1) empty -> 100 B: one cluster, +26 = it, +28 = +26, +30 = 0; no data
      sector read or written.
  (2) 100 -> 3000 on the same FCB: a 3-cluster chain.
  (3) hold: 3000 -> 3000, and 3000 -> 3072 (still 3 clusters): nothing allocated.
  (4) a 4-cluster file (4096 B) -> 6000: 6 clusters, linked on from its tail.
  (5) a record WRBLK, then HL = 0 (hold) on the same FCB: its cursor (the
      cluster last written, index 1) does not reach +28..+31.
  (6) a stale cursor planted in RAM (another file's) before a hold and before a
      shrink: +28..+31 = first cluster / 0 all the same.

Harness: tests/test_wrblk_body_e2e.py's Disk / Machine, with a 2-sector
cluster. Clean-room: our own routines and a synthetic disk image only.
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_wrblk_body_e2e as e2e  # noqa: E402
from test_wrblk_body_e2e import (  # noqa: E402
    Disk, EOC, FCB, FIRSTDATA, SECSIZE, build, close_fcb, get_fat12,
    new_machine, setup_fcb,
)

SPC = 2
CLUS = SPC * SECSIZE


class Disk2(Disk):
    """test_wrblk_body_e2e's disk with 2 sectors (1024 B) a cluster."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.boot[13] = SPC
        self.data = bytearray([0xAA]) * (e2e.TOTAL_CLUSTERS * SPC * SECSIZE)


def install_counting(disk, m):
    disk.install(m)
    log = {"r": [], "w": []}
    orig_r = m.traps[m.addr("read_sector")]
    orig_w = m.traps[m.addr("write_sector")]

    def rd(mm):
        log["r"].append(mm.cpu.de)
        orig_r(mm)

    def wr(mm):
        log["w"].append(mm.cpu.de)
        orig_w(mm)

    m.trap("read_sector", rd)
    m.trap("write_sector", wr)
    return log


def chain(disk, first):
    out = []
    c = first
    while 2 <= c < 0x0FF8 and len(out) < 64:
        out.append(c)
        c = get_fat12(disk.fat, c)
    return out


def free_count(disk):
    return sum(1 for c in range(2, e2e.TOTAL_CLUSTERS) if get_fat12(disk.fat, c) == 0)


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def peek_w(m, a):
        lo, hi = m.peek(a, 2)
        return lo | hi << 8

    def fcb_state(m):
        size = struct.unpack("<I", bytes(m.peek(FCB + 16, 4)))[0]
        first = peek_w(m, FCB + 26)
        return size, first, peek_w(m, FCB + 28), peek_w(m, FCB + 30)

    def zero(m, rr):
        m.poke(FCB + 33, struct.pack("<I", rr)[:3])
        cpu = m.call("wrblk_body", de=FCB, hl=0)
        a, hl = cpu.a, cpu.hl
        # D-BLKIOPERCALL (2026-12-02): the FAT reaches the disk at FCLOSE (the CF-3300's), not at each call's end --
        # write the image back as FCLOSE does, so the rows below read the chain from the disk
        m.call("img_flush")
        cpu.a, cpu.hl = a, hl
        return cpu

    def data_io(log):
        return {k: [s for s in v if s >= FIRSTDATA] for k, v in log.items()}

    # (1) + (2) + (3): file B, empty, on one FCB across the calls
    disk = Disk2("B.BIN", first_cluster=0, size=0)
    m = new_machine()
    log = install_counting(disk, m)
    setup_fcb(m, "B.BIN", rs=1, rr=0, disk=disk)
    free0 = free_count(disk)
    cpu = zero(m, 100)
    size, first, c28, c30 = fcb_state(m)
    check(cpu.a == 0 and (cpu.hl & 0xFFFF) == 0, f"(1) empty -> 100: A={cpu.a} HL={cpu.hl & 0xFFFF}")
    check(size == 100, f"(1) FCB size {size} (want 100)")
    check(first >= 2 and chain(disk, first) == [first], f"(1) one cluster, +26 = {first}, chain {chain(disk, first)}")
    check(free_count(disk) == free0 - 1, f"(1) free {free_count(disk)} (want {free0 - 1})")
    check(c28 == first and c30 == 0, f"(1) +28 = {c28} (+26 = {first}), +30 = {c30} (want 0)")
    io = data_io(log)
    check(io == {"r": [], "w": []}, f"(1) no data sector read or written ({io})")

    cpu = zero(m, 3000)
    size, first2, c28, c30 = fcb_state(m)
    ch = chain(disk, first2)
    check(cpu.a == 0 and size == 3000, f"(2) 100 -> 3000: A={cpu.a} size {size}")
    check(first2 == first and len(ch) == 3, f"(2) 3-cluster chain from the same first cluster: {ch}")
    check(free_count(disk) == free0 - 3, f"(2) free {free_count(disk)} (want {free0 - 3})")
    check(c28 == first and c30 == 0, f"(2) +28 = {c28}, +30 = {c30}")

    for target in (3000, 3072):
        cpu = zero(m, target)
        size, f3, c28, c30 = fcb_state(m)
        check(cpu.a == 0 and size == target and chain(disk, f3) == ch,
              f"(3) hold at {target}: A={cpu.a} size {size}, chain {chain(disk, f3)}")
        check(free_count(disk) == free0 - 3, f"(3) hold at {target}: nothing allocated")
        check(c28 == first and c30 == 0, f"(3) hold at {target}: +28 = {c28}, +30 = {c30}")
    io = data_io(log)
    check(io == {"r": [], "w": []}, f"(1-3) still no data sector read or written ({io})")
    check(close_fcb(m) == 0, "(1-3) FCLOSE: A=0")
    check(disk.dirent() == (first, 3072), f"(1-3) entry after FCLOSE {disk.dirent()}")

    # (4) a 4-cluster file grown to 6000: 6 clusters, linked on from its tail
    disk = Disk2("A.BIN", first_cluster=5, size=4096,
                 chain_links=[(5, 6), (6, 7), (7, 8), (8, EOC)])
    m = new_machine()
    log = install_counting(disk, m)
    setup_fcb(m, "A.BIN", rs=1, rr=0, disk=disk)
    cpu = zero(m, 6000)
    size, first, c28, c30 = fcb_state(m)
    ch = chain(disk, 5)
    check(cpu.a == 0 and size == 6000, f"(4) 4096 -> 6000: A={cpu.a} size {size}")
    check(len(ch) == 6 and ch[:4] == [5, 6, 7, 8], f"(4) 6-cluster chain {ch}")
    check(first == 5 and c28 == 5 and c30 == 0, f"(4) +26 = {first}, +28 = {c28}, +30 = {c30}")
    check(data_io(log) == {"r": [], "w": []}, f"(4) no data sector I/O ({data_io(log)})")

    # (5) a record WRBLK leaves its cursor; the HL-0 call after it must not keep it
    disk = Disk2("A.BIN", first_cluster=5, size=4096,
                 chain_links=[(5, 6), (6, 7), (7, 8), (8, EOC)])
    m = new_machine()
    disk.install(m)
    setup_fcb(m, "A.BIN", rs=1, rr=1500, disk=disk)
    m.poke(0xC000, bytes([0x5A] * 16))
    cpu = m.call("wrblk_body", de=FCB, hl=16)
    _, _, c28, c30 = fcb_state(m)
    check(cpu.a == 0 and (c28, c30) == (6, 1), f"(5) record write at 1500: +28 = {c28}, +30 = {c30} (want 6, 1)")
    cpu = zero(m, 4096)
    size, first, c28, c30 = fcb_state(m)
    check(cpu.a == 0 and size == 4096, f"(5) HL = 0 hold: A={cpu.a} size {size}")
    check(c28 == 5 and c30 == 0, f"(5) +28 = {c28} (want 5 = +26), +30 = {c30} (want 0)")

    # (6) another file's cursor planted in RAM: hold, then shrink
    for label, target in (("hold", 4096), ("shrink", 2000)):
        disk = Disk2("A.BIN", first_cluster=5, size=4096,
                     chain_links=[(5, 6), (6, 7), (7, 8), (8, EOC)])
        m = new_machine()
        disk.install(m)
        setup_fcb(m, "A.BIN", rs=1, rr=0, disk=disk)
        m.poke(m.addr("WRBLK_CURVALID"), bytes([1]))
        m.poke_w(m.addr("FAT_CURCLUS"), 0x123)
        m.poke_w(m.addr("WRBLK_CURSEC"), 0x44)
        cpu = zero(m, target)
        size, first, c28, c30 = fcb_state(m)
        check(cpu.a == 0 and size == target, f"(6) stale cursor, {label} to {target}: A={cpu.a} size {size}")
        check(c28 == 5 and c30 == 0, f"(6) {label}: +28 = {c28:#x} (want 5), +30 = {c30:#x} (want 0)")
        if label == "shrink":
            check(chain(disk, 5) == [5, 6], f"(6) shrink keeps 2 clusters (the VG-8020's): {chain(disk, 5)}")

    print()
    print("ALL PASS — D-WRBLK0STALE: WRBLK HL = 0 grows the chain, seeds +28..+31"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
