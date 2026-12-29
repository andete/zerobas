# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the error texts in the main ROM are the exact texts both reference machines print.

It reads the ROM image. The expected texts are typed out here, from the readings in
docs/msgexact-msx1-characterization.md, not taken from the `db` lines of basic/errtext.asm. The walk through the
list is done by the ROM's own routine, for every code from 1 to 255.
"""

import os
import sys

from _tmp import tp
from msxtest import MAIN_BASE, Machine, assemble_main

ROM, SYM = tp("zb_msgenc.rom"), tp("zb_msgenc.sym")
NONE = "Unprintable error"
EXPECT = dict(enumerate((
    "NEXT without FOR", "Syntax error", "RETURN without GOSUB", "Out of DATA", "Illegal function call", "Overflow",
    "Out of memory", "Undefined line number", "Subscript out of range", "Redimensioned array", "Division by zero",
    "Illegal direct", "Type mismatch", "Out of string space", "String too long", "String formula too complex",
    "Can't CONTINUE", "Undefined user function", "Device I/O error", "Verify error", "No RESUME",
    "RESUME without error", NONE, "Missing operand", "Line buffer overflow"), 1))
EXPECT.update(enumerate((
    "FIELD overflow", "Internal error", "Bad file number", "File not found", "File already open", "Input past end",
    "Bad file name", "Direct statement in file", "Sequential I/O only", "File not OPEN"), 50))
OTHER = {"msg_redo": "?Redo from start\r\n", "msg_extra": "?Extra ignored\r\n", "brk_msg": "Break", "in_msg": " in "}


def text(m, at):
    out = ""
    while m.mem[at]:
        out += chr(m.mem[at])
        at += 1
    return out


def main():
    assemble_main(ROM, SYM)
    m = Machine(ROM, SYM, MAIN_BASE)
    fails = 0
    for name, want in OTHER.items():
        got = text(m, m.sym[name])
        if got != want:
            fails += 1
            print(f"FAIL  {name}: {got!r}, not {want!r}")
    m.mem[m.sym["H_ERRP"]] = 0xC9
    for code in range(1, 256):
        m.mem[m.sym["ERRFLG"]] = code
        cpu = m.call("err_text")
        got = text(m, cpu.hl)
        if got != EXPECT.get(code, NONE):
            fails += 1
            print(f"FAIL  {code}: {got!r}, not {EXPECT.get(code, NONE)!r}")
    print(f"{fails} failure(s)" if fails else "PASS  255 codes and 4 other texts")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
