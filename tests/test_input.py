# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the item reader READ and the typed INPUT share (data_item, basic/data.asm), and buf_string's length.

Runs in the assembled main ROM (msxtest.assemble_main). The whole statements need the keyboard and the screen:
evidence/inputbuf_probe.py@3934b4f4d, probes/basic/inputtyped_probe.py and basic_probe_input.py.

Oracle: the splitting rules measured on the references (docs/archive/spec-basic-readvar.md, evidence/inputtyped_probe.out): blanks
in front of an item are skipped, it ends at a comma, a 0, and in DATA at a `:`; a `"` delimits an item for a string.
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_input.rom")
SYM = tp("zb_input.sym")
STR, INT = 3, 2


def build():
    assemble_main(ROM, SYM)


def run():
    build()
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    s = m.sym
    BUFMIN, BUF = 0xF55D, 0xF55E
    fails = 0

    def report(label, got, want):
        nonlocal fails
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label:44} -> {got!r}" + ("" if ok else f"   want {want!r}"))

    class Bad(Exception):
        pass

    def bad(mm):
        raise Bad

    m.trap("rdi_bad", bad)

    def items(line, vartype, data=False):
        """Every item of `,` + line, as the statement's loop takes them: until one does not end at a comma."""
        m.poke(BUFMIN, b"," + line + b"\x00")
        m.poke(s["FLKINP"], ord(":") if data else 0)
        m.poke(s["FACTYP"], vartype)
        out, at = [], BUFMIN
        while m.mem[at] == ord(","):
            cpu = m.call("data_item", hl=at)
            out.append(bytes(m.peek(cpu.de, cpu.b)))
            at = cpu.hl
        return out, bytes(m.peek(at, 1))

    report("three items", items(b"12,AB, X", STR), ([b"12", b"AB", b"X"], b"\x00"))
    report("blanks behind an item stay", items(b" A B ,C", STR), ([b"A B ", b"C"], b"\x00"))
    report("empty items", items(b",,", STR), ([b"", b"", b""], b"\x00"))
    report("a quoted item keeps its comma", items(b'"A,B" ,C', STR), ([b"A,B", b"C"], b"\x00"))
    report("an open quote runs to the end", items(b'"A,B', STR), ([b"A,B"], b"\x00"))
    report("a number's quote is part of it", items(b'"5",6', INT), ([b'"5"', b"6"], b"\x00"))
    report("typed: a `:` is a character", items(b"A:B,C", STR), ([b"A:B", b"C"], b"\x00"))
    report("DATA: a `:` ends it", items(b"A,B:C", STR, data=True), ([b"A", b"B"], b":"))
    report("DATA: a quoted `:` does not", items(b'"A:B":C', STR, data=True), ([b"A:B"], b":"))
    # behind a quote only a comma or the end may stand; the item is handed out all the same, for the variable gets it first
    for line in (b'"A"X', b'"A" X,1'):
        got, rest = items(line, STR)
        ends = m.call("di_ends", a=rest[0], c=0).f & 0x40
        report(f"behind a quote: {line.decode()}", (got, rest, bool(ends)), ([b"A"], b"X", False))

    # buf_string: the text up to the 0, whatever its length
    seen = []

    def store(mm):
        seen.append((mm.cpu.a, mm.cpu.hl))
    m.trap("buf_store", store)
    for n in (0, 1, 7, 254, 255):
        m.poke(BUF, b"x" * n + b"\x00")
        m.call("buf_string")
        report(f"buf_string of {n}", seen[-1], (n, BUF))

    print()
    print("ALL PASS" if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
