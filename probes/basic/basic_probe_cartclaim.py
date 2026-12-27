#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""cartclaim-acceptance: a cartridge's own RAM stays its own once BASIC runs.

A cartridge reserves RAM in its INIT in one of two published ways: it lowers HIMEM ($FC4A), or it raises BOTTOM ($FC48; MSX2
Technical Handbook ch. 5 §7). Our own test cartridge does the one (16 bytes), the other (64 bytes, with a pattern written in
them), both, or neither; and two exact amounts that put a file buffer on the start-up's old stack. A program is then typed and RUN; it prints HIMEM, BOTTOM, TXTTAB, the byte before the program, MEMSIZ,
and the sum of the 16 bytes at $8000 (the pattern, or the program itself). zerobas without a disk
ROM is compared with the VG-8020, zerobas with one with the CF-3300.

`CLEAR 200` comes first, because of one difference kept on purpose: with HIMEM lowered and no disk ROM, the VG-8020 lays out
MEMSIZ and STKTOP under the old HIMEM until the next `CLEAR n` or `MAXFILES`, so its file buffers overlap the cartridge's RAM.
zerobas lays them out under the new HIMEM at once.

CLEAN-ROOM: typed BASIC in, the screen out; the bytes summed are the cartridge's pattern or the typed program. Exit 0 when
every row agrees, 1 otherwise, 2 without a reading.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ.setdefault("ZEROBAS_REFCACHE", "refs")   # zerobas is measured, never replayed
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

# what is claimed: bytes under HIMEM, and BOTTOM or not
MODES = (("nothing", 0, 0), ("HIMEM", 16, 0), ("BOTTOM", 0, 1), ("both", 16, 1))
# With 209 and 474 bytes the first byte of a file buffer comes where the start-up had a return address on its stack. The CF-3300
# starts again and again then; the VG-8020 starts, and so do our machines. Our disk ROM leaves 474 bytes alone, as the CF-3300's does.
EXACT = (("209 bytes", 209, 0), ("474 bytes", 474, 0))
PAIRS = (("no disk ROM", "Philips_VG_8020", "zerobas_MSX1_EU", MODES + EXACT), ("disk ROM", "National_CF-3300", "zerobas_MSX1_EU_DISK", MODES),
         ("a disk ROM that declines", "Philips_VG_8020", "zerobas_MSX1_EU_DISK", EXACT[1:]))
CART = """
HIMEM   equ $FC4A
BOTTOM  equ $FC48
        org $4000
        db "AB"
        dw init, 0, 0, 0
        ds 6, 0
init:   ld hl, (HIMEM)          ; moved already: this INIT ran before (the cartridge is mirrored)
        ld de, (BOTTOM)
        ld a, h
        cp $F3
        ret nz
        ld a, l
        cp $80
        ret nz
        ld a, e
        or a
        ret nz
        ld hl, $F380 - {top}
        ld (HIMEM), hl
        ld a, {bot}
        or a
        ret z
        ld hl, 64
        add hl, de
        ld (BOTTOM), hl
        ld b, 16
        ld a, $A5
sign:   ld (de), a
        inc de
        cpl
        djnz sign
        ret
"""
PROG = ["10 S=0:FORI=0TO15:S=S+PEEK(&H8000+I):NEXT",
        "20 DEFFNW$(A)=HEX$(PEEK(A)+256*PEEK(A+1))",
        '30 T=PEEK(&HF676)+256*PEEK(&HF677)',
        '40 PRINT"[";FNW$(&HFC4A);" ";FNW$(&HFC48);" ";FNW$(&HF676);PEEK(T-1);FNW$(&HF672);" ";S;"]"']
NAMES = ("HIMEM", "BOTTOM", "TXTTAB", "byte before", "MEMSIZ", "sum at $8000")


def cart(top, bot):
    asm, rom = probe_tmp.tmp(f"cartclaim{top}_{bot}.asm"), probe_tmp.tmp(f"cartclaim{top}_{bot}.rom")
    with open(asm, "w") as f:
        f.write(CART.format(top=top, bot=bot))
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", asm, rom], check=True, stdout=subprocess.DEVNULL)
    with open(rom, "rb") as f:
        b = f.read()
    with open(rom, "wb") as f:
        f.write(b.ljust(0x4000, b"\xFF"))
    return rom


def reading(machine, top, bot):
    raw = omsx_repl.run_cases(machine, [("direct", ["NEW", "CLEAR 200", *PROG, "SCREEN 0", "RUN"])], batch=False, cart=cart(top, bot),
                              boot=14.0, reset=("", "SCREEN 0"), step=3.0)[0]
    m = re.findall(r"\[([0-9A-F ]+)\]", (raw or "").replace("\n", ""))
    return m[-1].split() if m and len(m[-1].split()) == len(NAMES) else None


def main():
    worst = 0
    for what, ref, zb, modes in PAIRS:
        for name, *claim in modes:
            r, z = reading(ref, *claim), reading(zb, *claim)
            if r is None or z is None:
                print(f"NO READING {what}, claims {name}: {ref} {r}, {zb} {z}")
                worst = 2
                continue
            ok = r == z
            print(f"{'ok  ' if ok else 'FAIL'} {what}, claims {name}: " + ", ".join(f"{n} {v}" for n, v in zip(NAMES, r)))
            for n, a, b in zip(NAMES, r, z):
                if a != b:
                    print(f"       {n}: {ref} {a}, zerobas {b}")
            worst = max(worst, 0 if ok else 1)
    print(f"cartclaim: {('PASS', 'FAIL', 'INSTRUMENT FAULT')[worst]}")
    return worst


if __name__ == "__main__":
    sys.exit(main())
