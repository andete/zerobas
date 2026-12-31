#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Builds the DOS 2 ROM (64 KB, 4 banks) from disk2/: python3 disk2/build.py [--kernel 231] build/dos2.rom

Without --kernel it is the cartridge's, which does as kernel 2.20; 231 is the turbo R's, which does as the FS-A1GT's 2.31 (KERNEL in the sources).

resident.asm first; the addresses in it go to rom.asm and kernel.asm as resident.inc, its code to rom.asm as resident.bin. Both it and the kernel are
assembled twice, with the page-3 part at two places, which shows where they hold an address that the start must adjust. PASMO and PASMOFLAGS come from
the environment, as in the Makefile. Refuses a part that is too large for its place.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANK = 0x4000
STEP = 0x101        # changes both bytes of a word
KERNEL = "220"


def assemble(name, out, shift=0):
    d = os.path.join(out, f"shift{shift}")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "shift.inc"), "w").write(f"SHIFT equ {shift}\n")
    open(os.path.join(d, "version.inc"), "w").write(f"KERNEL equ 0{KERNEL}h\n")
    binary, sym = (os.path.join(d, name + x) for x in (".bin", ".sym"))
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), *os.environ.get("PASMOFLAGS", "").split(), "-I", d, "-I", HERE, "--bin",
                        os.path.join(HERE, name + ".asm"), binary, sym], capture_output=True, text=True)
    if p.returncode or "rror" in p.stdout + p.stderr:
        sys.exit(f"disk2/{name}.asm: {p.stdout}{p.stderr}")
    syms = {m[1]: int(m[2], 16) for m in re.finditer(r"^(\S+)\s+EQU\s+0?([0-9A-F]+)H", open(sym).read(), re.M)}
    return open(binary, "rb").read(), syms


def movable(name, out):
    """The part assembled at its nominal place, its symbols, and the list of the words that hold a page-3 address (rom.asm, reloc)."""
    code, syms = assemble(name, out)
    if name in ("resident", "slots"):
        shared = set(re.findall(r"^(\w+)\s+equ", open(os.path.join(HERE, "equates.inc")).read(), re.M)) | {"SHIFT", "KERNEL"}
        if name == "slots":
            shared |= set(re.findall(r"^(\w+) equ", open(os.path.join(out, "shift0", "resident.inc")).read(), re.M))
        for s in (0, STEP):
            _, y = assemble(name, out, s)
            open(os.path.join(out, f"shift{s}", name + ".inc"), "w").writelines(f"{n} equ {v:05X}h\n" for n, v in sorted(y.items()) if n not in shared)
    moved, _ = assemble(name, out, STEP)
    if len(code) != len(moved):
        sys.exit(f"disk2/{name}.asm: its length depends on its place")
    words, i = [], 0
    while i < len(code):
        if code[i] == moved[i]:
            i += 1
            continue
        a, b = (int.from_bytes(x[i:i + 2], "little") for x in (code, moved))
        if (a - b) & 0xFFFF != STEP:
            sys.exit(f"disk2/{name}.asm: the byte at {i:04X}h depends on the page-3 place, and is no address")
        words.append(i)
        i += 2
    rel, at = bytearray(), 0
    for w in words:
        while w - at > 254:
            rel.append(255)
            at += 254
        if w == at and rel:
            sys.exit(f"disk2/{name}.asm: the relocation list cannot hold a distance of 254")
        rel.append(w - at)
        at = w
    if words and words[0] == 0:
        sys.exit(f"disk2/{name}.asm: an address in its first word")
    open(os.path.join(out, "shift0", name + ".rel"), "wb").write(bytes(rel) + b"\0")
    return code, syms


def main():
    global KERNEL
    args = sys.argv[1:]
    if args[:1] == ["--kernel"]:
        KERNEL = args[1]
        args = args[2:]
    if KERNEL not in ("220", "231"):
        sys.exit("disk2/build.py: --kernel is 220 or 231")
    rom = args[0] if args else os.path.join(HERE, "..", "build", "dos2.rom")
    out = os.path.splitext(rom)[0]
    resident, syms = movable("resident", out)
    slots, sl = movable("slots", out)
    kernel, _ = movable("kernel", out)
    bank0, names = assemble("rom", out)
    HEAD = names["tail"] - BANK
    basic, _ = assemble("basic", out)
    dos1, _ = assemble("dos1sys", out)
    if basic[:HEAD] != bank0[:HEAD] or dos1[:HEAD] != bank0[:HEAD] or (bank0[HEAD], basic[HEAD], dos1[HEAD]) != (0, 2, 3):
        sys.exit("disk2/common.asm: not the same in banks 0, 2 and 3")
    room = {"page 3 part": (syms["reslast"], syms["VARTOP"] - 8), "slot routines": (sl["slend"], syms["BOUNCE"]), "kernel": (len(kernel), BANK - 16), "bank 0": (len(bank0), BANK - 16),
            "Disk BASIC": (len(basic), BANK - 16), "MSX-DOS 1 entries": (len(dos1), BANK - 16)}
    for what, (used, limit) in room.items():
        if used > limit:
            sys.exit(f"disk2: the {what} is {used - limit} bytes too large")
    banks = [bank0, kernel, basic, dos1]
    open(rom, "wb").write(b"".join(b.ljust(BANK, b"\xff") for b in banks))
    print(f"{rom}: bank 0 {len(bank0)} bytes, kernel {len(kernel)}, Disk BASIC {len(basic)}, page 3 {syms['reslast'] - syms['RESIDENT']} ({limit_left(room)} left there)")


def limit_left(room):
    used, limit = room["page 3 part"]
    return limit - used


if __name__ == "__main__":
    main()
