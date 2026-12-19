# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: D-COPYSLOW (2026-12-01) -- the whole-sector write skips its pre-read.

wrblk_body read every destination sector before copying the caller's bytes into
it (SECTOR_BUF as a read-modify-write buffer). MSX-DOS COPY writes whole 512-byte
sectors, so that read was one wasted FDC command (and its rotation) per sector.
Now wroe_read (disk/runtime.asm), wrblk_read_or_extend_sector's last step, reads
only when the pass leaves some of the sector's bytes unwritten: a pass starting
on a sector boundary with >= 512 bytes left writes the sector from the DTA alone.

Cases (record size 1, so RR is the byte offset; one sector a cluster):
  (1) 1024 B at offset 0 of a 2-sector file: 2 data writes, NO data read.
  (1b) the same on an empty file (both clusters freshly allocated): no data read.
  (2) 100 B at offset 200: the sector is read first, and its other 412 bytes
      keep the disk's.
  (3) 724 B at offset 300 (to the end of sector 1): sector 0 is read (its
      first 300 bytes kept), sector 1 is not.
  (4) 600 B at offset 0 of an empty file: sector 0 whole (no read), sector 1
      freshly allocated and PARTLY written -- not read either: it lies past the
      file's end, and both references write such a sector without reading it
      (evidence/AE_verifydefault.out). Its tail is whatever the buffer held.
  (5) 100 B at offset 300 of a 300-byte file: the sector holds the file's
      bytes, so it is read first and its first 300 bytes kept.

Harness: tests/test_wrblk_body_e2e.py's Disk / Machine (read_sector and
write_sector mocked against an in-memory image), the calls counted here.
Clean-room: our own routine and synthetic disk image only.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from test_wrblk_body_e2e import (  # noqa: E402
    Disk, EOC, FCB, FIRSTDATA, SECSIZE, build, close_fcb, get_fat12,
    new_machine, setup_fcb,
)

DTA = 0xC000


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


def sec_of(cluster):
    return FIRSTDATA + cluster - 2


