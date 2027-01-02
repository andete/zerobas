# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test: CLOAD and the disk LOAD read a program whatever text base it was SAVEd from.

A tokenised file's link words are absolute addresses on the SAVING machine. The CF-3300 LOADs a program SAVEd with TXTTAB at
$C001 and lists it (evidence/txttab_saveload.out@a5bdd1314). Neither loader looks at the links: CLOAD stores bytes until ten zeros in a row
have come and then links the lines anew, passing over the zeros inside a constant (`256` is $1C $00 $01); the disk LOAD copies the
file and asks BASIC to relink.

Rows, on images SAVEd from $8001 and from $C001:
  * CLOAD (basic/tape.asm, from cld_store to cld_end), TAPIN served by the test: the program, its links, VARTAB, and how many bytes
    were taken from the tape;
  * CLOAD of a program that ends in a double-precision 0, whose own zeros end the reading early;
  * the disk LOAD (disk/kernel-hooks.asm ms_binl after msn_open), on test_hk_dpbload's FAT12 model: the image lands byte for byte
    at TXTTAB, with VARTAB at its end.
"""

import os
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402
import test_hk_dpbload as D  # noqa: E402  (the FAT12 model and the disk build)

MAIN_ROM, MAIN_SYM = tp("zb_loadbase_main.rom"), tp("zb_loadbase_main.sym")
TXTBASE = 0x8001
TAPIN = 0x00E4

# (line number, body without its $00) -- line 1 carries constants holding $00
LINES = [
    (10, b"A%\xef\x1c\x00\x01:B%\xef\x0c\x00\x01:\x89\x0e\x1e\x00:X\xef\x1f\x41\x00\x00\x00\x00\x00\x00\x00"
         b":Y\xef\x1d\x41\x00\x00\x00:Z\xef\x0f\x00"),
    (20, b'\x91 "BB"'),
    (30, b"\x91 \x1c\x00\x01"),
]


LAST0 = [(10, b"A\xef\x1f" + b"\x00" * 8)]          # 10 A=0#


def image(base, lines=LINES):
    """The tokenised SAVE image after the $FF marker: lines linked as on a machine
    whose text starts at `base`, then the $0000 end link."""
    out, addr = bytearray(), base
    for num, body in lines:
        rec = num.to_bytes(2, "little") + body + b"\x00"
        nxt = addr + 2 + len(rec)
        out += nxt.to_bytes(2, "little") + rec
        addr = nxt
    return bytes(out) + b"\x00\x00"


def build():
    assemble_main(MAIN_ROM, MAIN_SYM)
    D.build()


def feeder(m, data):
    q = list(data)
    used = []

    def tapin(mach):
        if q:
            mach.cpu.a = q.pop(0)
            used.append(1)
            mach.cpu.f &= ~1
        else:
            mach.cpu.f |= 1
    m.trap(TAPIN, tapin)
    return used


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def guarded(fn, label):
        """A loader that runs away (a wrong length walks into the error funnel)
        is a FAIL row, not a crash that hides the rows after it."""
        try:
            fn()
            return True
        except Exception as e:      # StackLost / runaway
            check(False, f"{label}: the loader ran away ({type(e).__name__})")
            return False

    TXTTAB_CELL = 0xF676
    for base, at in ((TXTBASE, TXTBASE), (0xC001, TXTBASE), (0x9000, TXTBASE),
                     (TXTBASE, 0xC001)):
        tag = f"SAVEd from ${base:04X}" + (f", TXTTAB moved to ${at:04X}" if at != TXTBASE else "")

        for lines, what in ((LINES, "three lines"), (LAST0, "a double 0 last")):
            m = Machine(MAIN_ROM, MAIN_SYM, rom_base=MAIN_BASE)
            s = m.sym
            m.trap("cld_end", lambda mach: None)
            m.poke_w(TXTTAB_CELL, at)           # as the cold start (or a POKE) left it
            m.poke(at, b"\x55" * 100)
            used = feeder(m, image(base, lines) + b"\x00" * 7 + b"\x99" * 4)
            if guarded(lambda: m.call("cld_store"), f"CLOAD {what}, {tag}"):
                end = m.mem[s["VARTAB"]] | m.mem[s["VARTAB"] + 1] << 8
                want = image(at, lines)
                check(bytes(m.mem[at:end]) == want,
                      f"CLOAD {what}, {tag}: {end - at} B at ${at:04X} (want {len(want)}, linked there)")
                check(len(used) <= len(image(base, lines)) + 7, f"CLOAD {what}, {tag}: {len(used)} B taken from the tape")

        # --- disk LOAD: ms_binl copies the image where TXTTAB points ---------
        # The sectors land as saved, links and end link included; relinking is BASIC's, asked for
        # through $4253 from TXTTAB as the NMS 1200's LOAD does (modelled as a record).
        d = D.Disk()
        d.add_file("P.BAS", b"\xff" + image(base))
        dm = D.machine(d)
        dm.poke_w(TXTTAB_CELL, at)
        if guarded(lambda: D.load(dm, "P.BAS"), f"disk LOAD {tag}"):
            end = D.word(dm, "VARTAB")
            check(dm.out.get("end") == "stmt" and bytes(dm.mem[at:end]) == image(base),
                  f"disk LOAD {tag}: exit {dm.out.get('end')}, {end - at} B at ${at:04X}, "
                  f"VARTAB at their end (want {len(image(base))} B, the same bytes)")
            check(dm.relinked == [at],
                  f"disk LOAD {tag}: relink asked from {[hex(x) for x in dm.relinked]} (want [${at:04X}])")

    # --- NEW keeps a moved TXTTAB ------------------------------
    m = Machine(MAIN_ROM, MAIN_SYM, rom_base=MAIN_BASE)
    s = m.sym
    m.poke_w(TXTTAB_CELL, 0xC001)
    m.poke(0xC001, b"\x55\x55")
    m.call("new_prog_quiet")
    prgend = (m.mem[s["VARTAB"]] | m.mem[s["VARTAB"] + 1] << 8) - 2
    tt = m.mem[TXTTAB_CELL] | m.mem[TXTTAB_CELL + 1] << 8
    check(tt == 0xC001 and prgend == 0xC001 and m.peek(0xC001, 2) == b"\x00\x00",
          f"NEW with TXTTAB $C001: TXTTAB ${tt:04X}, VARTAB ${prgend:04X}, end link "
          f"{m.peek(0xC001, 2).hex()} (want $C001, $C001, 0000 -- the CF-3300 keeps it)")
    return fails


if __name__ == "__main__":
    f = run()
    print(f"{'OK' if not f else 'FAILED'}: {f} failure(s)")
    sys.exit(1 if f else 0)
