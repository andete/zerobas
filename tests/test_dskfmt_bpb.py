# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: DSKFMT's system area for each of the four choices, no emulator.

dskfmt_body builds the boot sector, both FATs and the root directory in memory and writes
them with DSKIO. The track writes (fmt_track) and DSKIO are trapped; DSKIO's call is where
the image is read back. The BPB fields are the CF-3300's four formats as its FORMAT writes
them (sectors per cluster, root entries, total sectors, media ID, sectors per FAT, heads);
the fixed fields (512 bytes per sector, 1 reserved sector, 2 FATs, 9 sectors per track)
are the same in all four. Each FAT starts with the media ID, $FF, $FF, and DSKIO gets the
media ID in C.

Clean-room: our own routine and the FAT12 boot-sector layout (published); the per-choice
values were measured on the CF-3300 as a black box.
"""

import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine  # noqa: E402

DISK_BASE = 0x4000
DRVCNT = 0xF347             # the machine's number of drives
ROM = tp("zb_dskfmt_bpb_ut.rom")
SYM = tp("zb_dskfmt_bpb_ut.sym")
DSK_MEDIA = 0xF313          # bit 7: this ROM is the first disk ROM, as its INIT leaves it
BUF = 0x8000                # the work area handed to DSKFMT (HL), BC bytes long
IMAGE = BUF + 8             # where the system area is built (fmt_buf)

# choice: (sectors / cluster, root entries, total sectors, media ID, sectors / FAT, heads)
FORMATS = {
    1: (1, 64, 0x0168, 0xFC, 2, 1),
    2: (2, 112, 0x02D0, 0xFD, 2, 2),
    3: (2, 112, 0x02D0, 0xF8, 2, 1),
    4: (2, 112, 0x05A0, 0xF9, 3, 2),
}


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def w(b, off):
    return b[off] | b[off + 1] << 8


def run_choice(choice, drive=0):
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    m.mem[DRVCNT] = 1       # one drive, A: selected
    m.mem[DSK_MEDIA] = 0xF9
    seen = {}

    def track(mm):
        mm.cpu.a = 0
        mm.cpu.f &= ~0x01

    def dskio(mm):
        seen["c"] = mm.cpu.c
        seen["img"] = bytes(mm.mem[IMAGE:IMAGE + 14 * 512])
        mm.cpu.a = 0
        mm.cpu.f &= ~0x01

    m.trap("fmt_track", track)
    m.trap("img_inval", lambda mm: None)
    m.trap("dskio", dskio)
    m.call("dskfmt_body", a=choice, hl=BUF, bc=0x6000, d=drive)
    seen["a"], seen["cy"] = m.cpu.a, m.cpu.f & 1
    return seen


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    for choice, (spc, root, total, media, spf, heads) in FORMATS.items():
        seen = run_choice(choice)
        if "img" not in seen:
            check(False, f"choice {choice}: DSKIO never called")
            continue
        b = seen["img"]
        got = (b[13], w(b, 17), w(b, 19), b[21], w(b, 22), w(b, 26))
        check(got == (spc, root, total, media, spf, heads),
              f"choice {choice}: BPB spc / root / total / media / FAT / heads = "
              f"{got[0]} / {got[1]} / ${got[2]:04X} / ${got[3]:02X} / {got[4]} / {got[5]} "
              f"(want {spc} / {root} / ${total:04X} / ${media:02X} / {spf} / {heads})")
        fixed = (w(b, 11), w(b, 14), b[16], w(b, 24))
        check(fixed == (512, 1, 2, 9), f"  fixed fields 512 / 1 / 2 / 9: {fixed}")
        fat1, fat2 = 512, 512 + spf * 512
        check(b[fat1:fat1 + 3] == bytes([media, 0xFF, 0xFF]) and b[fat2:fat2 + 3] == bytes([media, 0xFF, 0xFF]),
              f"  both FATs start {media:02X} FF FF: {b[fat1:fat1 + 3].hex()} / {b[fat2:fat2 + 3].hex()}")
        check(seen["c"] == media, f"  DSKIO's C = the media ID: ${seen['c']:02X}")

    seen = run_choice(1, drive=2)
    check("img" not in seen and (seen["a"], seen["cy"]) == (12, 1),
          f"a drive the machine does not have: nothing written, A = {seen['a']}, Cy = {seen['cy']}")
    print()
    print("ALL PASS — DSKFMT writes the CF-3300's four formats" if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
