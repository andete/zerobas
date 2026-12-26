#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Builds the DOS 2 ROM (64 KB, 4 banks) from disk2/: python3 disk2/build.py build/dos2.rom

resident.asm first; the addresses in it go to rom.asm and kernel.asm as resident.inc, its code to rom.asm as resident.bin. PASMO and PASMOFLAGS come from
the environment, as in the Makefile. Refuses a part that is too large for its place.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANK = 0x4000


def assemble(name, out):
    binary, sym = (os.path.join(out, name + x) for x in (".bin", ".sym"))
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), *os.environ.get("PASMOFLAGS", "").split(), "-I", out, "-I", HERE, "--bin",
                        os.path.join(HERE, name + ".asm"), binary, sym], capture_output=True, text=True)
    if p.returncode or "rror" in p.stdout + p.stderr:
        sys.exit(f"disk2/{name}.asm: {p.stdout}{p.stderr}")
    syms = {m[1]: int(m[2], 16) for m in re.finditer(r"^(\S+)\s+EQU\s+0?([0-9A-F]+)H", open(sym).read(), re.M)}
    return open(binary, "rb").read(), syms


def main():
    rom = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "build", "dos2.rom")
    out = os.path.splitext(rom)[0]
    os.makedirs(out, exist_ok=True)
    resident, syms = assemble("resident", out)
    shared = set(re.findall(r"^(\w+)\s+equ", open(os.path.join(HERE, "equates.inc")).read(), re.M))
    with open(os.path.join(out, "resident.inc"), "w") as f:
        f.writelines(f"{n} equ {v:05X}h\n" for n, v in sorted(syms.items()) if n not in shared)
    kernel, ksyms = assemble("kernel", out)
    bank0, _ = assemble("rom", out)
    room = {"page 3 part": (syms["resend"], syms["VARTOP"] - 16 * 8), "kernel": (len(kernel), BANK - 16), "bank 0": (len(bank0), BANK - 16)}
    for what, (used, limit) in room.items():
        if used > limit:
            sys.exit(f"disk2: the {what} is {used - limit} bytes too large")
    banks = [bank0, kernel, b"", b""]
    open(rom, "wb").write(b"".join(b.ljust(BANK, b"\xff") for b in banks))
    print(f"{rom}: bank 0 {len(bank0)} bytes, kernel {len(kernel)}, page 3 {len(resident)} ({limit_left(room)} left there)")


def limit_left(room):
    used, limit = room["page 3 part"]
    return limit - used


if __name__ == "__main__":
    main()
