# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for D-COPYSLOW step 3 S3: the CF-3300's FAT write-back (img_flush) and the dirty image.

The CF-3300 (evidence/AE_m1_fatwb.out, M1; AE_m2_dirty.out, M2): no FAT write per cluster; at the end of a
WRBLK call / a CLOSE the directory sector is written, then FAT copy 1 (all its sectors), read back, then FAT copy 2,
read back. A mount past the 2-second window with a dirty image reads the media sector only and KEEPS the image.
Joost's rulings: the read-back is read only (nothing compared, nothing stored); drive A only (B writes through).

zerobas: fat_write_fat_entry patches the image and sets IMG_ST bit 7 (drive A); img_flush writes every copy from
the image and reads it back into SECTOR_BUF (never FAT_MBUF: the directory sector callers patch again lives
there), clears bit 7 first: after a failure nothing is pending (evidence/AE_wpover.out). The harness traps the DRIVER (dskio), so read_sector,
fatprim_write_sector, bdos_dskio and dc_result's code mapping all run for real; every sector command is logged.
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
ROM = tp("zb_imgflush_ut.rom")
SYM = tp("zb_imgflush_ut.sym")
DPB_A = 0xF195
FLUSH = [("W", 1), ("W", 2), ("W", 3), ("R", 1), ("R", 2), ("R", 3),
         ("W", 4), ("W", 5), ("W", 6), ("R", 4), ("R", 5), ("R", 6)]
EOC = 0xFFF


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def new_disk():
    secs = {n: bytearray(512) for n in range(0, 20)}
    secs[0][0] = 0xEB
    for base in (1, 4):
        secs[base][0:3] = bytes([0xF9, 0xFF, 0xFF])
    secs[7][0:11] = b"FILE    DAT"
    return secs


