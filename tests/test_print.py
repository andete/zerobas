# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: `num_text` (numtext.asm) and `print_crlf` (print.asm), no emulator.

Tier-2 (BIOS-stub) tests: CHPUT is trapped and every emitted byte accumulated.

Entry conventions:
  - num_text (basic/numtext.asm): an integer in DE with FACTYP 2 -> HL = its text, 0 at its end.
  - print_crlf: no argument; CR and LF via CHPUT.

Oracle: the public language reference: a leading blank or `-`, then the decimal digits without leading zeros.
  - CR/LF values: control-character definitions (CR = 13 = 0x0D, LF = 10 = 0x0A;
    standard ASCII; also asserted from print.asm `print_crlf` which loads literal 13
    and 10).
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_print.rom")
SYM = tp("zb_print.sym")


def build():
    assemble_main(ROM, SYM)


def expected_number(value):
    """A number's text: a blank or `-`, the decimal digits, no blank behind them (PRINT adds that one itself)."""
    return (b"-" if value < 0 else b" ") + str(abs(value)).encode("ascii")


def run():
    build()
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)

    fails = 0

    # -----------------------------------------------------------------------
    # print_crlf: must emit exactly CR ($0D) then LF ($0A).
    # Oracle: ASCII control codes CR=13/LF=10; confirmed by print.asm `print_crlf`
    # which loads literal 13 then 10.
    # -----------------------------------------------------------------------
    out = m.capture_chput()
    m.call("print_crlf")
    got = bytes(out)
    want = bytes([0x0D, 0x0A])
    ok = got == want
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  print_crlf  -> "
          f"{got!r}" + ("" if ok else f"   want {want!r}"))

    # -----------------------------------------------------------------------
    # print_number: DE = signed-16 value -> CHPUT stream.
    # Oracle: expected_number() computes the framing from the print.asm docs
    # and the pn_neg/pn_conv/pn_tail code.
    #
    # Cases:
    #   0       -> ' 0 '     (non-negative, single zero digit, sign space + trailing space)
    #   42      -> ' 42 '    (non-negative, two digits)
    #   -7      -> '-7 '     (negative, single digit)
    #   12345   -> ' 12345 ' (non-negative, five digits — exercises the full div10 loop)
    #   32767   -> ' 32767 ' (max signed 16-bit positive)
    #   -32768  -> '-32768 ' (min signed 16-bit: pn_neg computes 0 - (-32768) in HL;
    #                          0 - (-32768) = 32768 which fits in unsigned 16-bit)
    # -----------------------------------------------------------------------
    pn_cases = [
        ("0",       0),
        ("42",      42),
        ("-7",      -7),
        ("12345",   12345),
        ("32767",   32767),
        ("-32768",  -32768),
    ]

    for label, value in pn_cases:
        # DE holds the value; negative values use two's complement in 16 bits.
        de_val = value & 0xFFFF
        # an integer in hand: FACTYP 2 and DE
        m.poke(m.sym["FACTYP"], 2)
        cpu = m.call("num_text", de=de_val)
        a, got = cpu.hl, b""
        while m.mem[a]:
            got += bytes([m.mem[a]]); a += 1
        want = expected_number(value)
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  print_number({label:7})  -> "
              f"{got!r}" + ("" if ok else f"   want {want!r}"))

    print()
    print("ALL PASS — print_number and print_crlf match the documented MSX integer format"
          if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