def chain_of(disk):
    c, _ = disk.dirent()
    out = []
    while 2 <= c < 0x0FF8:
        out.append(c)
        c = get_fat12(disk.fat, c)
    return out


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def write(disk, rr, n, pattern):
        m = new_machine()
        log = install_counting(disk, m)
        setup_fcb(m, "DATA.BIN", rs=1, rr=rr, disk=disk)
        m.poke(DTA, pattern[:n])
        cpu = m.call("wrblk_body", de=FCB, hl=n)
        log_data = {k: [s for s in v if s >= FIRSTDATA] for k, v in log.items()}
        check(close_fcb(m) == 0, "  FCLOSE: A=0")
        # D-BLKIOPERCALL (2026-12-03): the data writes FCLOSE made (a part-written sector is HELD by the call)
        log_data["wc"] = [s for s in log["w"] if s >= FIRSTDATA][len(log_data["w"]):]
        return cpu.a, log_data

    pat = bytes((i * 7 + 3) & 0xFF for i in range(1024))

    # (1) 1024 B at a sector boundary, existing 2-sector file
    disk = Disk("DATA.BIN", first_cluster=5, size=1024, chain_links=[(5, 6), (6, EOC)])
    a, log = write(disk, 0, 1024, pat)
    check(a == 0, f"(1) 1024 B at offset 0: A={a}")
    check(log["r"] == [], f"(1) no data-sector read (got {log['r']})")
    check(log["w"] == [sec_of(5), sec_of(6)], f"(1) 2 data writes, sectors {log['w']}")
    got = bytes(disk.data[(5 - 2) * SECSIZE:(5 - 2) * SECSIZE + 1024])
    check(got == pat, "(1) both sectors hold the caller's bytes")

    # (1b) the same on an EMPTY file: both clusters freshly allocated
    disk = Disk("DATA.BIN", first_cluster=0, size=0)
    a, log = write(disk, 0, 1024, pat)
    ch = chain_of(disk)
    check(a == 0 and len(ch) == 2, f"(1b) empty file, 1024 B: A={a}, chain {ch}")
    check(log["r"] == [], f"(1b) no data-sector read (got {log['r']})")
    check(log["w"] == [sec_of(c) for c in ch], f"(1b) 2 data writes, sectors {log['w']}")
    got = b"".join(bytes(disk.data[(c - 2) * SECSIZE:(c - 1) * SECSIZE]) for c in ch)
    check(got == pat, "(1b) both sectors hold the caller's bytes")
    check(disk.dirent()[1] == 1024, f"(1b) size {disk.dirent()[1]}")

    # (2) 100 B mid-sector: read first, the other bytes kept
    disk = Disk("DATA.BIN", first_cluster=5, size=512, chain_links=[(5, EOC)])
    a, log = write(disk, 200, 100, pat)
    base = (5 - 2) * SECSIZE
    check(a == 0, f"(2) 100 B at offset 200: A={a}")
    check(log["r"] == [sec_of(5)], f"(2) the sector read once first (got {log['r']})")
    check(log["w"] == [] and log["wc"] == [sec_of(5)],
          f"(2) HELD by the call (writes {log['w']}, want []) and written once at FCLOSE (got {log['wc']}) -- "
          f"the CF-3300's part-written sector (D-BLKIOPERCALL, evidence/AE_fdcseq_partial.out)")
    sec = bytes(disk.data[base:base + SECSIZE])
    check(sec[200:300] == pat[:100], "(2) the record's 100 bytes landed")
    check(sec[:200] == bytes([0xAA] * 200) and sec[300:] == bytes([0xAA] * 212),
          "(2) the sector's other 412 bytes keep the disk's")

    # (3) mid-sector start spanning the whole next sector: only the first read
    disk = Disk("DATA.BIN", first_cluster=5, size=1024, chain_links=[(5, 6), (6, EOC)])
    a, log = write(disk, 300, 724, pat)
    check(a == 0, f"(3) 724 B at offset 300: A={a}")
    check(log["r"] == [sec_of(5)], f"(3) only the first sector read (got {log['r']})")
    check(log["w"] == [sec_of(5), sec_of(6)], f"(3) both written (got {log['w']})")
    got = bytes(disk.data[base:base + 1024])
    check(got[:300] == bytes([0xAA] * 300), "(3) sector 0's first 300 bytes keep the disk's")
    check(got[300:] == pat[:724], "(3) the 724 bytes landed")

    # (4) a freshly allocated sector PARTLY written: past the end, not read
    disk = Disk("DATA.BIN", first_cluster=0, size=0)
    a, log = write(disk, 0, 600, pat)
    ch = chain_of(disk)
    check(a == 0 and len(ch) == 2, f"(4) empty file, 600 B: A={a}, chain {ch}")
    check(log["r"] == [], f"(4) no data read: both sectors lie past the end (got {log['r']})")
    got = bytes(disk.data[(ch[0] - 2) * SECSIZE:(ch[0] - 1) * SECSIZE]) + \
        bytes(disk.data[(ch[1] - 2) * SECSIZE:(ch[1] - 1) * SECSIZE])
    check(got[:600] == pat[:600], "(4) the 600 bytes landed")

    # (5) the file's last, part-filled sector: it holds the file's bytes, so it is read
    disk = Disk("DATA.BIN", first_cluster=5, size=300, chain_links=[(5, EOC)])
    a, log = write(disk, 300, 100, pat)
    check(a == 0 and log["r"] == [sec_of(5)], f"(5) 100 B at 300 of a 300-byte file: A={a}, read {log['r']}")
    sec = bytes(disk.data[base:base + SECSIZE])
    check(sec[:300] == bytes([0xAA] * 300) and sec[300:400] == pat[:100],
          "(5) its first 300 bytes keep the disk's, the 100 landed")

    print()
    print("ALL PASS — D-COPYSLOW whole-sector WRBLK skips its pre-read"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
