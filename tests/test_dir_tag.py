# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for the held directory sector (DIR_TAG): rs_mbuf skips the read of the sector FAT_MBUF holds.

Both references keep the last root sector read and write a directory entry from it unread; a read of the
same sector is skipped, a different one read (evidence/AE_dirtag.out, evidence/AE_closedir.out). zerobas:
DIR_TAG names the sector FAT_MBUF holds as read; it is trusted only while the mount is kept (IMG_ST bit 0),
and a failed read or write through FAT_MBUF leaves no tag. The harness traps the driver (dskio), so
rs_mbuf, fws_mbuf, read_sector and the mount run for real; every sector command is logged.
A 720 KB media-$F9 disk: FAT copy 1 = sectors 1..3, copy 2 = 4..6, the root from 7.
"""

import os
import subprocess
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, carry  # noqa: E402

DISK_BASE = 0x4000
ROM = tp("zb_dirtag_ut.rom")
SYM = tp("zb_dirtag_ut.sym")
DPB_A = 0xF195


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def new_disk():
    secs = {n: bytearray(512) for n in range(0, 20)}
    secs[0][0] = 0xEB
    for base in (1, 4):
        secs[base][0:3] = bytes([0xF9, 0xFF, 0xFF])
    for n in range(7, 14):
        secs[n][0:11] = f"S{n:<7d}DAT".encode()    # each root sector marked by its first entry's name
    return secs


def run():
    build()
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    s = m.sym
    fails = 0
    log = []
    d = {"disk": new_disk(), "fail": None}      # fail = (kind, sector, code)

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def dskio(mach):
        cpu = mach.cpu
        wr = bool(cpu.f & 0x01)
        n, de, hl = cpu.b, cpu.de, cpu.hl
        for k in range(n):
            sec = de + k
            log.append(("W" if wr else "R", sec))
            if d["fail"] and d["fail"][:2] == ("W" if wr else "R", sec):
                cpu.a = d["fail"][2]
                cpu.f |= 0x01
                return
            if wr:
                d["disk"][sec] = bytearray(mach.peek(hl + 512 * k, 512))
            else:
                mach.poke(hl + 512 * k, bytes(d["disk"].get(sec, bytearray(512))))
        cpu.a = 0
        cpu.f &= ~0x01
    m.trap("dskio", dskio)
    m.poke_w(s["DPBLIST"], DPB_A)
    m.poke(s["DSK_CURDRV"], 0)
    m.poke(s["DK_FCB_DRV"], 0)
    m.poke(s["DRVCNT"], 2)
    m.poke(s["DISKVE"] + 1, 0)                      # no disk-error handler: BASIC's route
    m.poke(s["DSKCHG_CNT"], 60)

    def call(name, **kw):
        log.clear()
        return m.call(name, **kw)

    def held():
        return bytes(m.mem[s["FAT_MBUF"]:s["FAT_MBUF"] + 11]).decode("latin-1")

    def rs(sec):
        cpu = call("rs_mbuf", de=sec)
        return cpu, list(log)

    m.poke(s["DIR_TAG"], 0)                         # a stale tag from before power-on, as RAM might hold
    m.poke(s["IMG_ST"], 0)
    cpu = call("fat_mount")
    check(not carry(cpu) and m.mem[s["IMG_ST"]] == 1 and log[:1] == [("R", 1)],
          f"the full mount: {log} (want R1 first, then the FAT image), IMG_ST ${m.mem[s['IMG_ST']]:02X}")

    # 1. the first read of a root sector reads; the same sector again is held
    cpu, lg = rs(7)
    check(not carry(cpu) and lg == [("R", 7)] and held() == "S7      DAT", f"rs_mbuf 7: {lg} (want [R7]), {held()!r}")
    cpu, lg = rs(7)
    check(not carry(cpu) and cpu.a == 0 and lg == [] and held() == "S7      DAT",
          f"... 7 again: {lg} (want []: held), A {cpu.a} (want 0), {held()!r}")

    # 2. another sector reads, and the first is then a miss
    cpu, lg = rs(8)
    check(lg == [("R", 8)] and held() == "S8      DAT", f"rs_mbuf 8: {lg} (want [R8]), {held()!r}")
    cpu, lg = rs(7)
    check(lg == [("R", 7)] and held() == "S7      DAT", f"... then 7: {lg} (want [R7]), {held()!r}")

    # 3. what ends a kept mount (a full mount, a swap, FORMAT, DSKO$: mk_full) forgets the tag
    call("mk_full")
    check(m.mem[s["IMG_ST"]] == 0, f"mk_full: IMG_ST ${m.mem[s['IMG_ST']]:02X} (want 0)")
    cpu, lg = rs(7)
    check(lg == [("R", 7)], f"after mk_full, 7 held before: {lg} (want [R7])")
    m.poke(s["IMG_ST"], 1)

    # 4. a failed read leaves no tag: the next read of that sector, and of the one held before, both read
    # (a failed transfer also clears IMG_ST bit 0, bdos_dskio: set again here, so the tag alone decides)
    d["fail"] = ("R", 9, 2)
    cpu, lg = rs(9)
    check(carry(cpu) and lg == [("R", 9)] and m.mem[s["IMG_ST"]] & 1 == 0,
          f"a failed read of 9: Cy={carry(cpu)}, {lg}, IMG_ST ${m.mem[s['IMG_ST']]:02X} (want bit 0 clear)")
    d["fail"] = None
    m.poke(s["IMG_ST"], 1)
    cpu, lg = rs(9)
    check(lg == [("R", 9)], f"... 9 again: {lg} (want [R9]: no tag)")
    m.poke(s["DIR_TAG"], 9 - 7)
    d["fail"] = ("R", 10, 2)
    rs(10)
    d["fail"] = None
    m.poke(s["IMG_ST"], 1)
    cpu, lg = rs(9)
    check(lg == [("R", 9)], f"... and the sector held before a failed read: {lg} (want [R9])")

    # 5. a good write from FAT_MBUF keeps the tag; a failed one clears it (the buffer may hold a patch)
    rs(11)
    m.poke(s["FAT_MBUF"] + 1, b"X")
    cpu = call("fws_mbuf", de=11)
    check(not carry(cpu) and log == [("W", 11)], f"fws_mbuf 11: {log} (want [W11])")
    cpu, lg = rs(11)
    check(lg == [] and held() == "SX1     DAT", f"... then rs_mbuf 11: {lg} (want []), {held()!r}")
    d["fail"] = ("W", 11, 0)
    cpu = call("fws_mbuf", de=11)
    d["fail"] = None
    check(carry(cpu), f"a failed write of 11: Cy={carry(cpu)}")
    m.poke(s["IMG_ST"], 1)
    cpu, lg = rs(11)
    check(lg == [("R", 11)], f"... then rs_mbuf 11: {lg} (want [R11]: no tag)")

    # 6. dtag_clr (every other writer of FAT_MBUF calls it) keeps every register and flag
    cpu = m.call("dtag_clr", a=0x5A, bc=0x1234, de=0x5678, hl=0x9ABC)
    check((cpu.a, cpu.bc, cpu.de, cpu.hl) == (0x5A, 0x1234, 0x5678, 0x9ABC) and m.mem[s["DIR_TAG"]] == 0xFF,
          f"dtag_clr: A ${cpu.a:02X} BC ${cpu.bc:04X} DE ${cpu.de:04X} HL ${cpu.hl:04X}, "
          f"tag ${m.mem[s['DIR_TAG']]:02X} (want $FF)")
    cpu, lg = rs(11)
    check(lg == [("R", 11)], f"... then rs_mbuf 11: {lg} (want [R11])")

    print()
    print("ALL CHECKS PASSED" if not fails else f"{fails} CHECK(S) FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