def ent(buf, c):
    o = c * 3 // 2
    v = buf[o] | buf[o + 1] << 8
    return v >> 4 if c & 1 else v & 0xFFF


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
    def no_date(mach):                              # the date: not this test's -- but its exit HL is (D-DISKCARVE
        mach.cpu.hl = (mach.cpu.hl + 26) & 0xFFFF    # 2026-12-02: out HL = the entry + 26, fat_dir_patch goes on there)
    m.trap("dir_stamp_date", no_date)
    m.poke_w(s["DPBLIST"], DPB_A)
    m.poke(s["DSK_CURDRV"], 0)
    m.poke(s["DK_FCB_DRV"], 0)
    m.poke(s["DRVCNT"], 2)
    m.poke(s["DISKVE"] + 1, 0)                      # no disk-error handler: BASIC's route

    def clock(stamp, now):
        m.poke_w(s["DSK_STAMP"], stamp)
        m.poke_w(s["JIFFY"], now)

    def img_st():
        return m.mem[s["IMG_ST"]]

    def img():
        return bytes(m.mem[s["FAT_IMG"]:s["FAT_IMG"] + 1536])

    def on_disk(base):
        return bytes(d["disk"][base] + d["disk"][base + 1] + d["disk"][base + 2])

    def call(name, **kw):
        log.clear()
        return m.call(name, **kw)

    clock(1000, 1000)
    m.poke(s["IMG_ST"], 0)
    cpu = call("fat_mount")
    check(not carry(cpu) and img_st() == 1, f"the mount: Cy={carry(cpu)}, IMG_ST ${img_st():02X} (want $01)")

    # 1. clean: img_flush issues nothing, fat_dir_update writes only the entry
    cpu = call("img_flush")
    check(not carry(cpu) and log == [], f"clean img_flush: {log} (want [])")
    m.poke_w(s["FWR_DIRSEC"], 7)
    m.poke_w(s["FWR_DIROFF"], 0)
    m.poke_w(s["FWR_FIRST"], 5)
    m.poke(s["FWR_BYTES"], (1000).to_bytes(4, "little"))
    cpu = call("fat_dir_update")
    check(not carry(cpu) and log == [("R", 7), ("W", 7)],
          f"clean fat_dir_update: {log} (want [R7, W7]: no FAT command)")

    # 2. a patch: NO command, the image dirty
    cpu = call("fat_write_fat_entry", hl=5, de=6)
    cpu = m.call("fat_write_fat_entry", hl=6, de=EOC)
    check(not carry(cpu) and log == [] and img_st() == 0x81 and ent(img(), 5) == 6 and ent(img(), 6) == EOC,
          f"drive A patches: {log} (want []), IMG_ST ${img_st():02X} (want $81), image 5->{ent(img(), 5)}")
    check(ent(on_disk(1), 5) == 0, "... and the disk's FAT untouched")

    # 3. the CF's order at a CLOSE: the entry, then copy 1 + read back, then copy 2 + read back
    m.poke(s["SECTOR_BUF"], b"\xA5" * 512)
    cpu = call("fat_dir_update")
    mbuf = bytes(m.mem[s["FAT_MBUF"]:s["FAT_MBUF"] + 512])
    check(not carry(cpu) and log == [("R", 7), ("W", 7)] + FLUSH,
          f"dirty fat_dir_update: {log} (want R7 W7, then {FLUSH})")
    check(img_st() == 0x01 and on_disk(1) == img() and on_disk(4) == img(),
          f"... IMG_ST ${img_st():02X} (want $01: clean), both copies == the image")
    check(mbuf == bytes(d["disk"][7]) and mbuf[26] == 5,
          "... the read-back never lands in FAT_MBUF (it still holds the entry's sector, first cluster 5)")
    check(bytes(m.mem[s["SECTOR_BUF"]:s["SECTOR_BUF"] + 512]) == bytes(d["disk"][6]),
          "... it lands in SECTOR_BUF (copy 2's last sector, read only)")

    # 4. a failed WRITE (write protected, code 0): the code returned, the image CLEAN -- marked so before the
    # write, as the CF-3300, whose $50A9 writes nothing after an Abort on its FAT write (evidence/AE_wpover.out)
    call("fat_write_fat_entry", hl=7, de=EOC)
    d["fail"] = ("W", 5, 0)
    cpu = call("img_flush")
    check(carry(cpu) and log == FLUSH[:8] and not img_st() & 0x80 and m.mem[s["DISKOP_ERR"]] == 68,
          f"write-protected copy 2: Cy={carry(cpu)}, {log} (want {FLUSH[:8]}), IMG_ST ${img_st():02X} "
          f"(want bit 7 clear), DISKOP_ERR {m.mem[s['DISKOP_ERR']]} (want 68)")
    d["fail"] = None
    cpu = call("img_flush")
    check(not carry(cpu) and log == [], f"... the next img_flush writes nothing: {log}")

    # 5. a failed READ-BACK (CRC, code 4): the same
    call("fat_mount")
    call("fat_write_fat_entry", hl=8, de=EOC)
    d["fail"] = ("R", 2, 4)
    cpu = call("img_flush")
    check(carry(cpu) and log == FLUSH[:5] and not img_st() & 0x80 and m.mem[s["DISKOP_ERR"]] == 69,
          f"a CRC on the read-back: Cy={carry(cpu)}, {log} (want {FLUSH[:5]}), IMG_ST ${img_st():02X}, "
          f"DISKOP_ERR {m.mem[s['DISKOP_ERR']]} (want 69)")
    d["fail"] = None

    # 6. a mount past 2 s with a dirty image: the media sector only, the image KEPT (M2)
    call("fat_mount")                       # the failed transfer left no valid image: read in full
    call("fat_write_fat_entry", hl=9, de=EOC)
    before = img()
    clock(2000, 2200)
    cpu = call("fat_mount")
    check(not carry(cpu) and log == [("R", 1)] and img() == before and img_st() == 0x81,
          f"dirty, a mount past 2 s: {log} (want [R1]: the media sector only), image kept "
          f"{img() == before}, IMG_ST ${img_st():02X} (want $81)")
    clock(2200, 2210)
    cpu = call("fat_mount")
    check(not carry(cpu) and log == [] and img_st() == 0x81, f"... within 2 s: {log} (want [])")

    # 7. rrnd_finish (WRBLK / WRRND / WRZER's end): NO write-back since D-BLKIOPERCALL (2026-12-02) -- the CF-3300
    # writes its FAT at FCLOSE, not after each call (evidence/AE_fdcseq_calls.out); A and HL kept, the image dirty
    st0 = img_st()
    cpu = call("rrnd_finish", a=0, hl=0x1234)
    check(log == [] and cpu.a == 0 and cpu.hl == 0x1234 and img_st() == st0,
          f"rrnd_finish: {log} (want [] -- the FAT waits for FCLOSE), A {cpu.a} HL ${cpu.hl:04X} (want 0, $1234), "
          f"IMG_ST ${img_st():02X} (want ${st0:02X}: unchanged)")
    call("img_flush")                               # (the FCLOSE's write-back)
    call("fat_write_fat_entry", hl=9, de=EOC)       # dirty again: the img_inval row below wants a dirty image

    # 8. img_inval (a swap, FORMAT, WRABS, DSKO$): the dirty image written back FIRST, then dropped
    cpu = call("img_inval", bc=0x1111, de=0x2222, hl=0x3333)
    check(log == FLUSH and img_st() == 0 and cpu.bc == 0x1111 and cpu.de == 0x2222 and cpu.hl == 0x3333,
          f"img_inval, dirty: {log == FLUSH} (the write-back first), IMG_ST ${img_st():02X} (want 0), "
          f"BC DE HL kept")
    cpu = call("img_inval")
    check(log == [], f"... clean: {log} (want [])")

    # 9. drive B: no image of its own -- each patch written through at once (its sector, every copy),
    #    no read-back, never dirty
    clock(3000, 3000)
    call("fat_mount")
    m.poke(s["DSK_CURDRV"], 1)
    m.poke(s["IMG_ST"], 0)
    cpu = call("fat_write_fat_entry", hl=10, de=EOC)
    check(not carry(cpu) and log == [("W", 1), ("W", 4)] and img_st() == 0,
          f"drive B: {log} (want [W1, W4]), IMG_ST ${img_st():02X} (want 0)")
    m.poke(s["DSK_CURDRV"], 0)

    print()
    print("ALL PASS -- the FAT goes back once, after the entry, each copy read back; a failed write leaves it clean"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
