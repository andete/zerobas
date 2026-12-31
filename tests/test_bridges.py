# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for install_bridges (disk/runtime.asm): the block of MSX-DOS's slot routines runs wherever it is copied to.

The block is assembled for BR_BASE. Every instruction and table word that names an address in it must be moved by the pass, and
no other byte may change. The first byte of p0_env_tab ends the pass, so it may not occur again behind it.
"""

import os
import subprocess
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]

from msxtest import Machine  # noqa: E402
from z80_decode import decode  # noqa: E402

ROM, SYM = tp("zb_bridges_ut.rom"), tp("zb_bridges_ut.sym")
PLACES = (0xDD8C, 0xDD00, 0xD306, 0xC5F1, 0x9001, 0x8000)


def words(m, tab, block, end, base):
    """The offsets, from tab, of the words that hold an address of the block, as the table and the instructions have them."""
    size, found, at = end - block + 2, [], tab          # + 2: the cell behind the block (BC_TMP) is its own too
    while m.mem[at] | m.mem[at + 1] << 8:
        if base <= m.mem[at + 2] | m.mem[at + 3] << 8 < base + size:
            found.append(at + 2 - tab)
        at += 4
    at = block
    while at < end:
        i = decode(lambda a: m.mem[a], at)
        if i.length >= 3:
            w = at + i.length - 2
            if base <= m.mem[w] | m.mem[w + 1] << 8 < base + size:
                found.append(w - tab)
        at += i.length
    return found


def run():
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", os.path.join(ROOT, "disk", "disk.asm"), ROM, SYM],
                   check=True, capture_output=True)
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    m = Machine(ROM, SYM, rom_base=0x4000)
    tab, block, end, base = (m.addr(n) for n in ("p0_env_tab", "int_h_hiram_tmpl", "int_h_hiram_end", "BR_BASE"))
    rom, where = bytes(m.mem[tab:end]), words(m, tab, block, end, base)
    check(len(where) > 20, f"{len(where)} addresses in a block of {end - block} bytes")
    check(rom.count(rom[0]) == 1, f"the byte that ends the pass (${rom[0]:02X}) stands at the front alone")
    for place in PLACES:
        want = bytearray(rom)
        for w in where:
            v = (rom[w] | rom[w + 1] << 8) - base + place + (block - tab)
            want[w:w + 2] = bytes([v & 0xFF, v >> 8 & 0xFF])
        m.cpu.sp = 0xF000
        c = m.call("install_bridges", keep_sp=True, de=place)
        got = bytes(m.mem[place:place + len(rom)])
        bad = [f"+{i:03X}" for i in range(len(rom)) if got[i] != want[i]]
        check(not bad and c.hl == place, f"at ${place:04X}: every address moved, nothing else (wrong: {bad[:8]}, HL ${c.hl:04X})")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
