#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2ram -- the RAM disk (68h), sector buffers (69h) and drive assignment (6Ah).

    python3 probes/dos2/dos2ram.py [--record | --rom build/dos2.rom] [--machine NAME] [SET...]       --record: what 2.20 does on the NMS 8250

A set whose name starts with "big" has 512 KB more in a second memory mapper.
CLEAN-ROOM: registers and results of published calls. Sectors of the RAM disk are read with 2Fh; of its boot sector only the fields up to 2Fh are shown.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d2  # noqa: E402
import dos2fcb as f  # noqa: E402
S, F, DTA = d2.S, f.F, f.DTA
f.WHERE = os.path.join(d2.ROOT, "evidence", "dos2k_ramdisk_220.out")
d2.RESULT.update({0x18: "HL", 0x68: "B", 0x69: "B"})
FREE = ("free segments", 0x5B, dict(DE=S("X"), A=0, B=0))


class Set(f.Set):
    def ram(self, n, label=None, **k):
        self(label or {0: "RAMD: destroy", 255: "RAMD: size"}.get(n, f"RAMD: create {n}"), 0x68, B=n, **k)

    def look(self, sector, label, drive=8, at=DTA):
        self("", 0x1A, DE=at)
        self(label, 0x2F, DE=sector, HL=0x0100 | drive - 1, poke=[(DTA, b"\xEE" * 34)], fcb=F(0), data=16)

    def disk(self, drive=8):
        self("DPARM", 0x31, DE=d2.BUF, A=0, HL=drive, show=d2.BUF); self("ALLOC", 0x1B, DE=drive << 8)


