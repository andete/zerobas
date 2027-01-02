#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""check_diskrom_reach.py -- nothing the disk ROM or a game calls in the main ROM below $4000 may reach page 1.

The disk ROM calls main-ROM entries below $4000 (the Math-Pack's) while it is in page 1 itself, so a `call` or `jp` to
$4000-$7FFF from there runs the disk ROM's own bytes. This follows the code from each such entry in the built main ROMs and
fails on a way into page 1. Games do the same with IMULT and IDIV, with their own memory at $4000. `rst $30` (CALLF) names its slot and is allowed; it is how an error gets out (raise_now).

    python3 tools/check_diskrom_reach.py          # after `make machines`
    python3 tools/check_diskrom_reach.py --selftest
"""
from __future__ import annotations

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from z80_decode import decode  # noqa: E402

ROMS = (("build/zerobas-main-eu.rom", "build/basic-reloc.sym"), ("build/msx2/main.rom", "build/msx2/main.sym"),
        ("build/msx2+/main.rom", "build/msx2+/main.sym"), ("build/msxtr/main.rom", "build/msxtr/main.sym"))
BASIC, PAGE1 = 0x2000, 0x4000           # below $2000 stand the BIOS's own entries
GAMES = {0x3193: "IMULT, for games", 0x31E6: "IDIV, for games"}     # probes/cartridge/imult_probe.py, probes/cartridge/idiv_probe.py
NOT_TAKEN = {"op_pow"}                  # op_dbl's branch for `^`: IMULT comes there with `*`


def entries() -> dict[int, str]:
    out = dict(GAMES)
    for f in sorted(glob.glob(os.path.join(ROOT, "disk", "*.asm")) + glob.glob(os.path.join(ROOT, "disk", "*.inc"))):
        for m in re.finditer(r"(?m)^\s+(?:call|jp)\s+(?:n?[zc],\s*)?\$([0-3][0-9A-Fa-f]{3})\b", open(f).read()):
            if int(m[1], 16) >= BASIC:
                out.setdefault(int(m[1], 16), os.path.relpath(f, ROOT))
    return out


def reach(rom: bytes, entry: int) -> list[list[int]]:
    """the ways from entry into page 1, each a list of addresses, last first"""
    came, todo, bad = {}, [(entry, None)], []
    while todo:
        a, frm = todo.pop()
        if a in came:
            continue
        came[a] = frm
        if a >= PAGE1:
            bad.append(a)
            continue
        op, w = rom[a], rom[a + 1] | rom[a + 2] << 8
        if a < 0x200 or op == 0xF7:                     # the BIOS's jump table; CALLF
            continue
        size = decode(lambda x: rom[x & 0x7FFF], a).length + (op == 0xCF)     # SYNCHR's character
        near = a + 2 + (rom[a + 1] ^ 0x80) - 0x80
        if op == 0xC3 or op == 0x18:
            todo.append((w if op == 0xC3 else near, a))
            continue
        if op == 0xCD or op & 0xC7 in (0xC2, 0xC4):
            todo.append((w, a))
        elif op == 0x10 or op & 0xE7 == 0x20:
            todo.append((near, a))
        if op in (0xC9, 0xE9) or (op in (0xDD, 0xFD) and rom[a + 1] == 0xE9):
            continue
        todo.append((a + size, a))
    ways = []
    for a in bad:
        way = []
        while a is not None:
            way.append(a)
            a = came[a]
        ways.append(way)
    return ways


def names(sym: str) -> dict[int, str]:
    out = {}
    for ln in open(sym):
        m = re.match(r"([a-z]\w*)\s+EQU\s+0?([0-9A-F]+)H", ln)
        if m:
            out.setdefault(int(m[2], 16), m[1])
    return out


def selftest() -> int:
    rom = bytearray(0x8000)
    rom[0x2000:0x2004] = b"\xcd\x00\x21\xc9"            # call $2100 / ret
    rom[0x2100:0x2103] = b"\xc3\x00\x50"                # jp $5000
    rom[0x2200:0x2204] = b"\xf7\x00\x00\x50"            # CALLF 0,$5000
    ok = (len(reach(bytes(rom), 0x2000)) == 1 and not reach(bytes(rom), 0x2200) and len(entries()) >= 5)
    print("selftest:", "GREEN" if ok else "RED")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    want, red = entries(), 0
    for rom, sym in ROMS:
        if not os.path.exists(os.path.join(ROOT, rom)):
            print(f"{rom} is missing: `make machines` first")
            return 2
        data, name = open(os.path.join(ROOT, rom), "rb").read(), names(os.path.join(ROOT, sym))
        for e, f in sorted(want.items()):
            for way in reach(data, e):
                path = list(dict.fromkeys(name[max(n for n in name if n <= a)] for a in way))
                if e in GAMES and path[0] in NOT_TAKEN:
                    continue
                red += 1
                print(f"RED  {rom}: ${e:04X} ({f}) reaches page 1: " + " < ".join(path[:8]))
    print(f"check_diskrom_reach: {len(want)} entries in {len(ROMS)} ROMs, {red} way(s) into page 1")
    return 1 if red else 0


if __name__ == "__main__":
    raise SystemExit(main())
