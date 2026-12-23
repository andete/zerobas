# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the sub-ROM bridge lets a tenant write into the CALLER's stack frame
(D-WSZERO S16.0, evidence/shblk_plan.md §4).

On the machine a CALSLT tenant runs on the caller's own Z80 stack, so anything the
caller keeps above its SP -- the string-heap parameter block that S16 moves onto the
stack, or any pointer into a caller frame -- is the same RAM to both. The flat harness
(tests/msxtest.py `_install_subrom_bridge`) used to run a page-0 tenant on a PRIVATE
stack starting at $F380 and copy back everything EXCEPT [$F300,$F380): a tenant write
into that band was dropped with no error. This row makes the drop visible.

The case: the caller sits at SP = $F360, so the block sh_go pushes for the string tenant
is in that band. SHOP_VAL parses the string at STRPTR and answers in the block: the integer
where DE was, the type 0 where BC was, no error where the operation was. sh_go pops all
three, so a faithful bridge returns DE = 123, C = 0, A = 0 for "123".
"""

import os
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_bridgestack.rom")
SYM = tp("zb_bridgestack.sym")
SETSRC = 0xC300     # source descriptor [len][ptr]
BODY = 0xC500       # its body
CALLER_SP = 0xF360  # the caller's stack pointer at the call


def run():
    assemble_main(ROM, SYM)
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    s = m.sym
    # the heap setup of tests/test_str_engine.py (see its comments)
    m.poke_w(s["PRGEND"], 0x9000)
    m.poke(0x9000, b"\x00\x00")
    m.empty_vars(0x9002)
    m.poke(0x9002, b"\x00\x00")
    m.poke_w(s["POOLSIZE"], 4096)
    m.call("heap_reset")

    m.poke(BODY, b"123")
    m.poke(SETSRC, bytes([3]))
    m.poke_w(SETSRC + 1, BODY)
    m.poke_w(s["STRPTR"], SETSRC)
    m.cpu.sp = CALLER_SP
    cpu = m.call("sh_go", keep_sp=True, a=s["SHOP_VAL"], bc=0x55AA, de=0x55AA, hl=0x55AA)

    ok = cpu.de == 123 and cpu.bc & 0xFF == 0 and cpu.a == 0
    print(f"  {'PASS' if ok else 'FAIL'}  the tenant's answer in the block below ${CALLER_SP:04X}: "
          f"DE={cpu.de} C={cpu.bc & 0xFF} ERR={cpu.a}")
    fails = 0 if ok else 1
    return fails


if __name__ == "__main__":
    f = run()
    print("FAIL" if f else "PASS")
    sys.exit(1 if f else 0)
