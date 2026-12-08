# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: BASIC-ROM `tokenise` (the crunch), no emulator.

A pure Tier-1 routine — HL = ASCII source, DE = token destination, no BIOS and
no I/O — so there is NOTHING to stub. We place an ASCII line in RAM, call
tokenise by symbol, and compare the emitted token bytes.

Expected bytes are built from the assembler's OWN named token constants (pasmo
emits the equs into the symbol file), so the test can never silently drift from
sysvars.inc. The crunch the real ROM produces is already oracle-validated
byte-for-byte against a Philips VG-8020 by basic_probe_crunch.py; this locks that
behaviour in as a fast, emulator-free regression. It also exercises the core on
a rich opcode set: match_kw's IX/IY table walk, the *10 digit loop, branch_lineno.
"""

import os
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine  # noqa: E402

# The image under test is loaded at its ORG. Named here rather than
# defaulted: msxtest.Machine's old default was $4000, the retired lean
# cart's org, so a BASIC test that omitted it silently tested the lean
# build (docs/archive/spec-lean-retire-s3-gates.md §5, F-U).
BASIC_BASE = 0x2781

ROM = tp("zerobas_basic_ut.rom")
SYM = tp("zerobas_basic_ut.sym")
SRC = 0xC000          # ASCII source line (free RAM)
DST = 0xC100          # token output buffer


def build():
    src = os.path.join(ROOT, "basic", "main.asm")
    subprocess.run(["pasmo", "--bin", src, ROM, SYM], check=True,
                   capture_output=True)


def crunch(m, text, n):
    # Compare a FIXED count of bytes, not "up to the first 0x00": a token stream
    # can legitimately contain 0x00 operand bytes (e.g. the high byte of a small
    # line number in $0E,<lo>,<hi>), so scanning for a terminator would truncate.
    m.poke(SRC, text.encode("ascii") + b"\x00")
    m.mem[DST:DST + 64] = b"\x00" * 64
    m.call("tokenise", hl=SRC, de=DST)
    return list(m.mem[DST:DST + n])


def run():
    build()
    m = Machine(ROM, SYM, rom_base=BASIC_BASE)
    s = m.sym
    DIGIT = s["INT_DIGIT_BASE"]
    SP = 0x20

    cases = [
        # text          expected token stream (incl. trailing 0 terminator)
        ("?5",          [s["PRINT_TOKEN"], DIGIT + 5, 0]),
        ("PRINT 5",     [s["PRINT_TOKEN"], SP, DIGIT + 5, 0]),
        ("A=1",         [ord("A"), s["EQ_TOKEN"], DIGIT + 1, 0]),
        # GOTO <n>: branch_lineno emits the line-number ref $0E,<lo>,<hi>
        ("GOTO 10",     [s["GOTO_TOKEN"], SP, s["LINENO_TOKEN"], 10, 0, 0]),

        # --- Phase-2 disk-BASIC verbs: each crunches to its single keyword token.
        #     Oracle: the token constants from sysvars.inc (the crunch itself is
        #     oracle-validated against the VG-8020 by basic_probe_crunch.py).
        ("FIELD",       [s["FIELD_TOKEN"], 0]),
        ("LSET",        [s["LSET_TOKEN"], 0]),
        ("RSET",        [s["RSET_TOKEN"], 0]),
        ("GET",         [s["GET_TOKEN"], 0]),
        ("PUT",         [s["PUT_TOKEN"], 0]),
        # PRINT USING: USING is its own keyword token after the PRINT token.
        ("PRINT USING", [s["PRINT_TOKEN"], SP, s["USING_TOKEN"], 0]),

        # --- the CALL device-name verbatim rule (the subtle regression) -------
        # After CALL (and its '_' alias), the device name is kept VERBATIM and
        # upper-cased — NOT keyword-crunched. So "FORMAT" stays the six letters,
        # even though "FOR" is itself a keyword. Oracle: matches the VG-8020,
        # which keeps the CALL name literal (basic_probe_crunch.py CALL FORMAT).
        ("CALL FORMAT", [s["CALL_TOKEN"], SP] + list(b"FORMAT") + [0]),
        ("call format", [s["CALL_TOKEN"], SP] + list(b"FORMAT") + [0]),
        # the '_' abbreviation is kept as the literal '_' ($5F) in the stored
        # program (MSX keeps '_' distinct from the CALL token — '_FOO' lists back
        # as '_FOO', not 'CALL FOO'); the name after it is verbatim all the same.
        ("_FORMAT",     [ord("_")] + list(b"FORMAT") + [0]),

        # --- and the COMPLEMENT: outside CALL, "FORMAT" DOES crunch FOR + MAT,
        #     proving the verbatim path is scoped to CALL, not global.
        ("FORMAT=5",    [s["FOR_TOKEN"]] + list(b"MAT") + [s["EQ_TOKEN"], DIGIT + 5, 0]),
    ]

    fails = 0
    for text, want in cases:
        got = crunch(m, text, len(want))
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {text!r:12} -> "
              f"{' '.join(f'{b:02x}' for b in got)}"
              + ("" if ok else f"   want {' '.join(f'{b:02x}' for b in want)}"))

    # --- D-TOKOVF / D-RAMKBUF: the crunch's REACH, measured, not reasoned.
    # tk_loop's head bound is what lets TOKBUF be the reference's 318-byte KBUF:
    # one over-long pass may run into BUFMIN/BUF and no further (TOKBUFSZ, and
    # the asserts beside TOKBUF in sysvars.inc). On the machine that is invisible
    # -- the overshoot lands in the source line itself, and with the bound cut a
    # `0#` line's own $00 bytes end the crunch early (scratchpad/ramkbuf_knife.out)
    # -- so the witness is here: crunch INTO TOKBUF from a source elsewhere, over a
    # sentinel, and read the highest byte written. 83 `0#` literals (~829 B
    # unbounded) must reach at most TOKBUFSZ - 1 past TOKBUF, and refuse (25).
    tb, mark = s["TOKBUF"], 0xA5
    m.mem[tb:tb + 900] = bytes([mark]) * 900
    line = "A=" + "0#+" * 82 + "0#"
    m.poke(SRC, line.encode("ascii") + b"\x00")
    m.call("tokenise", hl=SRC, de=tb)
    # D-WSZERO slice 3: the tokeniser's own scratch cells (TKRADIX, TKRTOK ...) now
    # sit in PARM1 ($F6E8+), inside this 900-byte scan -- they are not the crunch's
    # reach, so the moved block is skipped.
    # D-BOOTCELLS step 3: PRGEND left PARM1 (it was the block's low name), so the
    # block is bounded by PARM1's own published start.
    lo_skip, hi_skip = 0xF6E8, s["SL_CEIL"] + 1
    reach = max(i for i in range(900) if m.mem[tb + i] != mark
                and not lo_skip <= tb + i <= hi_skip)
    for label, got, want in (("crunch reach <= TOKBUFSZ-1", reach <= s["TOKBUFSZ"] - 1, True),
                             ("crunch refuses it (TKOVF)", m.mem[s["TKOVF"]], 25)):
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label:28} -> {got!r} (reach {reach})"
              + ("" if ok else f"   want {want!r}"))

    # D-ASCTAPESPD round 2: match_kw returns "no keyword" at once for a source
    # char outside A..Z, which is only the same answer as the full walk while
    # EVERY kwtable keyword starts with a letter. A non-letter keyword added
    # later must also remove that reject (basic/tokenise.inc match_kw).
    import re
    firsts = [m.group(1)[0] for m in (re.match(r'\s+db\s+\d+,\s*"([^"]*)"', ln)
              for ln in open(os.path.join(ROOT, "basic", "kwtable.inc"))) if m]
    nonlet = sorted({c for c in firsts if not "A" <= c <= "Z"})
    ok = len(firsts) > 100 and not nonlet
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  every kwtable keyword starts A..Z -> "
          f"{len(firsts)} entries, non-letter firsts {nonlet}")

    print()
    print("ALL PASS — crunch matches the oracle-validated token format"
          if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
