#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the merged zerobas main ROM: one 32 KB slot-0 image with the MSX BIOS-low + BASIC-high layout.

Splices two components into the combined image:

  1. zerobas's C-BIOS (page 0 BIOS, its dead ROM-BASIC placeholder dropped so the
     space below page 1 is free and contiguous) -- the base,
  2. the relocated BASIC (from BASIC_BASE to $7FFF, basic/main.asm; "AB" header pinned at
     $4000, the reclaimed low region reserved $00), and its islands, laid into C-BIOS's padding.

Safety: reuses overlay_page1's ref check -- if BASIC would clobber any C-BIOS byte that
a direct CALL/JP targets, stop.

    python3 tools/build_mainrom.py CBIOS.rom BASIC_RELOC.rom OUT.rom [ISLANDS.bin]
"""
from __future__ import annotations

import re
import os
import sys

from overlay_page1 import refs_into, spans


# relocated BASIC low boundary: basic/main.asm's BASIC_ORG, read from the source
# (tools/split_islands.py reads it the same way).
BASIC_BASE = int(re.search(r"^BASIC_ORG:\s+equ\s+\$([0-9A-Fa-f]+)", open(os.path.join(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))), "basic", "main.asm")).read(), re.M).group(1), 16)
TOP = 0x8000
# C-BIOS's own alignment padding that BASIC islands may occupy -- each a `ds <pin> - $` in
# the C-BIOS source: one pads to $0200, one to the font at $1BBF. An island byte anywhere
# else, or onto a non-zero C-BIOS byte, refuses the build. Island 1 starts after the last
# C-BIOS key table patch, which sits before the pad; island 3 is the gap before the
# pinned compat tail at $0D01 (basic/islands.asm).
ISLAND_RANGES = ((0x0160, 0x0200), None, (0x0B18, 0x0D01))   # island 2 the font pad (from C-BIOS's pad_font, main()), island 3 the gap before the $0D01 pin
# ...and the PATCHES: non-padding bytes BASIC may overwrite, each only while the base still
# holds the exact bytes named here (a C-BIOS change refuses, loudly).
# The guards are stated by C-BIOS's own labels and resolved from the repacked build's symbol
# table (build/cbios_main_msx1_eu-repacked.sym, next to the repacked ROM): a vector's old
# bytes are a `jp <label>` or a 3-byte `ret` stub, an in-code patch is <label> + offset.
# A C-BIOS that moves its code moves the guards with it; a renamed label refuses the
# build; the bytes found must still match.
RET3 = ("ret3",)


def JP(label):
    return ("jp", label)


def CODE(label, off, old):
    return ("code", label, off, bytes(old))


PATCH_SPEC = {0x0008: [RET3],                   # RST 08h -> synchr
              0x0010: [RET3],                   # RST 10h -> chrgtr (the published-contract CHRGTR)
              0x0018: [RET3],                   # RST 18h -> outdo
              0x0028: [RET3],                   # RST 28h -> getypr
              0x00BA: [RET3, RET3],             # ISCNTC / CKCNTC -> basic/biosfnk.asm
              0x0120: [JP("setc")],             # SETC -> island 3 (C-BIOS's body stays: its own NSETCX calls it)
              0x014A: [RET3],                   # ISFLIO -> basic/biosfnk.asm
              0x014D: [JP("outdlp")],           # OUTDLP -> basic/biosfnk.asm (BASIC-coupled: a failed print is
                                                #  Device I/O error; the gate's outdlp_noprn row)
              0x0159: [RET3],                   # CALBAS -> basic/biosfnk.asm
              0x269A: [RET3],                   # MS-BASIC's DADD -> basic/pubent-math.inc (cbios-repack/dadd-slot.patch)
              # the in-code patch: <C-BIOS label> + offset, and the bytes that must be there
              "chput_ttypos": CODE("chput", 27, [0x3A, 0xDD, 0xF3])}   # CHPUT: TTYPOS = CSRX-1 (0-based)


def load_cbios_sym(path):
    out = {}
    for line in open(path):
        m = re.match(r"(\S+)\s+EQU\s+0?([0-9A-Fa-f]+)H", line)
        if m:
            out[m.group(1)] = int(m.group(2), 16)
    return out


def resolve_patch_ranges(sym):
    """PATCH_SPEC -> {address: the exact old bytes}, from the repacked C-BIOS's labels."""
    out = {}
    for key, spec in PATCH_SPEC.items():
        if isinstance(spec, tuple) and spec[0] == "code":
            _, label, off, old = spec
            if label not in sym:
                sys.exit(f"PATCH_SPEC {key}: C-BIOS has no label {label!r} -- renamed upstream?")
            out[sym[label] + off] = old
            continue
        b = bytearray()
        for part in spec:
            if part == RET3:
                b += bytes([0xC9, 0x00, 0x00])
            else:
                if part[1] not in sym:
                    sys.exit(f"PATCH_SPEC ${key:04X}: C-BIOS has no label {part[1]!r} -- renamed upstream?")
                t = sym[part[1]]
                b += bytes([0xC3, t & 0xFF, t >> 8])
        out[key] = bytes(b)
    return out


