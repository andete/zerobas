# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: list_body (basic/list.asm), the stored line as LIST and SAVE ,A write it, no emulator.

Two kinds of rows. A typed line goes through `tokenise` and back and must come out as it went in, but for the capitals. And
stored bytes that no typed line gives, or that show how a number is written, must read as they do on the VG-8020 and the
NMS 8250 (evidence/listlong_probe.out).
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_print.rom")    # reuse the same basic ROM (list.asm is included in main.asm)
SYM = tp("zb_print.sym")
SRC = 0xC000          # ASCII source for tokenise
TOK = 0xC100          # token body buffer (what we pass to list_body)


def build():
    assemble_main(ROM, SYM)


def tokenise(m, text):
    """The stored form of `text`, with its end byte (a line ends with that and a link of 0)."""
    m.poke(SRC, text.encode("ascii") + b"\x00")
    cpu = m.call("tk_state0", hl=SRC, de=TOK)
    return bytes(m.mem[TOK:cpu.de - 2])


def listed(m, body):
    """The stored bytes `body` as list_body leaves them in BUF."""
    m.poke(TOK, body)
    cpu = m.call("list_body", hl=TOK)
    out = bytes(m.mem[cpu.hl:cpu.hl + 300])
    return out[:out.index(0)]


TYPED = ["PRINT 5", "A=1", "PRINT 2+3", "REM hello", "DATA 1,2", 'DATA "a:b",c:PRINT A', "'rem", "A=1:'rem", "IFA=1THEN10ELSE20",
         "GOTO 100,65529", 'PRINT"A:B";X\\2^3*4/5-6', "A=B AND C OR D XOR E EQV F IMP G MOD H", "A$=LEFT$(B$,2)+CHR$(65)",
         "A=1.5+.25-100000!+1#+1.5E+20", "A=&HFF+&O17", "FOR I=1 TO 10 STEP 2:NEXT", "ON ERROR GOTO 10", "A>=B<=C<>D",
         "PRINT A 1", 'PRINT "open']
K = bytes([0x91])                                       # PRINT
STORED = [(K * 120, "PRINT" * 51), (b"A" + K * 120, ("A" + "PRINT" * 51)[:255]), (b"A" * 254, "A" * 254), (b"A" * 260, "A" * 255),
          (b"A" * 250 + b"\xef\x1c\xd2\x04", "A" * 250 + "=1234"), (b"A" * 252 + b"\x0c\xff\xff", "A" * 252 + "&HF"),
          (b'\x84"A:\x91":\x91', 'DATA"A:\x91":PRINT'), (b"\x84 \x91:\x91", "DATA \x91:PRINT"), (b'\x84"A:\x91', 'DATA"A:\x91'),
          (b'\x8f \x91"\x91:\x91', 'REM \x91"\x91:\x91'), (b':\x8f\xe6\x91"\x91:\x91', '\'\x91"\x91:\x91'),
          (b'\x91"\x91"\x91', 'PRINT"\x91"PRINT'), (b"\xa1A", "ELSEA"), (b"A:\x8f ", "A:REM "), (b"\x8f\xe6A", "REM\xe6A"),
          (b"A\x01\x02A\x03\x08\x0a", "A\x01\x02A\x03\x08\x0a"), (b"\x0b\x0f\x00\x0c\x0f\x00\x0b\x00\x00\x0c\x00\x00", "&O17&HF&O0&H0"),
          (b"\x0b\xff\xff\x0c\xff\xff", "&O177777&HFFFF"), (b"\x89\x0e\x00\x00,\x0e\xff\xff", "GOTO0,65535"),
          (b"\x0f\x00,\x0f\xff", "0,255"), (b"\x1c\x00\x00,\x1c\xff\x7f,\x1c\xff\xff", "0,32767,-1")]
SINGLES = [("41100000", "1!"), ("46123456", "123456!"), ("47123456", "1234560!"), ("4f123456", "1.23456E+14"), ("40150000", ".15"),
           ("3f150000", ".015"), ("00000000", "0!")]
DOUBLES = [("4110000000000000", "1#"), ("4612345678901234", "123456.78901234#"), ("4e12345678901234", "12345678901234#"),
           ("4f12345678901234", "1.2345678901234E+14"), ("0000000000000000", "0#"), ("3f10000000000000", ".01#")]


def run():
    build()
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    rows = [(t, tokenise(m, t), t) for t in TYPED]
    rows += [(b.hex(" ")[:40], b + b"\0", w) for b, w in STORED]
    rows += [(h, bytes([0x1D if len(h) == 8 else 0x1F]) + bytes.fromhex(h) + b"\0", w) for h, w in SINGLES + DOUBLES]
    fails = 0
    for name, body, want in rows:
        got = listed(m, body).decode("latin1")
        fails += got != want
        print(f"{'PASS' if got == want else 'FAIL'}  {name!r} -> {got[-60:]!r}" + ("" if got == want else f"   want {want[-60:]!r}"))
    print("ALL PASS" if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
