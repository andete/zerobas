# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for ovf_call (basic/ovfcall.asm), the call into the overflow ROM.

The other host tests never run it: Machine's bridge (tests/msxtest.py) traps `ovf_call` itself. This one takes the bridge
out and runs the real routine, with CALSLT replaced by a stub that changes IX and IY, as a CALSLT may.
"""

import os
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

MAIN_ROM, MAIN_SYM = tp("zb_ovfcall_main.rom"), tp("zb_ovfcall_main.sym")


def build():
    assemble_main(MAIN_ROM, MAIN_SYM)


def run():
    build()
    m = Machine(MAIN_ROM, MAIN_SYM, rom_base=MAIN_BASE)
    s = m.sym
    del m.traps[s["ovf_call"]]          # the REAL ovf_call, not the bridge
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    seen = {}

    def calslt(mach):
        c = mach.cpu
        seen.update(iy=c.iy, ix=c.ix, hl=c.hl, de=c.de)
        c.ix = c.iy = 0x5A5A
        c.a = 0x42                          # the tenant's result

    m.trap("CALSLT", calslt)

    c = m.call("ovf_call", ix=0x0123, hl=0x1111, de=0x2222)
    check(seen.get("iy", 0) >> 8 == 0x8B, f"CALSLT saw IYh = the slot id $8B (got {seen.get('iy', 0):#06x})")
    check((seen.get("hl"), seen.get("de"), seen.get("ix")) == (0x1111, 0x2222, 0x0123),
          "HL, DE and IX reach CALSLT unchanged")
    check(c.a == 0x42 and not c.f & 1, "A = the tenant's result, CF = 0")

    return fails


if __name__ == "__main__":
    f = run()
    print(f"{'OK' if not f else 'FAILED'}: {f} failure(s)")
    sys.exit(1 if f else 0)
