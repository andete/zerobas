# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: D-COMLOAD (2026-12-02) -- RDBLK's run copy (k47b2_run) answers as the byte path did.

MSX-DOS's COMMAND.COM loads a .COM with ONE random block read ($27, record size 1,
count = the size, DTA $0100). k47b2_body's transfer loop moved it a byte at a time,
~110 ms of CPU a sector, so each next sector's slot was missed (19.26 s for a 53376 B
.COM against the CF-3300's 7.75, scratchpad/AE_comload.out). k47b2_run copies a run of
buffered bytes with one LDIR (P1_BLIT for a page-1 DTA) and moves every counter the
byte path moves. It is a SPEED change only, so every row here runs the same read
TWICE on fresh machines: once as built, once with k47b2_run trapped to answer
"nothing moved" (Cy = 1) -- which leaves exactly the byte path, unchanged -- and
requires the two to agree on everything the call leaves behind: the DTA bytes
(canary-filled around the transfer), A, HL, BC, IX, IY, the whole FCB (+28..31 the
running cluster, +33..35 the random record), BDOS_BYTESLEFT and the RDBLK_* cells,
and the number of sector reads. Each row also counts the runs (entries into
kr_copy) and the bytes they carried, so a run copy that silently fell back to the
byte path fails here rather than passing as "identical".

