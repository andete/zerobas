#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Assert the `kwtable` single-copy invariant (subrom wave 3, spec §2/§7 gate 1).

The keyword crunch table has exactly two code readers: `match_kw` (the tokeniser)
and `detok_kw`/`detok_kw2` (the LIST/ASCII-SAVE detokeniser). Both are sub-side, so
the resident copy is dropped and the overflow ROM copy is the sole source of truth.

    python3 tools/check_kwtable_identity.py RELOC.rom RELOC.sym SUB.rom SUB.sym

Four gates. The SUB image is based at $0000; the table is walked by its own
[klen][chars][tlen][tokens] structure to its 0-length terminator.

  1a  (RELOC.sym)  no `kwtable` symbol: the resident copy is gone.
  1a' (RELOC.rom)  it is gone in bytes too: the table's bytes occur zero times in
                   the relocated image.
  1b  (SUB.rom)    the sole copy is structurally valid and matches the pinned
                   baseline exactly, in both length and content.
  1c  (SUB.rom)    the table occurs exactly once in the sub image. It is also the
                   in-run positive control for the byte search 1a' depends on: if
                   the search stops finding things, this goes red in the same run.

This is the only gate in `make basic-reloc` that reads overflow.rom's content, so it
must judge it, not just print it (docs/spec-rom-gate-judge.md). Measured, seven
corrupted images through the whole chain; five passed at rc 0 when the gate only
reported a size:

    all-$00 overflow.rom           reported "1 B"     -> OK, rc 0
    table terminated early    reported "9 B"     -> OK, rc 0
    one byte flipped in it    reported "6140 B"  -> OK, rc 0
    truncated to 50% / 99%    reported "1041 B"  -> OK, rc 0
    all-$FF overflow.rom           IndexError traceback, not a judgement

The match is exact, not a floor: a lower bound would catch the 1 B and 9 B rows
and pass the 6140 B one, since a single flipped byte moves the size up.

This gate cannot judge image length: the table is 1041 of 32768 bytes (3.2%) and
sits at $2CD2, so a truncation at 50% or 99% leaves it intact. That check lives in
tools/pad_rom.py, where the assembler's own output is in hand.

