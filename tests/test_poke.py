# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: BASIC-ROM `do_poke` (POKE statement), no emulator.

POKE is a Tier-1 routine — pure RAM write, no BIOS, no I/O — so nothing is
stubbed.  We hand-build a token stream for the two operands (address, value),
place it in RAM, point HL there, and call do_poke.  On success the handler
writes mem[addr] = val_lo and falls through to exec_stmt with HL on the
trailing 0x00 terminator; exec_stmt returns immediately (it RETurns when HL
holds 0x00 — its end-of-line guard), so the harness sees a clean return.

Entry convention: exec_stmt dispatches to ex_poke which does `inc hl` (past
the POKE token) then `jp do_poke`.  do_poke therefore enters with HL already
pointing at the first operand token — no keyword token in the buffer.

Oracle basis (poke.asm):
  do_poke calls eval twice (addr -> DE, then value -> DE) and writes the low
  byte of the second result to the address given by the first.  Both operands
  are full 16-bit integer expressions decoded by eval.  The MSX-BASIC language
  reference specifies POKE writes the low byte of value to addr.

Token encoding (sysvars.inc / spec-tokens-statements.md):
  &Hxxxx -> HEX_TOKEN ($0C), lo byte, hi byte   (eval decodes this exactly)
  Digit 0..9 -> INT_DIGIT_BASE+n ($11+n)         (one byte, no extra bytes)
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_io.rom")
SYM = tp("zb_io.sym")
BUF = 0xC000   # scratch token buffer (free RAM, below BLOAD region)


def build():
    assemble_main(ROM, SYM)


def hex_tok(v):
    """Return the 3-byte HEX_TOKEN encoding for a 16-bit value v."""
    return bytes([0x0C, v & 0xFF, (v >> 8) & 0xFF])


def digit_tok(n):
    """Return the 1-byte digit token for 0..9."""
    assert 0 <= n <= 9
    return bytes([0x11 + n])


def run_poke(m, addr_tokens, val_tokens):
    """Place operand tokens in BUF and call do_poke with HL=BUF.

    The stream is: <addr_tokens> , <val_tokens> 0x00
    exec_stmt (jumped-to at the end) sees 0x00 -> ret z immediately.
    """
    stream = addr_tokens + b',' + val_tokens + b'\x00'
    m.poke(BUF, stream)
    m.call("do_poke", hl=BUF)


def run():
    build()
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)

    cases = [
        # (addr, value, description)
        (0xC200, 0x42, "hex addr, hex val"),
        (0xC300, 0xFF, "hex addr, max byte value"),
        (0xC400, 0x00, "hex addr, zero value"),
        (0xC500, 0x01, "hex addr, digit val 1 (digit token)"),
    ]

    fails = 0
    for addr, val, desc in cases:
        # Zero the target address first so a stale byte cannot give a false PASS
        m.mem[addr] = 0xAA   # sentinel: confirm the write actually happened

        addr_toks = hex_tok(addr)
        # For val: use digit token for 0..9 to exercise both token kinds
        if 0 <= val <= 9:
            val_toks = digit_tok(val)
        else:
            val_toks = hex_tok(val)

        run_poke(m, addr_toks, val_toks)

        got = m.mem[addr]
        want = val & 0xFF     # POKE writes the low byte (MSX-BASIC language ref)
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  POKE &H{addr:04X},{val:#04x}"
              f" -> mem[{addr:#06x}]={got:#04x}"
              + ("" if ok else f"   want {want:#04x}")
              + f"  ({desc})")

    # --- error path: missing comma -> req_comma -> stmt_error ----------------
    # The error ends in the abort funnel, which resets SP and never returns, so the
    # published ERRFLG is read there. The trap resets SP as the funnel does: how deep
    # the stack is when the error is raised is not part of the contract. No
    # except-guard: a runaway must be loud.
    ERRFLG = 0xF414
    m.mem[ERRFLG] = 0x00                    # clear first
    m.capture_chput()                       # absorb any error-string output
    seen = []

    def abort_funnel(mm):
        seen.append(mm.mem[ERRFLG])
        mm.cpu.sp = 0xF380 - 2          # the sentinel's frame: the funnel's SP reset

    m.trap("fre_abort_low", abort_funnel)
    bad_stream = hex_tok(0xC600) + b'\x00'  # addr token then EOL (no comma, no value)
    m.poke(BUF, bad_stream)
    m.call("do_poke", hl=BUF)
    ok = seen == [2]
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  POKE missing comma -> ERR={seen} (want [2], Syntax error)")

    print()
    print("ALL PASS — do_poke writes mem[addr]=val_lo for all cases"
          if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