Rows: RS = 1 over several sectors (whole file asked for, more than the file asked
for, from mid-file), the DTA in page 0 ($0100, COMMAND.COM's), page 2 crossing into
page 3, page 0 crossing into page 1 (P1_BLIT, modelled as test_p1rdblk.py does);
RS = 128 and RS = 3 and RS = 300 across sector boundaries with a zero-padded final
partial record and EOF; a clean EOF at a sector boundary; a read past the end.

Clean-room: our own routine and our own synthetic FAT12 image (test_rdblk_randrecord's
helpers).
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from test_rdblk_randrecord import FCB, make_file, new_machine, setup_fcb  # noqa: E402
from test_wrblk_body_e2e import build  # noqa: E402

CANARY = 0xEE


def run_one(data, rs, rr, count, dta, span, fast):
    """One RDBLK on a fresh machine. fast=False traps k47b2_run to Cy = 1 (the byte path)."""
    m = new_machine()
    reads = []
    make_file(m, "DATA.BIN", data)
    rd = m.traps[m.addr("read_sector")]
    m.trap("read_sector", lambda mm: (reads.append(mm.cpu.de), rd(mm)))
    setup_fcb(m, "DATA.BIN", rs=rs, rr=rr)
    m.poke_w(m.addr("DOS_DTAPTR"), dta)
    lo, hi = dta - 16, dta + span
    for a in range(lo, hi):                 # the canary -- never over the ROM image in page 1
        if not 0x4000 <= a < 0x8000:
            m.mem[a] = CANARY
    page1, blits = {}, []

    def p1blit(mm):                         # the RAM under page 1 (test_p1rdblk.py's model)
        c = mm.cpu
        blits.append(c.bc)
        for i in range(c.bc):
            page1[(c.de + i) & 0xFFFF] = mm.mem[(c.hl + i) & 0xFFFF]
        c.hl, c.de, c.bc = (c.hl + c.bc) & 0xFFFF, (c.de + c.bc) & 0xFFFF, 0
    m.trap("P1_BLIT", p1blit)
    if not fast:
        def no_run(mm):
            mm.cpu.f |= 0x01
        m.trap("k47b2_run", no_run)
    runs = {"n": 0, "bytes": 0}
    krc, kwn = m.addr("kr_copy"), m.addr("kw_n")
    step = m.cpu.step

    def counting_step():
        if m.cpu.pc == krc:                 # a run through the buffer
            runs["n"] += 1
            runs["bytes"] += m.cpu.bc
        elif m.cpu.pc == kwn:               # whole sectors straight into the DTA (kr_whole, B of them)
            runs["n"] += 1
            runs["bytes"] += 512 * m.cpu.b
        return step()
    m.cpu.step = counting_step
    cpu = m.call("k47b2_body", de=FCB, hl=count)
    cells = {n: m.peek(m.addr(n), w) for n, w in (
        ("BDOS_BYTESLEFT", 4), ("RDBLK_BUFPOS", 2), ("RDBLK_DST", 2), ("RDBLK_CNT", 2),
        ("RDBLK_DONE", 2), ("RDBLK_REQ", 2))}
    # the page-1 range's ROM image is not RAM: compare what the blit model got instead
    mem = bytes(m.mem[lo:hi]) if not (lo < 0x8000 and hi > 0x4000) else \
        bytes(m.mem[lo:0x4000]) + bytes(m.mem[max(hi, 0x8000):hi])
    return dict(a=cpu.a, hl=cpu.hl & 0xFFFF, bc=cpu.bc & 0xFFFF, ix=cpu.ix & 0xFFFF,
                iy=cpu.iy & 0xFFFF, dta=mem, page1=page1, fcb=m.peek(FCB, 37), cells=cells,
                reads=reads, runs=runs, blits=blits)


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def row(label, data, rs, rr, count, dta, span, want_a, want_hl, want_dta=None,
            min_run_bytes=0):
        new = run_one(data, rs, rr, count, dta, span, fast=True)
        old = run_one(data, rs, rr, count, dta, span, fast=False)
        same = [k for k in ("a", "hl", "bc", "ix", "iy", "dta", "page1", "fcb", "cells", "reads")
                if new[k] != old[k]]
        check(not same, f"{label}: run path == byte path (differs in: {same or 'nothing'})")
        check(new["a"] == want_a and new["hl"] == want_hl,
              f"  A={new['a']} HL={new['hl']} (want {want_a}, {want_hl})")
        if want_dta is not None:
            got = new["dta"][16:16 + len(want_dta)] if not new["page1"] else \
                bytes(new["page1"].get(dta + i, new["dta"][16 + i] if dta + i < 0x4000 else CANARY)
                      for i in range(len(want_dta)))
            check(got == want_dta, f"  the DTA holds the expected {len(want_dta)} bytes")
        check(old["runs"]["n"] == 0, f"  the trapped run copied nothing ({old['runs']['n']} runs)")
        check(new["runs"]["bytes"] >= min_run_bytes,
              f"  {new['runs']['n']} runs carried {new['runs']['bytes']} B "
              f"(want >= {min_run_bytes}: the run path was taken)")
        return new

    f3000 = bytes((i * 7 + (i >> 8)) & 0xFF for i in range(3000))   # 6 sectors, the last partial

    # --- RS = 1, COMMAND.COM's shape: RR 0, count = the size, DTA $0100 (page 0) ---------------
    r = row("RS=1 whole file, DTA $0100", f3000, 1, 0, 3000, 0x0100, 3600, 0, 3000, f3000,
            min_run_bytes=2900)
    check(r["fcb"][33:36] == struct.pack("<I", 3000)[:3], "  RR := 3000 (+33..35)")
    # more asked for than the file holds: A = 1, HL = the size
    row("RS=1 count past the end, DTA $8100", f3000, 1, 0, 0x7FFF, 0x8100, 3600, 1, 3000, f3000,
        min_run_bytes=2900)
    # from mid-file (RR 700: mid-sector), a count that ends mid-sector
    row("RS=1 RR 700 count 1500", f3000, 1, 700, 1500, 0x8100, 2100, 0, 1500, f3000[700:2200],
        min_run_bytes=1400)
    # page 2 running into page 3: the last 256 bytes of page 2 go the byte path, no run crosses
    row("RS=1 DTA $BE80 (page 2 -> 3)", f3000, 1, 0, 3000, 0xBE80, 3600, 0, 3000, f3000,
        min_run_bytes=2500)
    # page 0 running into page 1: P1_BLIT for the page-1 part (dta_put's rule)
    r = row("RS=1 DTA $3B00 (page 0 -> 1, P1_BLIT)", f3000, 1, 0, 3000, 0x3B00, 3600, 0, 3000, f3000,
            min_run_bytes=2500)
    want_p1 = 3000 - (0x4000 - 0x3B00)
    big = [n for n in r["blits"] if n > 1]
    check(big and sum(r["blits"]) == want_p1,
          f"  the page-1 part went through P1_BLIT: {len(r['blits'])} blits, {len(big)} of them runs, "
          f"{sum(r['blits'])} B (want runs among them, {want_p1} B)")
    # a clean EOF at a sector boundary
    f1024 = bytes((i * 13 + 5) & 0xFF for i in range(1024))
    row("RS=1 1024 B file, count 2000", f1024, 1, 0, 2000, 0x8100, 2200, 1, 1024, f1024,
        min_run_bytes=1000)
    # at / past the end: nothing moves
    row("RS=1 RR = the size", f1024, 1, 1024, 5, 0x8100, 64, 1, 0)

    # --- RS > 1: whole records inside a sector by run, the zero-padded tail by byte --------------
    # RS 128, RR 1, 10 asked of a 1000 B file: records 1..7, the 7th 104 B + 24 zero
    row("RS=128 partial tail", f3000[:1000], 128, 1, 10, 0x8100, 1100, 1, 7,
        f3000[128:1000] + bytes(24), min_run_bytes=800)
    # RS 3 over 1100 B: records straddle every sector boundary; 367 records, the last 2 B + 1 zero
    row("RS=3 straddling, partial tail", f3000[:1100], 3, 0, 400, 0x8100, 1300, 1, 367,
        f3000[:1100] + bytes(1), min_run_bytes=1000)
    row("RS=3 100 records", f3000, 3, 0, 100, 0x8100, 400, 0, 100, f3000[:300],
        min_run_bytes=250)
    # RS 300 (two-byte record size), RR 2, across three sector boundaries
    row("RS=300 RR 2", f3000, 300, 2, 4, 0x8100, 1300, 0, 4, f3000[600:1800],
        min_run_bytes=1000)

    print()
    print("ALL PASS — D-COMLOAD run copy == the byte path" if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
