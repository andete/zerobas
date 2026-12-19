# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for attr_hl (basic/fat-prim-body.inc): which directory entries a disk operation sees.

Measured on the CF-3300 (evidence/AE_fcbhid.out, evidence/AE_basfcbhid.out): an entry with attribute 02h (hidden),
04h (system) or 10h (directory) is passed by unless the FCB's drive byte had bit 7 (DK_FCB_DRV bit 7, kept by
fcb_drv under MSX-DOS); read-only (01h) and archive (20h) are no barrier; the volume label (08h) is never a file.
attr_hl (HL = the attribute byte) answers Z for an entry the operation sees, NZ for one it skips.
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
ROM = tp("zb_attrhid_ut.rom")
SYM = tp("zb_attrhid_ut.sym")


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def want_seen(attr, drv):
    if attr & 0x08:
        return False
    if attr & 0x16:
        return bool(drv & 0x80)
    return True


def run():
    build()
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    s = m.sym
    fails = 0
    for drv in (0x00, 0x01, 0x02, 0x80, 0x81, 0x82):
        for attr in (0x00, 0x01, 0x02, 0x04, 0x06, 0x08, 0x10, 0x20, 0x21, 0x22, 0x0A, 0x18, 0x12):
            m.poke(s["DK_FCB_DRV"], drv)
            m.poke(0xC000, attr)                  # the entry's attribute byte, in RAM
            cpu = m.call("attr_hl", hl=0xC000)
            seen = bool(cpu.f & 0x40)
            ok = seen == want_seen(attr, drv)
            fails += not ok
            if not ok:
                print(f"FAIL  attr {attr:02X}h, DK_FCB_DRV {drv:02X}h: {'seen' if seen else 'skipped'}")
    print()
    print("ALL PASS -- attr_hl sees hidden / system / directory entries only with drive bit 7, never the label"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
