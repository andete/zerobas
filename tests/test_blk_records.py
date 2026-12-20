#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: Disk BASIC's PUT / GET records through the kernel's block I/O (no emulator).

PUT and GET move one record of the file's LEN through WRBLK / RDBLK with the record size := LEN and the
random record := the record number - 1, as the CF-3300's Disk BASIC (evidence/AE_basbdos_regs.out). This
file guards the record geometry for every kind of LEN, a record that straddles two sectors among them.

Why a host test and not emulator rows: a round trip cannot see a wrong offset, because PUT and GET share
it (write to the wrong place, read from the same place, get the bytes back). So each record's place on
the disk is computed here, independently (file offset k * LEN in a contiguous chain), the bytes around it
must keep the disk's old marker, and only then is the record read back through RDBLK.

Harness: tests/test_wrblk_body_e2e.py's synthetic FAT12 disk, sector I/O trapped, everything else the
real ROM. Its read trap replaces read_sector whole, so it also stands in for the check read_sector makes
first (dbuf_chk, basic/fat-prim-body.inc): a sector held in FAT_DBUF goes out before another sector is
read into it, and a re-read of the held one is served from the buffer. A straddling record depends on it.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_wrblk_body_e2e as E  # noqa: E402

FIRST = 5
CLUSTERS = 8                     # a contiguous chain 5..12: 4 KB, every record below lies inside it
SIZE = CLUSTERS * E.SECPERCLUS * E.SECSIZE
DTA_W, DTA_R = 0xC000, 0xC400


def held_reads(m, disk):
    flag, tag, dbuf = m.addr("DBUF_HELD"), m.addr("DBUF_TAG"), m.addr("FAT_DBUF")

    def read_sector(mm):
        if mm.peek(flag, 1)[0] == 1 and mm.cpu.hl == dbuf:
            held = mm.peek(tag, 2)
            held = held[0] | held[1] << 8
            if held == mm.cpu.de:
                mm.cpu.f &= ~0x01        # the buffer holds it already
                return
            buf, off = disk.region(held)
            buf[off:off + E.SECSIZE] = bytes(mm.peek(dbuf, E.SECSIZE))
            mm.poke(flag, b"\x00")
        if mm.peek(flag, 1)[0] != 1:
            mm.poke(tag + 1, b"\xFF")   # dskio's dbt_clr: a transfer clears the tag unless a sector is held
        buf, off = disk.region(mm.cpu.de)
        mm.poke(mm.cpu.hl, bytes(buf[off:off + E.SECSIZE]))
        mm.cpu.f &= ~0x01

    m.trap("read_sector", read_sector)


def new_disk(m, clusters, size):
    """A file of `clusters` contiguous clusters from FIRST, `size` bytes; the disk sized to hold them."""
    links = [(c, c + 1) for c in range(FIRST, FIRST + clusters - 1)] + [(FIRST + clusters - 1, E.EOC)]
    disk = E.Disk("R.DAT", first_cluster=FIRST, size=size, chain_links=links)
    total = max(E.TOTAL_CLUSTERS, FIRST + clusters + 2)
    disk.data = bytearray(b"\xAA" * (total * E.SECPERCLUS * E.SECSIZE))
    disk.install(m)
    m.trap("fat_total_clusters", lambda mm: (setattr(mm.cpu, "de", total), setattr(mm.cpu, "f", mm.cpu.f & ~0x01)))
    held_reads(m, disk)
    return disk


def case(lenr, k, check, clusters=CLUSTERS, size=SIZE):
    m = E.new_machine()
    disk = new_disk(m, clusters, size)
    rec = bytes((k * 7 + i * 13 + 1) & 0xFF or 1 for i in range(lenr))
    off = (FIRST - 2) * E.SECPERCLUS * E.SECSIZE + k * lenr
    straddle = (k * lenr) // E.SECSIZE != (k * lenr + lenr - 1) // E.SECSIZE
    tag = f"LEN {lenr:3d} record {k + 1:3d} (offset {k * lenr}{', straddles' if straddle else ''})"

    E.setup_fcb(m, "R.DAT", rs=lenr, rr=k, disk=disk)
    m.poke(DTA_W, rec)
    m.poke_w(m.addr("DOS_DTAPTR"), DTA_W)
    cpu = m.call("wrblk_body", de=E.FCB, hl=1)
    check(cpu.a == 0, f"{tag}: PUT A={cpu.a} (want 0)")
    m.call("dbuf_flush")         # a part-written sector is held by the call, as the CF-3300's; FCLOSE writes it
    check(bytes(disk.data[off:off + lenr]) == rec, f"{tag}: the record's bytes at its own offset")
    before = disk.data[off - 1] if off > (FIRST - 2) * E.SECSIZE else 0xAA
    after = disk.data[off + lenr]
    check(before == 0xAA and after == 0xAA, f"{tag}: the bytes on either side untouched ({before:02X} {after:02X})")

    E.setup_fcb(m, "R.DAT", rs=lenr, rr=k, disk=disk)
    m.poke(DTA_R, bytes(lenr))
    m.poke_w(m.addr("DOS_DTAPTR"), DTA_R)
    cpu = m.call("k47b2_body", de=E.FCB, hl=1)
    check(cpu.a == 0 and (cpu.hl & 0xFFFF) == 1, f"{tag}: GET A={cpu.a} HL={cpu.hl & 0xFFFF} (want 0, 1)")
    check(bytes(m.peek(DTA_R, lenr)) == rec, f"{tag}: GET reads the record back")
    rr = struct.unpack("<I", bytes(m.peek(E.FCB + 33, 3)) + b"\0")[0]
    check(rr == k + 1, f"{tag}: the random record is the record number after it ({rr}, want {k + 1})")


def run():
    E.build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    for lenr, ks in ((1, (0, 511, 512)), (3, (0, 170, 171)), (32, (0, 15, 16)), (100, (0, 5, 10)),
                     (255, (1, 2, 4)), (256, (0, 1, 3))):
        for k in ks:
            case(lenr, k, check)
    # Past 128 KB in a 150 KB file (the chain walk's whole sector number, not its low byte), one straddling.
    for lenr, k in ((256, 520), (100, 1320)):
        case(lenr, k, check, clusters=300, size=300 * E.SECSIZE)
    # GET at the end of a file over 64 KB: nothing there (A = 1, HL = 0: BASIC's Input past end); the record
    # before it is read.
    for k, want in ((699, (0, 1)), (700, (1, 0))):
        m = E.new_machine()
        disk = new_disk(m, 140, 70000)
        E.setup_fcb(m, "R.DAT", rs=100, rr=k, disk=disk)
        m.poke_w(m.addr("DOS_DTAPTR"), DTA_R)
        cpu = m.call("k47b2_body", de=E.FCB, hl=1)
        got = (cpu.a, cpu.hl & 0xFFFF)
        check(got == want, f"GET record {k + 1} of a 70000-byte file, LEN 100: A, HL = {got} (want {want})")
    print(f"\n{'ALL PASS' if not fails else f'{fails} FAIL(S)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
