#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2fcb.py -- the calls with file control blocks (0Fh-17h, 21h-24h, 26h-28h) at $F37D, on kernel 2.20 or on ours.

    python3 probes/dos2/dos2fcb.py --record [SET ...]            2.20 on the NMS 8250, to evidence/dos2k_fcb_220.out
    python3 probes/dos2/dos2fcb.py [SET ...]                     2.20 again, against that record
    python3 probes/dos2/dos2fcb.py --rom build/dos2.rom [--machine NAME] [SET ...]     our kernel against it

The rows run as those of dos2calls.py do. The blocks and the data lie in page 2, in BASIC's free memory; the probe fills them in before a row and
reads them after it. CLEAN-ROOM: our own memory only. Bytes 18h-1Fh of a block are "internal" by the specification: on 2.20 they are not
read, so they are in no record.
"""
import argparse
import concurrent.futures
import difflib
import os
import re
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dos2calls as d2  # noqa: E402
S = d2.S
WHERE = os.path.join(d2.ROOT, "evidence", "dos2k_fcb_220.out")
COMMAND = "dos2fcb.py"
DTA = 0x9400
d2.RESULT.update({fn: "L" for fn in (0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x21, 0x22, 0x23, 0x24, 0x26, 0x28)})
d2.RESULT[0x27] = "L HL"
d2.NO_ERROR_IN_A += (0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x21, 0x22, 0x23, 0x24, 0x26, 0x27, 0x28)
d2.NO_A += (0x24,)


BLOCKS = 0x9000         # at $F37A in page 3: MSXDOS2.SYS puts a program's block there itself


def F(n):
    return BLOCKS + 64 * n


def block(name, drive=0, ext="", fill=0):
    """a block of 37 bytes for NAME, 8.3 or 11 characters as they are"""
    if "." in name and len(name) < 13 and name.strip(".") and len(name) != 11:
        name, ext = name.split(".")
    n = name.encode("latin-1") if len(name) == 11 else name.encode("latin-1").ljust(8) + ext.encode("latin-1").ljust(3)
    return bytes([drive]) + n + bytes([fill]) * 25


class Set:
    def __init__(self):
        self.rows = [("SDATE 1990-01-02", 0x2B, dict(HL=1990, DE=0x0102)), ("STIME 03:04:00", 0x2D, dict(HL=0x0304)), ("SETDTA", 0x1A, dict(DE=DTA))]

    def __call__(self, label, fn, **k):
        self.rows.append((label, fn, k))

    def f(self, label, fn, n=0, poke=(), data=0, HL=0, **k):
        """a call with block N. POKE: {place in the block: bytes}; DATA: so many bytes at the transfer address are looked at"""
        p = [(F(n) + at, v) for at, v in dict(poke).items()]
        if data:
            p.append((DTA, b"\xEE" * (data + 16)))
        self(label, fn, DE=F(n), HL=HL, poke=p, fcb=F(n), data=data, **k)

    def open(self, name, n=0, fn=0x0F, label=None, drive=0, fill=0, **k):
        self.f(label or f"{'OPEN' if fn == 0x0F else 'CREATE'} {name!r}", fn, n, {0: block(name, drive, fill=fill)}, **k)

    def put(self, value, size):
        """the transfer area gets SIZE bytes that tell where they are"""
        return [(DTA, bytes((value + i * 7 + (i >> 8)) & 255 for i in range(size)))]

    def write(self, label, fn, n=0, size=128, value=1, poke=(), HL=0, **k):
        self(label, fn, DE=F(n), HL=HL, poke=[(F(n) + at, v) for at, v in dict(poke).items()] + self.put(value, size), fcb=F(n), **k)


def file(r, name, size, attr=0):
    """a file made through a handle"""
    r(f"make {name}, {size}", 0x44, DE=S(name), save=3, B=attr)
    left = size
    while left:
        r("WRITE", 0x49, b=3, DE=0xC000, HL=min(left, 0x1800))
        left -= min(left, 0x1800)
    r("CLOSE", 0x45, b=3)


CR, RR, EX, RS = 0x20, 0x21, 0x0C, 0x0E


def sets():
    out = {}

    def new(name):
        out[name] = Set()
        return out[name]
    r = new("open")
    file(r, "A.TXT", 1000); file(r, "AB.TXT", 300); file(r, "HID.TXT", 10, 2); file(r, "SYS.TXT", 10, 4); r("ATTR read only", 0x50, DE=S("AB.TXT"), A=1, HL=1)
    r("CREATE directory", 0x44, DE=S("SUB"), B=0x10); file(r, "SUB\\IN.TXT", 77); r("volume name", 0x44, DE=S("VOL"), B=8)
    r("volume name", 0x42, DE=S("VOLNAME"), B=8, IX=d2.F1)
    for name in ("A.TXT", "a.txt", "NOPE.TXT", "SUB", "HID.TXT", "SYS.TXT", "AB.TXT", "A?.TXT", "????????TXT", "Q???????TXT", "VOLNAME", "IN.TXT", "           ", "A X     TXT", "A/B     TXT", ".          ", "..         ", "NUL", "CON", "NUL     TXT", "PRN", "AUX", "LST"):
        r.open(name)
    r.open("A.TXT", fill=0xEE, label="OPEN A.TXT, block filled with EE"); r.open("NUL", fill=0xEE, label="OPEN NUL, block filled with EE")
    for d in (1, 3, 8, 9, 0x41, 0xFF):
        r.open("A.TXT", drive=d, label=f"OPEN A.TXT on drive {d}")
    for ex in (1, 2, 31, 32, 255):
        r.f(f"OPEN A.TXT, extent {ex}", 0x0F, 0, {0: block("A.TXT"), EX: bytes([ex])})
    r("CHDIR SUB", 0x5A, DE=S("SUB")); r.open("A.TXT"); r.open("IN.TXT"); r.open("."[:1] + " " * 10, label="OPEN '.'"); r("CHDIR \\", 0x5A, DE=S("\\"))
    r.f("CLOSE A.TXT, not opened", 0x10, 0, {0: block("A.TXT")}); r.f("CLOSE a missing file", 0x10, 0, {0: block("NOPE.TXT")}); r.open("A.TXT"); r.f("CLOSE", 0x10); r.f("CLOSE again", 0x10)
    r = new("create")
    file(r, "RO.TXT", 100); r("ATTR read only", 0x50, DE=S("RO.TXT"), A=1, HL=1); file(r, "SYS.TXT", 10, 4); file(r, "HID.TXT", 10, 2); r("CREATE directory", 0x44, DE=S("SUB"), B=0x10); file(r, "OLD.TXT", 3000)
    for name in ("N.TXT", "RO.TXT", "SYS.TXT", "HID.TXT", "SUB", "OLD.TXT", "low.txt", "W?.TXT", "OL?.TXT", "????????TXT", "           ", "A X     TXT", "A/B     TXT", "NUL", "CON", ".          "):
        r.open(name, fn=0x16)
    r.open("E.TXT", fn=0x16, fill=0xEE, label="CREATE E.TXT, block filled with EE")
    r.f("CREATE N.TXT, extent 2", 0x16, 0, {0: block("N.TXT"), EX: b"\2"}); r.f("CREATE M.TXT, extent 1", 0x16, 0, {0: block("M.TXT"), EX: b"\1"})
    r("CREATE through a handle", 0x44, DE=S("H.TXT"), save=1); r.open("H.TXT", fn=0x16, label="CREATE H.TXT, open through a handle"); r.open("H.TXT", label="OPEN H.TXT, open through a handle"); r("CLOSE", 0x45, b=1)
    r.open("N.TXT", fn=0x16, drive=9, label="CREATE on drive I:")
    r = new("seq")
    r.open("S.DAT", fn=0x16)
    for i in range(3):
        r.write(f"WRSEQ {i}", 0x15, value=i * 50)
    r("a search before CLOSE", 0x40, DE=S("S.DAT"), IX=d2.F1, show=d2.F1); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("S.DAT"), IX=d2.F1, show=d2.F1)
    r.write("WRSEQ record 127", 0x15, value=9, poke={CR: b"\x7F"}); r.write("WRSEQ the next", 0x15, value=8); r.write("WRSEQ the next", 0x15, value=7); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("S.DAT"), IX=d2.F1, show=d2.F1)
    r.open("S.DAT"); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ a hole", 0x14, data=128)
    r.f("RDSEQ record 126", 0x14, poke={CR: b"\x7E"}, data=128); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ at the end", 0x14, data=128); r.f("RDSEQ at the end", 0x14, data=128)
    r.f("RDSEQ extent 0, record 128", 0x14, poke={EX: b"\0", CR: b"\x80"}, data=128); r.f("RDSEQ record 200", 0x14, poke={EX: b"\0", CR: b"\xC8"}, data=128); r.f("RDSEQ extent 1", 0x14, poke={EX: b"\1", CR: b"\0"}, data=128)
    file(r, "P.DAT", 200); r.open("P.DAT"); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ a part", 0x14, data=128); r.f("RDSEQ at the end", 0x14, data=128)
    r.write("WRSEQ over the part", 0x15, value=3, poke={CR: b"\1"}); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("P.DAT"), IX=d2.F1, show=d2.F1)
    r.f("RDSEQ with record size 10", 0x14, poke={EX: b"\0\0\x0A\0", CR: b"\0"}, data=128); r.f("RDSEQ again", 0x14, data=128)
    r.open("SUB", fn=0x16); r("ATTR read only", 0x50, DE=S("P.DAT"), A=1, HL=1); r.open("P.DAT"); r.write("WRSEQ to a read-only file", 0x15)
    for dev in ("NUL", "CON", "PRN"):
        if dev != "CON":
            r.open(dev); r.write(f"WRSEQ to {dev}", 0x15); r.f("CLOSE", 0x10)
    r.open("NUL"); r.f("RDSEQ from NUL", 0x14, data=128); r.f("RDSEQ from NUL", 0x14, data=128)
    r = new("rnd")
    r.open("R.DAT", fn=0x16)
    r.write("WRRND 5", 0x22, value=5, poke={RR: b"\5\0\0"}); r.write("WRRND 5 again", 0x22, value=6); r.write("WRRND 0", 0x22, value=7, poke={RR: b"\0\0\0"}); r.write("WRRND 130", 0x22, value=8, poke={RR: b"\x82\0\0"}); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("R.DAT"), IX=d2.F1, show=d2.F1)
    r.open("R.DAT"); r.f("RDRND 5", 0x21, poke={RR: b"\5\0\0"}, data=128); r.f("RDRND 1", 0x21, poke={RR: b"\1\0\0"}, data=128); r.f("RDRND 130", 0x21, poke={RR: b"\x82\0\0"}, data=128); r.f("RDRND 131", 0x21, poke={RR: b"\x83\0\0"}, data=128); r.f("RDSEQ after it", 0x14, data=128)
    r.f("RDRND 5", 0x21, poke={RR: b"\5\0\0"}, data=128); r.f("RDSEQ gives it again", 0x14, data=128); r.f("RDRND 010000h", 0x21, poke={RR: b"\0\0\1"}, data=128); r.f("RDRND FFFFFFh", 0x21, poke={RR: b"\xFF\xFF\xFF"}, data=128)
    r.f("SETRND", 0x24, poke={EX: b"\1", CR: b"\5"}); r.f("SETRND, extent 40, record 127", 0x24, poke={EX: b"\x28", CR: b"\x7F"}); r.f("SETRND, record 200", 0x24, poke={EX: b"\0", CR: b"\xC8"}); r.f("SETRND, 4th byte EEh", 0x24, poke={EX: b"\0", CR: b"\1", 0x24: b"\xEE"}); r.f("SETRND, record size 1", 0x24, poke={EX: b"\0\0\1\0", CR: b"\1", 0x24: b"\xEE"})
    r.f("FSIZE", 0x23, 1, {0: block("R.DAT")}); r.f("FSIZE of a missing file", 0x23, 1, {0: block("NOPE")}); r.f("FSIZE, wildcard", 0x23, 1, {0: block("R???????DAT")}); r.f("FSIZE, 4th byte EEh, record size 1", 0x23, 1, {0: block("R.DAT"), RS: b"\1\0", RR: b"\xEE\xEE\xEE\xEE"}); r.f("FSIZE of NUL", 0x23, 1, {0: block("NUL")})
    file(r, "O.DAT", 129); r.f("FSIZE of 129 bytes", 0x23, 1, {0: block("O.DAT")}); file(r, "Z.DAT", 0); r.f("FSIZE of 0 bytes", 0x23, 1, {0: block("Z.DAT")})
    r.open("W.DAT", 2, fn=0x16); r.write("WRZER 20", 0x28, 2, value=1, poke={RR: b"\x14\0\0"}); r.f("CLOSE", 0x10, 2); r.f("RDRND 3 of it", 0x21, 2, poke={RR: b"\3\0\0"}, data=128); r.f("RDRND 20", 0x21, 2, poke={RR: b"\x14\0\0"}, data=128)
    r.write("WRZER 2, inside", 0x28, 2, value=2, poke={RR: b"\2\0\0"}); r.f("RDRND 1", 0x21, 2, poke={RR: b"\1\0\0"}, data=128); r.f("CLOSE", 0x10, 2); r("a search", 0x40, DE=S("W.DAT"), IX=d2.F1, show=d2.F1)
    r = new("blk")
    r.open("B.DAT", fn=0x16); r.write("WRBLK 10 of 100", 0x26, size=1000, poke={RS: b"\x64\0", RR: b"\0\0\0\0"}, HL=10); r.write("WRBLK 5 more", 0x26, size=500, value=77, HL=5); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("B.DAT"), IX=d2.F1, show=d2.F1)
    r.open("B.DAT"); r.f("RDBLK 3 of 100", 0x27, poke={RS: b"\x64\0", RR: b"\0\0\0\0"}, HL=3, data=300); r.f("RDBLK 20", 0x27, HL=20, data=2000); r.f("RDBLK at the end", 0x27, HL=1, data=100)
    r.f("RDBLK 1 of 1000 from 1", 0x27, poke={RS: b"\xE8\3", RR: b"\1\0\0\0"}, HL=1, data=1000); r.f("RDBLK 2 of 1000 from 0", 0x27, poke={RS: b"\xE8\3", RR: b"\0\0\0\0"}, HL=2, data=2000); r.f("RDBLK 1500 of 1", 0x27, poke={RS: b"\1\0", RR: b"\0\0\0\0"}, HL=1500, data=1500); r.f("RDBLK 1 of 1", 0x27, HL=1, data=1)
    r.f("RDBLK 5000 of 1", 0x27, poke={RR: b"\0\0\0\0"}, HL=5000, data=5000); r.f("RDBLK 0", 0x27, poke={RR: b"\0\0\0\0"}, HL=0, data=16); r.f("RDBLK, record size 0", 0x27, poke={RS: b"\0\0", RR: b"\0\0\0\0"}, HL=3, data=400); r.f("RDBLK, record size 64, 4th byte 0", 0x27, poke={RS: b"\x40\0", RR: b"\1\0\0\0"}, HL=2, data=128); r.f("RDBLK, record size 64, 4th byte 1", 0x27, poke={RS: b"\x40\0", RR: b"\1\0\0\1"}, HL=1, data=128)
    r.f("RDBLK, record size 63, 4th byte 1", 0x27, poke={RS: b"\x3F\0", RR: b"\1\0\0\1"}, HL=1, data=128); r.f("RDBLK, 40000 of 100", 0x27, poke={RS: b"\x64\0", RR: b"\0\0\0\0"}, HL=40000); r.f("RDSEQ after RDBLK", 0x14, poke={RS: b"\x64\0", EX: b"\0", CR: b"\0"}, data=128)
    r.write("WRBLK 0, shorter", 0x26, poke={RS: b"\x64\0", RR: b"\3\0\0\0"}, HL=0); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("B.DAT"), IX=d2.F1, show=d2.F1); r.write("WRBLK 0, longer", 0x26, poke={RR: b"\x32\0\0\0"}, HL=0); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("B.DAT"), IX=d2.F1, show=d2.F1)
    r.write("WRBLK 0, to nothing", 0x26, poke={RR: b"\0\0\0\0"}, HL=0); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("B.DAT"), IX=d2.F1, show=d2.F1); r.write("WRBLK past the end", 0x26, poke={RR: b"\7\0\0\0"}, HL=1, size=100); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("B.DAT"), IX=d2.F1, show=d2.F1); r.f("RDBLK the hole", 0x27, poke={RR: b"\0\0\0\0"}, HL=8, data=800)
    r.open("NUL"); r.write("WRBLK to NUL", 0x26, poke={RS: b"\x0A\0"}, HL=3); r.f("RDBLK from NUL", 0x27, poke={RS: b"\x0A\0"}, HL=3, data=30); r.open("PRN"); r.write("WRBLK to PRN", 0x26, poke={RS: b"\1\0"}, HL=3)
    r = new("full")                         # no room left
    for i in range(44):
        r("BIG" if i else "make BIG", *((0x49,) if i else (0x44,)), **(dict(b=3, DE=0x8000, HL=0x4000) if i else dict(DE=S("BIG"), save=3)))
    r("CLOSE", 0x45, b=3); r("ALLOC", 0x1B, DE=1); r.open("F.DAT", fn=0x16); r.write("WRBLK 40000 of 1", 0x26, poke={RS: b"\1\0", RR: b"\0\0\0\0"}, HL=40000); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("F.DAT"), IX=d2.F1, show=d2.F1)
    r.write("WRBLK 0, too long", 0x26, poke={RR: b"\0\0\x0B\0"}, HL=0); r.write("WRRND 5000", 0x22, poke={RR: b"\x88\x13\0"}); r.write("WRZER 5000", 0x28, poke={RR: b"\x88\x13\0"}); r.write("WRSEQ, extent 40", 0x15, poke={EX: b"\x28", CR: b"\0"}); r("ALLOC", 0x1B, DE=1)
    r = new("search")
    for n in ("A.TXT", "B.TXT", "C.DOC"):
        file(r, n, 5 + ord(n[0]))
    file(r, "HID.TXT", 10, 2); file(r, "SYS.TXT", 10, 4); r("CREATE directory", 0x44, DE=S("SUB"), B=0x10); r("volume name", 0x42, DE=S("VOLNAME"), B=8, IX=d2.F1); file(r, "SUB\\IN.TXT", 77)
    r.f("SFIRST *.*", 0x11, 0, {0: block("???????????")}, data=40)
    for i in range(8):
        r.f("SNEXT", 0x12, data=40)
    r.f("SFIRST *.TXT, extent 5", 0x11, 0, {0: block("????????TXT", fill=5)}, data=40); r.f("SNEXT", 0x12, data=40); r.f("SNEXT with another block", 0x12, 1, {0: block("C.DOC")}, data=40); r.f("SNEXT with the first", 0x12, data=40)
    r.f("SFIRST a missing name", 0x11, 0, {0: block("Q.Q")}, data=40); r.f("SNEXT after it", 0x12, data=40); r.f("SFIRST C.DOC on drive 1", 0x11, 0, {0: block("C.DOC", 1)}, data=40); r.f("SFIRST lower case", 0x11, 0, {0: block("c.doc")}, data=40); r.f("SFIRST NUL", 0x11, 0, {0: block("NUL")}, data=40); r.f("SNEXT", 0x12, data=40)
    r.f("SFIRST on drive 9", 0x11, 0, {0: block("A.TXT", 9)}, data=40); r.f("SFIRST SUB", 0x11, 0, {0: block("SUB")}, data=40); r.f("SFIRST spaces", 0x11, 0, {0: block("           ")}, data=40); r.f("SFIRST drive ? ", 0x11, 0, {0: block("???????????", 0x3F)}, data=40)
    r.f("SFIRST *.TXT", 0x11, 0, {0: block("????????TXT")}, data=40); r("other calls between: OPEN", 0x43, DE=S("SUB\\IN.TXT"), save=1); r("CLOSE", 0x45, b=1); r.f("SNEXT", 0x12, data=40); r.f("SFIRST *.TXT", 0x11, 0, {0: block("????????TXT")}, data=40); r("FFIRST between", 0x40, DE=S("SUB\\*.*"), IX=d2.F1); r.f("SNEXT", 0x12, data=40)
    r("CHDIR SUB", 0x5A, DE=S("SUB")); r.f("SFIRST *.* in SUB", 0x11, 0, {0: block("???????????")}, data=40); r.f("SNEXT", 0x12, data=40); r.f("SNEXT", 0x12, data=40); r.f("SNEXT", 0x12, data=40); r("CHDIR \\", 0x5A, DE=S("\\"))
    r = new("names")                        # delete and rename. The directory comes first: right after one is made, FREN on 2.20 leaves a file empty
    r("CREATE directory", 0x44, DE=S("SUB"), B=0x10)
    for n in ("A.TXT", "B.TXT", "C.TXT", "A.DOC", "X1.DAT", "X2.DAT"):
        file(r, n, 5)
    file(r, "HID.TXT", 10, 2); file(r, "RO.TXT", 10); r("ATTR read only", 0x50, DE=S("RO.TXT"), A=1, HL=1)
    def ren(a, b, **k):
        r.f(f"FREN {a} to {b}", 0x17, 0, {0: block(a), 16: block(b, **k)[:12]})
    ren("A.TXT", "N.TXT"); ren("N.TXT", "B.TXT"); ren("NOPE", "M"); ren("X?.DAT", "Y?.DAT"); ren("Y?.DAT", "SAME.DAT"); ren("RO.TXT", "RW.TXT"); ren("HID.TXT", "VIS.TXT"); ren("SUB", "SAB"); ren("B.TXT", "low.txt"); ren("LOW.TXT", "A/B.TXT"); ren("LOW.TXT", "CON"); ren("LOW.TXT", "           "); ren("LOW.TXT", "LOW.TXT"); ren("NUL", "X"); ren("LOW.TXT", "OTH.TXT", drive=3); ren("C.TXT", "????????BAK")
    r("an open file", 0x43, DE=S("C.BAK"), save=1); ren("C.BAK", "D.BAK"); r.f("FDEL an open file", 0x13, 0, {0: block("C.BAK")}); r("CLOSE", 0x45, b=1)
    r.f("FDEL a missing file", 0x13, 0, {0: block("NOPE")}); r.f("FDEL A.DOC", 0x13, 0, {0: block("A.DOC")}); r.f("FDEL RO/RW", 0x13, 0, {0: block("R?.TXT")}); r.f("FDEL SUB", 0x13, 0, {0: block("SUB")}); r.f("FDEL NUL", 0x13, 0, {0: block("NUL")}); r.f("FDEL on drive 9", 0x13, 0, {0: block("A.TXT", 9)}); r.f("FDEL *.*", 0x13, 0, {0: block("???????????")}); r.f("FDEL *.* again", 0x13, 0, {0: block("???????????")})
    r = new("mixed")                        # blocks beside handles, and a file that goes away under its block
    r.open("M.DAT", fn=0x16); r.write("WRSEQ", 0x15); r("OPEN through a handle", 0x43, DE=S("M.DAT"), save=1); r("READ", 0x48, b=1, DE=d2.BUF, HL=10, show=d2.BUF); r.f("CLOSE", 0x10); r("READ", 0x48, b=1, DE=d2.BUF, HL=10, show=d2.BUF); r("CLOSE", 0x45, b=1); r("OPEN again", 0x43, DE=S("M.DAT"), save=1); r("READ", 0x48, b=1, DE=d2.BUF, HL=10, show=d2.BUF)
    r("WRITE 300", 0x49, b=1, DE=0xC000, HL=300); r.f("RDSEQ 2", 0x14, poke={CR: b"\1"}, data=128); r("ENSURE", 0x46, b=1); r.f("RDSEQ 2", 0x14, poke={CR: b"\1"}, data=128); r("CLOSE", 0x45, b=1)
    r.open("M.DAT"); r.open("M.DAT", 1); r.write("WRBLK by the first", 0x26, 0, poke={RS: b"\x80\0", RR: b"\5\0\0\0"}, HL=2, size=256); r.f("RDBLK by the second", 0x27, 1, poke={RS: b"\x80\0", RR: b"\5\0\0\0"}, HL=1, data=128); r.f("CLOSE the second", 0x10, 1); r.f("CLOSE the first", 0x10); r("a search", 0x40, DE=S("M.DAT"), IX=d2.F1, show=d2.F1)
    r.open("M.DAT"); r.f("FDEL it", 0x13, 1, {0: block("M.DAT")}); r.f("RDSEQ after it", 0x14, data=128); r.write("WRSEQ after it", 0x15); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("M.DAT"), IX=d2.F1)
    r("CREATE directory", 0x44, DE=S("SUB"), B=0x10); r("CHDIR SUB", 0x5A, DE=S("SUB")); r.open("I.DAT", fn=0x16); r.write("WRSEQ in SUB", 0x15); r("CHDIR \\", 0x5A, DE=S("\\")); r.write("WRSEQ from the root", 0x15); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("SUB\\I.DAT"), IX=d2.F1, show=d2.F1); r.f("RDSEQ 1", 0x14, poke={CR: b"\1"}, data=128)
    r.f("a block copied to another place: CLOSE", 0x10); r.open("I2.DAT", fn=0x16); r.write("WRSEQ", 0x15); r.f("FREN under it", 0x17, 1, {0: block("I2.DAT"), 16: block("I3.DAT")[:12]}); r.write("WRSEQ", 0x15); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("I?.DAT"), IX=d2.F1, show=d2.F1)
    r.open("DR.DAT", fn=0x16); r.write("WRSEQ", 0x15); r("FLUSH", 0x5F, B=0xFF); r("a search", 0x40, DE=S("DR.DAT"), IX=d2.F1, show=d2.F1); r("disk reset", 0x0D); r("a search", 0x40, DE=S("DR.DAT"), IX=d2.F1, show=d2.F1); r.write("WRSEQ", 0x15); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("DR.DAT"), IX=d2.F1, show=d2.F1)
    r = new("swap")                         # the disk is changed under a block
    file(r, "A.TXT", 1000); r.open("A.TXT"); r("wait", 0x0B); r.f("RDSEQ", 0x14, data=128, swap=1); r.open("SECOND.TXT", 1); r.f("RDSEQ of the first disk's", 0x14, data=128); r.f("RDSEQ of the second", 0x14, 1, data=128, swap=1); r.f("CLOSE the first", 0x10)
    out["swapid"] = Set(); out["swapid"].rows = list(r.rows)
    r = new("prot")                         # a write-protected disk; A.TXT is on both
    r.open("A.TXT"); r.write("WRSEQ", 0x15, swap=1); r.write("WRSEQ", 0x15); r.f("CLOSE", 0x10); r.write("WRBLK", 0x26, poke={RS: b"\x64\0"}, HL=20, size=2000); r.f("CLOSE", 0x10); r.open("N.TXT", fn=0x16); r.f("FDEL", 0x13, 0, {0: block("A.TXT")}); r.f("FREN", 0x17, 0, {0: block("A.TXT"), 16: block("Q.TXT")[:12]})
    r("a search, nothing in the drive", 0x40, DE=S("A.TXT"), IX=d2.F1, eject=True); r.open("A.TXT", 1); r.f("SFIRST", 0x11, 1, {0: block("A.TXT")}, data=40)
    r = new("count")                        # the record count at +0Fh, and the extents
    file(r, "L.DAT", 40000); r.open("L.DAT")
    r.f("RDSEQ record 127", 0x14, poke={CR: b"\x7F"}, data=128); r.f("RDSEQ", 0x14, data=128); r.f("RDSEQ, extent 2 by hand", 0x14, poke={EX: b"\2", CR: b"\0"}, data=128); r.f("RDSEQ again", 0x14, data=128)
    r.f("RDRND 260", 0x21, poke={RR: b"\4\1\0"}, data=128); r.f("RDRND 5", 0x21, poke={RR: b"\5\0\0"}, data=128); r.f("RDRND 350, too far", 0x21, poke={RR: b"\x5E\1\0"}, data=128); r.f("RDRND 400, too far", 0x21, poke={RR: b"\x90\1\0"}, data=128); r.f("RDRND 5", 0x21, poke={RR: b"\5\0\0"}, data=128); r.f("RDRND 400, too far", 0x21, poke={RR: b"\x90\1\0"}, data=128)
    r.write("WRSEQ record 127", 0x15, poke={EX: b"\0", CR: b"\x7F", 0x0F: b"\x55"}); r.write("WRSEQ the next", 0x15, value=2, poke={0x0F: b"\x55"}); r.write("WRSEQ record 3", 0x15, value=2, poke={EX: b"\0", CR: b"\3", 0x0F: b"\0"}); r.write("WRRND 260", 0x22, value=2, poke={RR: b"\4\1\0", 0x0F: b"\x55"}); r.write("WRZER 261", 0x28, value=2, poke={RR: b"\5\1\0", 0x0F: b"\x55"})
    r.f("RDBLK, record size 128", 0x27, poke={RS: b"\x80\0", RR: b"\1\0\0\0"}, HL=1, data=128); r.f("RDSEQ after it", 0x14, data=128); r.f("RDRND 5", 0x21, poke={0x0E: b"\0\x80", RR: b"\5\0\0"}, data=128); r.f("CLOSE", 0x10)
    r.open("NUL"); r.write("WRSEQ to NUL", 0x15); r.write("WRSEQ to NUL", 0x15); r.write("WRSEQ to NUL, record 127", 0x15, poke={CR: b"\x7F"}); r.write("WRRND 9 to NUL", 0x22, poke={RR: b"\x09\0\0"}); r.f("RDRND 9 from NUL", 0x21, poke={RR: b"\x09\0\0"}, data=128)
    r.f("SFIRST L.DAT", 0x11, 1, {0: block("L.DAT")}, data=40); r.f("SNEXT", 0x12, 1, data=40)
    for ex in (1, 2, 3, 31, 0x3F, 255):
        r.f(f"SFIRST L.DAT, extent {ex}", 0x11, 1, {0: block("L.DAT"), EX: bytes([ex])}, data=40)
    r.f("SNEXT", 0x12, 1, data=40); r.f("SFIRST L.DAT, extent 1, high byte 1", 0x11, 1, {0: block("L.DAT"), EX: b"\1\0\1\0"}, data=40); r.f("SFIRST L.DAT, extent 0, high byte 1", 0x11, 1, {0: block("L.DAT"), EX: b"\0\0\1\0"}, data=40)
    r.f("SFIRST *.*, extent 1", 0x11, 1, {0: block("???????????"), EX: b"\1"}, data=40); r.f("SNEXT", 0x12, 1, data=40)
    r.open("L.DAT", 2, label="OPEN L.DAT"); r.f("OPEN L.DAT, extent 2", 0x0F, 2, {0: block("L.DAT"), EX: b"\2"}); r.f("CREATE L.DAT, extent 2", 0x16, 2, {0: block("L.DAT"), EX: b"\2"}); r.f("CREATE L.DAT, extent 5", 0x16, 2, {0: block("L.DAT"), EX: b"\5"}); r.f("CREATE L.DAT, extent 0, high byte 1", 0x16, 2, {0: block("L.DAT"), EX: b"\0\0\1\0"})
    r = new("more")
    file(r, "HID.TXT", 200, 2); file(r, "SYS.TXT", 200, 4); file(r, "AX.TXT", 200); file(r, "A.TXT", 300); file(r, "B.TXT", 5)
    for n in ("HID.TXT", "SYS.TXT", "A X     TXT", "a.txt"):
        r.f(f"FSIZE {n}", 0x23, 0, {0: block(n)})
    r.open("A X     TXT"); r.f("SFIRST 'A X.TXT'", 0x11, 0, {0: block("A X     TXT")}, data=40); r.f("SFIRST HID.TXT", 0x11, 0, {0: block("HID.TXT")}, data=40); r.f("FDEL HID.TXT", 0x13, 0, {0: block("HID.TXT")}); r.f("FDEL 'A X.TXT'", 0x13, 0, {0: block("A X     TXT")}); r.f("FDEL low case", 0x13, 0, {0: block("b.txt")})
    r.f("SFIRST *.*", 0x11, 0, {0: block("???????????")}, data=40); r.f("SNEXT with another block", 0x12, 1, {0: block("NOPE")}, data=40); r.f("SNEXT from no block", 0x12, 5, data=40)
    r.open("A.TXT"); r.write("WRSEQ, record 1", 0x15, poke={CR: b"\1"}); r("SDATE 1991-01-02", 0x2B, HL=1991, DE=0x0102); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("A.TXT"), IX=d2.F1, show=d2.F1); r.open("A.TXT"); r.f("CLOSE, nothing written", 0x10); r.f("RDSEQ", 0x14, data=128); r.f("CLOSE after reading", 0x10); r("ATTR 0", 0x50, DE=S("A.TXT"), A=1, HL=0); r.write("WRSEQ, record 1", 0x15, poke={CR: b"\1"}); r.f("CLOSE", 0x10); r("ATTR", 0x50, DE=S("A.TXT"), A=0)
    r.open("A.TXT"); r("ATTR read only", 0x50, DE=S("A.TXT"), A=1, HL=1); r.write("WRSEQ, read only since", 0x15); r.f("CLOSE", 0x10); r.open("A.TXT"); r.write("WRSEQ, the block's attribute 0", 0x15, poke={0x0D: b"\0"}); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("A.TXT"), IX=d2.F1, show=d2.F1); r("ATTR 0", 0x50, DE=S("A.TXT"), A=1, HL=0)
    r.open("A.TXT"); r.write("WRBLK, size changed by hand", 0x26, poke={0x10: b"\x10\0\0\0", RS: b"\1\0", RR: b"\0\0\0\0"}, HL=5); r.f("CLOSE", 0x10); r("a search", 0x40, DE=S("A.TXT"), IX=d2.F1, show=d2.F1)
    r.open("A.TXT"); r("a file beside it", 0x44, DE=S("G.TXT"), save=1)
    for n in ("C.TXT", "D.TXT"):
        r.open(n, fn=0x16); r.write("WRSEQ", 0x15)
    r("CREATE through a handle", 0x44, DE=S("C.TXT"), save=2); r("WRITE", 0x49, b=2, DE=0xC000, HL=700); r("CLOSE", 0x45, b=2)
    r.open("P.TXT", fn=0x16); r.write("WRBLK 70000 bytes", 0x26, poke={RS: b"\0\x20", RR: b"\0\0\0\0"}, HL=9); r.write("WRBLK 8 of 8192", 0x26, HL=8); r.f("RDBLK 8 of 8192", 0x27, 0, poke={RR: b"\0\0\0\0"}, HL=8); r.write("WRBLK 1 of 32768 from FFFFFFFFh", 0x26, poke={RS: b"\0\x80", RR: b"\xFF\xFF\xFF\xFF"}, HL=1); r.f("RDBLK 1 of 1 from FFFFFFFFh", 0x27, 0, poke={RS: b"\1\0", RR: b"\xFF\xFF\xFF\xFF"}, HL=1); r.f("CLOSE", 0x10)
    r.f("FREN *.TXT to *.BAK", 0x17, 0, {0: block("????????TXT"), 16: block("????????BAK")[:12]}); file(r, "C.TXT", 3); r.f("FREN *.TXT to C.BAK", 0x17, 0, {0: block("????????TXT"), 16: block("C.BAK")[:12]}); file(r, "Q.TXT", 3); r.f("FREN ?.TXT to ?.BAK, one is there", 0x17, 0, {0: block("?       TXT"), 16: block("?       BAK")[:12]})
    r = new("last")
    for n in ("A.TXT", "B.TXT", "C.TXT", "D.TXT", "E.DAT"):
        file(r, n, 5)
    r("ATTR read only", 0x50, DE=S("A.TXT"), A=1, HL=1); r("an open file", 0x43, DE=S("C.TXT"), save=1); r.f("FDEL *.TXT, the third is open", 0x13, 0, {0: block("????????TXT")}); r.f("FDEL *.TXT again", 0x13, 0, {0: block("????????TXT")}); r("CLOSE", 0x45, b=1)
    r.f("FREN *.TXT to *.BAK", 0x17, 0, {0: block("????????TXT"), 16: block("????????BAK")[:12]}); r.f("FREN *.BAK to *.BAK", 0x17, 0, {0: block("????????BAK"), 16: block("????????BAK")[:12]})
    r.open("PRN"); r.write("WRSEQ to PRN, with a Ctrl-Z", 0x15); r("", 0x19, poke=[(DTA + 20, b"\x1A")]); r("WRSEQ to PRN, with a Ctrl-Z", 0x15, DE=F(0), fcb=F(0)); r.write("WRBLK to PRN", 0x26, poke={RS: b"\1\0"}, HL=30); r("", 0x19, poke=[(DTA + 20, b"\x1A")]); r("WRBLK to PRN, with a Ctrl-Z", 0x26, DE=F(0), HL=30, fcb=F(0))
    r("OLD.DAT", 0x44, DE=S("OLD.DAT"), save=3); r("WRITE", 0x49, b=3, DE=DTA, HL=3500, poke=r.put(9, 3500)); r("WRITE", 0x49, b=3, DE=DTA, HL=3500); r("CLOSE", 0x45, b=3); r("DELETE", 0x4D, DE=S("OLD.DAT")); r.open("L.DAT", fn=0x16); r.write("WRBLK 0, longer", 0x26, poke={RS: b"\1\0", RR: b"\xB8\x0B\0\0"}, HL=0); r.f("RDBLK it", 0x27, poke={RR: b"\0\0\0\0"}, HL=3000, data=3000); r.write("WRBLK 0, shorter", 0x26, poke={RR: b"\0\1\0\0"}, HL=0); r.write("WRZER", 0x28, poke={RS: b"\0\0", RR: b"\x0A\0\0\0"}); r.f("RDBLK it", 0x27, poke={RS: b"\1\0", RR: b"\0\0\0\0"}, HL=3000, data=3000)
    r("ATTR read only", 0x50, DE=S("E.DAT"), A=1, HL=1); r.open("E.DAT"); r.write("WRBLK 0, read only", 0x26, poke={RS: b"\1\0", RR: b"\0\0\0\0"}, HL=0); r.f("CLOSE", 0x10); r.open("L.DAT"); r.write("WRBLK 0, position too large", 0x26, poke={RS: b"\0\1", RR: b"\0\0\xFF\0"}, HL=0); r.write("WRBLK 1 there", 0x26, HL=1); r.f("CLOSE", 0x10)
    r = new("wrong")                        # another disk under an open block, long after the last transfer
    file(r, "A.TXT", 1000); r.open("A.TXT"); r("FORK, to swap", 0x60, save=4, swap=1); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00); r.f("RDSEQ of the first disk's", 0x14, data=128); r.open("SECOND.TXT", 1); r.f("RDSEQ", 0x14, 1, data=128); r.f("CLOSE the first", 0x10)
    r.write("WRSEQ to the second", 0x15, 1); r("back", 0x19, swap=1); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00); r.f("CLOSE the second", 0x10, 1)
    for v in out.values():
        v("FLUSH", 0x5F, B=0xFF)
    r = new("last-error")                       # what 65h gives after each of the functions from CP/M
    file(r, "A.TXT", 200); r("ATTR read only", 0x50, DE=S("A.TXT"), A=1, HL=1)
    calls = [lambda: r("SELDSK 25", 0x0E, DE=25), lambda: r("SELDSK 0", 0x0E, DE=0), lambda: r("ALLOC 26", 0x1B, DE=26), lambda: r("SDATE 1990-13-02", 0x2B, HL=1990, DE=0x0D02), lambda: r("STIME 25:00", 0x2D, HL=0x1900),
             lambda: r.open("NOPE.TXT"), lambda: r.open("A.TXT"), lambda: r.open("A.TXT", drive=9), lambda: r.write("WRSEQ, read only", 0x15), lambda: r.f("RDSEQ", 0x14, data=128), lambda: r.f("RDSEQ, the end", 0x14, poke={CR: b"\x05"}, data=128),
             lambda: r.f("RDRND, the end", 0x21, poke={RR: b"\x20\0\0"}, data=128), lambda: r.f("RDBLK, the end", 0x27, poke={RS: b"\1\0", RR: b"\0\2\0\0"}, HL=1, data=1), lambda: r.f("FDEL, none", 0x13, 1, {0: block("NOPE.TXT")}), lambda: r.f("FDEL, read only", 0x13, 1, {0: block("A.TXT")}),
             lambda: r.f("SFIRST, none", 0x11, 1, {0: block("NOPE.TXT")}), lambda: r.f("SFIRST", 0x11, 1, {0: block("A.TXT")}), lambda: r.f("SNEXT, no more", 0x12, 1), lambda: r.f("FSIZE, none", 0x23, 1, {0: block("NOPE.TXT")}), lambda: r.f("FREN, none", 0x17, 1, {0: block("NOPE.TXT"), 0x11: b"B       TXT"}),
             lambda: r.open("A.TXT", fn=0x16, label="CREATE, read only"), lambda: r("CURDRV", 0x19), lambda: r("no such function", 0x20), lambda: r("no such function 1D", 0x1D)]
    for one in calls:
        one(); r("ERROR", 0x65)
    return {n: v.rows for n, v in out.items()}


def job(a, name):
    args = ["-machine", a.machine or "Philips_NMS_8250"] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"])
    disk = {"swapid": "swapid", "wrong": "swapid", "prot": "ioerr"}.get(name)
    return d2.run(args, rom=True, which=disk, extra="catch { set printerlogfilename {%(prn)s}; plug printerport logger }\n", blocks=sets()[name])


def plain(lines):
    """What is compared: not L after an abort, nor the volume id in a device's block, which on 2.20 is something of the kernel's own"""
    out = [re.sub(r"(A=9D) L=.*", r"\1", x) if not x.startswith(" ") else re.sub(r"(block = .. .{13} .. 80 .. ..,.*,) .. .. .. ..;", r"\1 -;", x) for x in d2.published(lines)]
    out = [re.sub(r"^(26 .*) L=\w\w", r"\1", x) for x in out]
    if d2.VIA == 3:                         # ALLOC there: C = the sectors in a cluster, B is not promised
        out = [re.sub(r"^(1B .* BC=)\w\w", r"\1--", x) for x in out]
    # the seconds of a time that the running clock gave: an entry at the transfer address, bytes 23-24
    return [re.sub(r"^( +data = (?:\w\w ){23})(\w\w)(?= \w\w 22 14)", lambda m: m[1] + f"{int(m[2], 16) & 0xE0:02x}", x) for x in out]


def capacity(name, old, now):
    """More to look at in the raw answers: lines that say what is wrong (dos2ram.py)"""
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true"); ap.add_argument("--rom"); ap.add_argument("--machine"); ap.add_argument("--f37a", action="store_true", help="at $F37A, as MSXDOS2.SYS calls"); ap.add_argument("--all", action="store_true", help="also the registers that are not promised")
    ap.add_argument("sets", nargs="*")
    a = ap.parse_args()
    global WHERE, BLOCKS
    names = a.sets or (["open", "create", "seq", "rnd", "blk", "names", "full", "search", "last"] if a.f37a else list(sets()))
    if a.f37a:
        d2.VIA, WHERE, BLOCKS = 3, WHERE.replace("fcb_", "fcbsys_"), 0xDA00
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = dict(zip(names, ex.map(lambda n: job(a, n), names)))
    old = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(WHERE).read().split("\n== ")[1:]} if os.path.exists(WHERE) else {}
    if a.record and not a.rom and not a.machine:
        new = {**old, **got}
        open(WHERE, "w").write(f"# command: python3 probes/dos2/{COMMAND} --record" + (" --f37a" if a.f37a else "") + "; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n" + "".join(f"== {n}\n" + "\n".join(new[n]) + "\n" for n in sets() if n in new))
        print(" ".join(f"{n}: {len(v)}{' UNFINISHED' if v[-1].startswith('NOT') else ''}" for n, v in got.items()))
        return 0
    bad = 0
    for n in names:
        w, g = (v if a.all else plain(v) for v in (old[n], got[n]))
        d = [x for x in difflib.unified_diff(w, g, "2.20", "now", lineterm="", n=0) if not x.startswith("@@")] + capacity(n, old[n], got[n])
        bad += bool(d)
        print(f"{n}: " + (f"the same as 2.20, {len(w)} lines" if not d else "\n".join(d)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