PATCH_RANGES = None   # resolved in main() from the repacked ROM's symbol table


def overlay_islands(merged: bytearray, islands: bytes) -> int:
    """Overlay the non-zero island bytes; refuse any outside ISLAND_RANGES or onto
    a non-zero byte of the base. Returns the byte count placed."""
    if len(islands) != BASIC_BASE:
        sys.exit(f"islands: expected {BASIC_BASE} B ($0000-${BASIC_BASE - 1:04X}), "
                 f"got {len(islands)}")
    # every PATCH the islands touch must still find C-BIOS's exact old bytes; checked once,
    # against the untouched base, before anything is overlaid
    for p, old in PATCH_RANGES.items():
        if any(islands[p:p + len(old)]):
            have = bytes(merged[p:p + len(old)])
            if have != old:
                sys.exit(f"error: patch at ${p:04X} expects the base to hold "
                         f"{old.hex(' ')}, found {have.hex(' ')} -- C-BIOS changed under it")
    placed = 0
    for a, b in enumerate(islands):
        if not b:
            continue
        if any(p <= a < p + len(old) for p, old in PATCH_RANGES.items()):
            merged[a] = b                   # validated against the base above
            placed += 1
            continue
        if not any(lo <= a < hi for lo, hi in ISLAND_RANGES):
            sys.exit(f"error: island byte at ${a:04X} lies outside every approved "
                     f"C-BIOS padding range {[(hex(l), hex(h)) for l, h in ISLAND_RANGES]}")
        if merged[a] != 0:
            sys.exit(f"error: island byte at ${a:04X} would overwrite a NON-ZERO "
                     f"C-BIOS byte (${merged[a]:02X}) -- that range is not padding")
        merged[a] = b
        placed += 1
    return placed


def build(repacked: bytes, basic: bytes, islands: bytes = None) -> bytes:
    if len(repacked) != TOP:
        sys.exit(f"repacked C-BIOS: expected 32 KB, got {len(repacked)}")
    if len(basic) != TOP - BASIC_BASE:
        sys.exit(f"relocated BASIC: expected {TOP - BASIC_BASE} B "
                 f"(${BASIC_BASE:04X}-$7FFF), got {len(basic)}")
    hdr = 0x4000 - BASIC_BASE
    if basic[hdr:hdr + 2] != b"AB":
        sys.exit('relocated BASIC: "AB" header not pinned at $4000')

    merged = bytearray(repacked)

    # 1) splice BASIC over its region, checking we clobber no referenced stub.
    overwritten = [BASIC_BASE + i for i in range(len(basic))
                   if repacked[BASIC_BASE + i] != 0
                   and repacked[BASIC_BASE + i] != basic[i]]
    unsafe = False
    if overwritten:
        print(f"note: BASIC overwrites {len(overwritten)} non-empty C-BIOS byte(s):")
        for a, b in spans(overwritten):
            refs = refs_into(repacked, a, b)
            tag = "  <-- REFERENCED" if refs else "  (unreferenced)"
            print(f"  0x{a:04X}-0x{b:04X}{tag}")
            for off, op in refs:
                print(f"      {'JP' if op == 0xC3 else 'CALL'} from 0x{off:04X}")
                unsafe = True
    else:
        print("note: BASIC occupies only empty ($00) space in the repacked base.")
    if unsafe:
        sys.exit("error: BASIC would clobber a stock routine reachable by direct "
                 "CALL/JP -- relocate it before BASIC can take this region.")
    merged[BASIC_BASE:TOP] = basic

    if islands is not None:
        n = overlay_islands(merged, islands)
        print(f"islands: {n} B placed in C-BIOS padding")
    print(f"OK: merged main ROM -- C-BIOS + BASIC(${BASIC_BASE:04X}-$7FFF)")
    return bytes(merged)


def main() -> int:
    if len(sys.argv) not in (4, 5):
        sys.exit(__doc__)
    repacked = open(sys.argv[1], "rb").read()
    global PATCH_RANGES, ISLAND_RANGES
    sym = load_cbios_sym(os.path.splitext(sys.argv[1])[0] + ".sym")
    PATCH_RANGES = resolve_patch_ranges(sym)
    if "pad_font" not in sym:
        sys.exit("C-BIOS has no label 'pad_font' (cbios/src/main.asm, before `ds $1bbf - $`)")
    ISLAND_RANGES = (ISLAND_RANGES[0], (sym["pad_font"], 0x1BBF), ISLAND_RANGES[2])
    basic = open(sys.argv[2], "rb").read()
    out = sys.argv[3]
    islands = open(sys.argv[4], "rb").read() if len(sys.argv) == 5 else None
    merged = build(repacked, basic, islands)
    open(out, "wb").write(merged)
    print(f"wrote {out}: {len(merged)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