The pinned baseline is a control that must keep matching, not a suppression (same
standing as tools/deadcode-allow.txt and check_reloc.py's SIZE). Adding a keyword
to basic/kwtable.inc moves it; the failure text prints the new values ready to
paste, which makes a change to the crunch table a reviewed one.
"""
from __future__ import annotations

import hashlib
import re
import sys
import os  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from basic_org import BASIC_ORG  # noqa: E402  (D-CBIOS032: one definition)

RELOC_BASE = BASIC_ORG
OVF_BASE = 0x0000

# Measured from `rm -rf build && make basic-reloc`. Bump both when
# basic/kwtable.inc changes; the FAIL text below prints the replacements.
# A bump must match the delta of the rows added (each row is
# 1(klen)+chars+1(tlen)+tokens bytes), which shows nothing else changed.
KWTABLE_SIZE = 1205
KWTABLE_SHA = "1bfc89b8787c87dd2efa8ba7e7bc7d16f8b21b7083354bd041f7a6f16b397e5a"


def load_syms(path):
    syms = {}
    pat = re.compile(r"^(\S+)\s+EQU\s+([0-9A-Fa-f]+)H", re.IGNORECASE)
    with open(path) as fh:
        for line in fh:
            m = pat.match(line.strip())
            if m:
                syms[m.group(1)] = int(m.group(2), 16)
    return syms


def kwtable_bytes(rom, base, sym):
    """The keyword table bytes, walked from `kwtable` to its 0 terminator.

    Bounded: an image that does not hold a valid table walks off the end, and that
    must give a message, not an IndexError traceback (measured on an all-$FF
    overflow.rom, which is what an unassembled or unmapped image looks like)."""
    if "kwtable" not in sym:
        raise SystemExit("FAIL: no `kwtable` symbol in the overflow ROM — the sole copy is missing")
    start = sym["kwtable"] - base
    if not 0 <= start < len(rom):
        raise SystemExit(f"FAIL: `kwtable` resolves to offset {start:#x}, outside "
                         f"the {len(rom)}-byte sub image")
    i = start

    def at(j):
        if j >= len(rom):
            raise SystemExit(
                f"FAIL: the `kwtable` walk ran off the end of the {len(rom)}-byte "
                f"sub image (started at {start:#x}). The bytes at `kwtable` are not "
                f"a [klen][chars][tlen][tokens] table — the image is corrupt, "
                f"truncated, or was never assembled.")
        return rom[j]

    while True:
        klen = at(i)
        if klen == 0:            # 0-length entry = table terminator
            i += 1               # include the terminator byte
            break
        i += 1 + klen            # [klen][chars]
        tlen = at(i)
        i += 1 + tlen            # [tlen][tokens]
        if i - start > len(rom):
            raise SystemExit("FAIL: the `kwtable` walk exceeded the sub image size")
    return rom[start:i]


def main() -> int:
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    reloc = open(sys.argv[1], "rb").read()
    reloc_sym = load_syms(sys.argv[2])
    sub = open(sys.argv[3], "rb").read()
    ovf_sym = load_syms(sys.argv[4])

    # Gate 1a: the resident copy must be gone.
    if "kwtable" in reloc_sym:
        print("FAIL: a resident `kwtable` still exists in the main ROM — wave 3 "
              "should have dropped it (both readers are sub-side now)", file=sys.stderr)
        return 1

    # Gate 1b: the overflow ROM holds the sole, structurally valid copy, and it is the
    # pinned table.
    b = kwtable_bytes(sub, OVF_BASE, ovf_sym)
    got_sha = hashlib.sha256(b).hexdigest()
    if len(b) != KWTABLE_SIZE or got_sha != KWTABLE_SHA:
        print(f"FAIL: the overflow ROM `kwtable` is not the pinned table.\n"
              f"       pinned : {KWTABLE_SIZE} B  sha256 {KWTABLE_SHA}\n"
              f"       walked : {len(b)} B  sha256 {got_sha}\n"
              f"       If you edited basic/kwtable.inc, this is expected — re-read the\n"
              f"       diff, then update KWTABLE_SIZE/KWTABLE_SHA in this file to the\n"
              f"       walked values above. If you did NOT, build/overflow.rom does not hold\n"
              f"       what the assembler produced: check tools/pad_rom.py's report and\n"
              f"       rebuild from clean.", file=sys.stderr)
        return 1

    # Gate 1c: exactly one copy in the sub image (also the positive control for the
    # byte search gate 1a' relies on).
    n_sub = sub.count(bytes(b))
    if n_sub != 1:
        why = ("the byte search found NOTHING, so gate 1a' below would be vacuous"
               if n_sub == 0 else
               "either a real duplicate is back, or the walked table is degenerate "
               "and gate 1b above should have caught it first")
        print(f"FAIL: the {len(b)}-byte `kwtable` occurs {n_sub} times in the "
              f"{len(sub)}-byte overflow ROM, expected exactly 1 — {why}", file=sys.stderr)
        return 1

    # Gate 1a': the resident copy is gone in bytes, not merely in symbols.
    n_reloc = reloc.count(bytes(b))
    if n_reloc != 0:
        print(f"FAIL: the `kwtable` bytes occur {n_reloc} time(s) in the main "
              f"ROM even though no `kwtable` symbol does — a resident copy is back "
              f"under another name (or no name at all)", file=sys.stderr)
        return 1

    print(f"OK: kwtable single-copy — resident dropped (wave 3) in symbols AND in bytes "
          f"(0 occurrences in the {len(reloc)} B main image), overflow ROM copy is the sole "
          f"source, 1 occurrence, {len(b)} B matching the pinned sha256")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
