#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Gate: the main ROM's interrupt routine runs only code in page 0, the RAM hooks apart, as another slot may be in page 1.

    python3 tools/check_isr_page0.py [--selftest]

An interrupt comes at any moment, also while a disk ROM or a cartridge is in $4000-$7FFF. A `call` or `jp` from there to a BASIC routine
runs whatever that other ROM has at the address, and only now and then, so a run seldom shows it. Here every call, jump and branch is
followed in the built ROM from $0038 on. A jump through a register cannot be followed and is a fault too, except in the inter-slot call
CALSLT: that puts the right ROM in place itself (a Japanese keyboard's KANA key and kana in Latin letters are done by the sub-ROM).
"""
import bisect
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import z80_decode  # noqa: E402

BUILDS = [("MSX1", "build/zerobas-main-eu"), ("MSX2", "build/msx2/main"), ("MSX2+", "build/msx2+/main"), ("turbo R", "build/msxtr/main")]
# what the walk has to pass, or it has lost its way: the traps, the background music, the keyboard
PASSED = ("keyint", "trap_event", "trap_pend", "music", "key_in")


def symbols(path):
    out = {}
    for ln in open(os.path.join(ROOT, path), encoding="latin1"):
        m = re.match(r"(\w+):?\s+equ\s+0?([0-9A-Fa-f]+)H?", ln, re.I)
        if m:
            out[m[1]] = int(m[2], 16)
    return out


def walk(rom, start=0x38):
    """{address: the one before it}, [(from, target)] outside page 0, [addresses of jumps through a register]."""
    seen, bad, through, todo = {}, [], [], [(start, start)]
    while todo:
        a, src = todo.pop()
        while a not in seen:
            if a >= 0x4000:
                if a < 0xC000:      # above: RAM, the hooks
                    bad.append((src, a))
                break
            seen[a] = src
            i = z80_decode.decode(lambda x: rom[x] if x < len(rom) else None, a)
            if i.target is not None:
                todo.append((i.target, a))
            if not i.falls_through:
                if i.target is None and i.kind != "ret":
                    through.append(a)
                break
            src, a = a, a + i.length
    return seen, bad, through


def check(name, rom, sym):
    at = sorted((v, k) for k, v in sym.items())

    def near(a):
        v, k = at[bisect.bisect_right(at, (a, "~")) - 1]
        return f"{k}+{a - v}" if a != v else k

    seen, bad, through = walk(rom)
    out = [f"{name}: {near(a)} (${a:04X}) goes to {near(b)} (${b:04X}), which is not in page 0" for a, b in bad]
    out += [f"{name}: {near(a)} (${a:04X}) jumps through a register: the check cannot follow it" for a in through
            if not near(a).startswith("calslt+")]
    out += [f"{name}: the walk never came to {k}" for k in PASSED if sym.get(k) not in seen]
    return out, len(seen)


def main(names):
    bad = []
    for name, base in BUILDS:
        if not os.path.exists(os.path.join(ROOT, base + ".rom")):
            bad.append(f"{name}: no {base}.rom; run `make machines`")
            continue
        with open(os.path.join(ROOT, base + ".rom"), "rb") as f:
            rom = f.read()
        sym = symbols(base + ".sym")
        if names == ["--selftest"]:     # the fault this is for: trap_pend ends in a jump into page 1
            a = sym["trap_pend"]
            rom = rom[:a] + bytes([0xC3, 0x00, 0x50]) + rom[a + 3:]
            if not any("$5000" in x for x in check(name, rom, sym)[0]):
                bad.append(f"{name}: a jump to $5000 in trap_pend was not seen")
            continue
        out, n = check(name, rom, sym)
        bad += out
        print(f"{name}: {n} instructions from $0038 on, {len(out)} faults")
    for x in bad:
        print("🔴", x)
    print("isr-page0-check:", "RED" if bad else "GREEN")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