def sets():
    out = {}

    def new(name):
        out[name] = Set()
        return out[name]
    for name, sizes in (("ram", (1, 2, 3, 254)), ("big", (4, 5, 8, 9, 16, 17, 31, 32, 254))):
        r = new(name + "-size")
        r.ram(255); r("LOGIN", 0x18)
        for n in sizes:
            r.ram(n); r.ram(255); r.disk(); r.ram(0)
        r.ram(255); r.ram(0)
    r = new("ram-calls")
    r("a search without it", 0x40, DE=S("H:*.*"), IX=d2.F1); r("SELDSK 7", 0x0E, DE=7); r("CURDRV", 0x19); r("GETCD of H:", 0x59, B=8, DE=d2.BUF, show=d2.BUF)
    r.ram(1); r.ram(1, "RAMD: create again"); r("LOGIN", 0x18); r("SELDSK 7", 0x0E, DE=7); r("CURDRV", 0x19); r("a search", 0x40, DE=S("*.*"), B=0x1F, IX=d2.F1, show=d2.F1); r("CHOICE of H:", 0x67, A=0, B=8); r("new boot sector on H:", 0x67, A=0xFF, B=8)
    r.look(0, "sector 0"); r.look(0, "sector 0, 20h on", at=DTA - 0x20); r.look(1, "sector 1"); r.look(2, "sector 2"); r.look(3, "sector 3"); r("", 0x1A, DE=DTA)
    r("CREATE", 0x44, DE=S("X.DAT"), save=1); r("WRITE", 0x49, b=1, DE=0x8000, HL=0x3000, poke=r.put(1, 3000)); r("WRITE", 0x49, b=1, DE=0x8000, HL=0x3000); r("SEEK", 0x4A, b=1, A=0, DE=0, HL=0x1400); r("READ", 0x48, b=1, DE=d2.BUF, HL=40, show=d2.BUF); r("ALLOC", 0x1B, DE=0)
    r("CREATE directory", 0x44, DE=S("SUB"), B=0x10); r("CHDIR", 0x5A, DE=S("SUB")); r("DELETE an open file", 0x4D, DE=S("\\X.DAT")); r("CLOSE", 0x45, b=1); r("DELETE", 0x4D, DE=S("\\X.DAT")); r("ALLOC", 0x1B, DE=0); r("DSKCHK", 0x6E, A=0)
    r("disk reset", 0x0D); r("CURDRV", 0x19); r("SELDSK 7", 0x0E, DE=7); r("GETCD", 0x59, B=0, DE=d2.BUF, show=d2.BUF); r("OPEN a handle", 0x44, DE=S("O.DAT"), save=1); r("WRITE", 0x49, b=1, DE=0x8000, HL=10)
    r.ram(0, "RAMD: destroy, with an open file"); r("CURDRV", 0x19); r("LOGIN", 0x18); r("WRITE", 0x49, b=1, DE=0x8000, HL=10); r("CLOSE", 0x45, b=1); r("a search", 0x40, DE=S("*.*"), IX=d2.F1); r("SELDSK 0", 0x0E, DE=0); r.ram(255); r("sector", 0x2F, DE=0, HL=0x0107)
    r.ram(1); r("GETCD", 0x59, B=8, DE=d2.BUF, show=d2.BUF); r("a search", 0x40, DE=S("H:*.*"), B=0x1F, IX=d2.F1); r("sector too high", 0x2F, DE=100, HL=0x0107); r("sectors over the end", 0x30, DE=30, HL=0x0407); r("OPEN on H:", 0x44, DE=S("H:P.DAT"), save=1); r("WRITE too much", 0x49, b=1, DE=0x8000, HL=0x4000); r("WRITE some", 0x49, b=1, DE=0x8000, HL=0x3000); r("WRITE more", 0x49, b=1, DE=0x8000, HL=0x0C00); r("CLOSE", 0x45, b=1); r("ALLOC", 0x1B, DE=0x0800); r("GETVFY", 0x58)
    r = new("ram-names")
    r.ram(1)
    r("volume name", 0x44, DE=S("H:NAME"), B=8); r("a search for it", 0x40, DE=S("H:"), B=8, IX=d2.F1, show=d2.F1); r("PARSE", 0x5B, DE=S("H:\\A\\B.C"), B=0)
    r("CREATE", 0x44, DE=S("H:DEL.ME"), save=1); r("WRITE", 0x49, b=1, DE=0x8000, HL=2000); r("CLOSE", 0x45, b=1); r("DELETE", 0x4D, DE=S("H:DEL.ME")); r("DPARM", 0x31, DE=d2.BUF, A=0, HL=8, show=d2.BUF); r.look(1, "FAT")
    for i in range(3):
        r("MOVE between drives", 0x4F, DE=S("H:NONE"), HL=S("A:\\")) if not i else r(f"CREATE {i}", 0x44, DE=S(f"H:F{i}"), save=1)
    r = new("buffers")
    for n in (0, 1, 2, 3, 5, 6, 10, 15, 16, 20, 21, 24, 25, 255, 0, 5, 0):
        r(f"BUFFER {n}", 0x69, B=n)
    r("CREATE", 0x44, DE=S("X.DAT"), save=1); r("WRITE", 0x49, b=1, DE=0x8000, HL=700); r("BUFFER 2, one changed", 0x69, B=2); r("CLOSE", 0x45, b=1); r.ram(1); r("BUFFER 255", 0x69, B=255); r.ram(0); r("BUFFER 5", 0x69, B=5)
    r = new("assign")
    ask = lambda d: r(f"what is {chr(64 + d)}:", 0x6A, B=d, DE=0xFF00)
    r.ram(1); r("CREATE on H:", 0x44, DE=S("H:HHH"), save=1); r("CLOSE", 0x45, b=1)
    ask(1); ask(3); ask(8); ask(9); r("ask all", 0x6A, B=0, DE=0xFF00)
    r("C: is A:", 0x6A, B=3, DE=0x0100); ask(3); r("a search on C:", 0x40, DE=S("C:*.*"), IX=d2.F1, show=d2.F1); r("SELDSK 2", 0x0E, DE=2); r("CURDRV", 0x19); r("LOGIN", 0x18); r("a search", 0x40, DE=S("*.*"), IX=d2.F1, show=d2.F1); r("DPARM of C:", 0x31, DE=d2.BUF, A=0, HL=3, show=d2.BUF); r("ALLOC of C:", 0x1B, DE=0x0300); r("PARSE C:", 0x5B, DE=S("C:X"), B=0)
    r("A: is H:", 0x6A, B=1, DE=0x0800); ask(1); r("a search on A:", 0x40, DE=S("A:*.*"), IX=d2.F1, show=d2.F1); r("a search on C:", 0x40, DE=S("C:*.*"), IX=d2.F1, show=d2.F1); r("sector 0 of A:", 0x2F, DE=1, HL=0x0100, fcb=F(0), data=1); r("GETCD of A:", 0x59, B=1, DE=d2.BUF, show=d2.BUF)
    r("H: is A:", 0x6A, B=8, DE=0x0100); r("a search on H:", 0x40, DE=S("H:*.*"), IX=d2.F1, show=d2.F1); r("CREATE on H:", 0x44, DE=S("H:NEW"), save=1); r("CLOSE", 0x45, b=1); r("OPEN C:NEW", 0x43, DE=S("C:NEW"), save=1); r("CLOSE", 0x45, b=1)
    r("CREATE directory H:SUB", 0x44, DE=S("H:SUB"), B=0x10); r("CHDIR H:SUB", 0x5A, DE=S("H:SUB")); r("GETCD of C:", 0x59, B=3, DE=d2.BUF, show=d2.BUF); r("GETCD of H:", 0x59, B=8, DE=d2.BUF, show=d2.BUF); r("WPATH", 0x5E, DE=d2.BUF, show=d2.BUF)
    r("I: is A:", 0x6A, B=9, DE=0x0100); ask(9); r("C: is I:", 0x6A, B=3, DE=0x0900); r("C: is D:, not there", 0x6A, B=3, DE=0x0400); ask(3); r("a search on C:", 0x40, DE=S("C:*.*"), IX=d2.F1)
    r("C: itself", 0x6A, B=3, DE=0); ask(3); r("CURDRV", 0x19); r("a search", 0x40, DE=S("*.*"), IX=d2.F1); r("E: is A:", 0x6A, B=5, DE=0x0100); r.ram(0, "RAMD: destroy, A: is assigned to it"); r("a search on A:", 0x40, DE=S("A:*.*"), IX=d2.F1); r("all themselves", 0x6A, B=0, DE=0); ask(5); ask(1); r("a search on A:", 0x40, DE=S("A:*.*"), IX=d2.F1, show=d2.F1); r("B=0, D=1", 0x6A, B=0, DE=0x0100)
    r = new("assign-error")
    r("C: is A:", 0x6A, B=3, DE=0x0100); r("a search on C:, no disk", 0x40, DE=S("C:*.*"), IX=d2.F1); r("sector on C:, no disk", 0x2F, DE=1, HL=0x0102); r("SELDSK 2", 0x0E, DE=2); r("OPEN with a block", 0x0F, DE=F(0), poke=[(F(0), f.block("A.TXT", 3))], fcb=F(0))
    r = new("big-other")
    r.ram(20); r.disk(); r("CREATE", 0x44, DE=S("H:B"), save=1)
    for i in range(10):
        r("WRITE", 0x49, b=1, DE=0x8000, HL=0x4000)
    r("SEEK", 0x4A, b=1, A=0, DE=2, HL=0x2000); r("READ", 0x48, b=1, DE=d2.BUF, HL=40, show=d2.BUF); r("CLOSE", 0x45, b=1); r.disk(); r.ram(0); r.ram(255)
    return {k: v.rows for k, v in out.items()}


def job(a, name):
    args = ["-machine", a.machine or "Philips_NMS_8250"] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"]) + (["-ext", "ram512k"] if name.startswith("big") else [])
    extra = "after time 16.5 {diska eject}\n" if name == "assign-error" else ""
    return d2.run(args, rom=True, blocks=sets()[name], extra=extra)


f.sets, f.job = sets, job
f.COMMAND = "dos2ram.py"
if __name__ == "__main__":
    sys.exit(f.main())
