#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""The RAM cells and constants of BASIC that the disk ROM uses, from the main ROM's symbol file -> disk/basic-resident-abi.inc.

The disk ROM includes that file, so a cell that moves in basic/sysvars.inc moves for both. No code address is in it: the disk
ROM calls BASIC at MS-BASIC's published addresses and through the hooks, so one disk ROM serves every generation and every
BASIC (docs/disk/disk-code-home.md); tools/check_dead_code.py refuses a code label here.

    python3 tools/gen_resident_abi.py build/basic-reloc.sym disk/basic-resident-abi.inc            write it
    python3 tools/gen_resident_abi.py --check build/basic-reloc.sym disk/basic-resident-abi.inc    does it agree with the build?
"""
from __future__ import annotations

import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ram_map  # noqa: E402
from asmsrc import load_syms  # noqa: E402

NAMES = [
    "ZB_HOST",
    "ZB_HOST_SIG",
    "ONEFLG",
    "DISK_FCB_NAME",
    "FILES_HIT",
    "FILES_OP",
    "FAC",
    "FACTYP",
    "FSECTOR_BUF",
    "FWBUF",
    "DISKOP_ERR",
    "TXTTAB",
    "TXTMAX_NODISK",
    "DISKSLOT_OK",
    "COPY_SRC",
    "LPTPOS",
    "FCH_RECLENS",
    "GP_RECNO",
    "GP_FLAGS",
    "GP_RECLEN",
    "LRSET_JUST",
    "FLD_CUROFF",
    "FLD_END",
    "LINEBUF",
]

HEAD = """; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; GENERATED FILE -- do not hand-edit. Produced by tools/gen_resident_abi.py
; from build/basic-reloc.sym (Makefile rule) on every build: BASIC's RAM cells
; and constants that the disk ROM uses.
;
; Clean-room: every value below is an address inside THIS project's own
; work area, read out of our own build's symbol file. Nothing here is derived
; from a disassembly or byte-copy of any reference ROM.

"""

_ORIGIN_EQU = re.compile(r"^([A-Za-z_]\w*)\s+equ\s+[^;]*;\s*(.+?)\s*$",
                         re.IGNORECASE)


def _scrape_origin():
    """name -> the source comment on its `equ` line. First declaration wins,
    matching the assembler's own view."""
    out = {}
    cbios = ram_map.cbios_defs()
    for pat in ("basic/*.inc", "basic/*.asm"):
        for p in sorted(glob.glob(pat)):
            try:
                lines = open(p).readlines()
            except OSError:
                continue
            for ln in lines:
                m = _ORIGIN_EQU.match(ln.rstrip("\n"))
                if m:
                    out.setdefault(m.group(1), m.group(2))
                    continue
                # BASIC's note on a cell C-BIOS defines: `; NAME: note` (tools/ram_map.py NOTE).
                n = ram_map.NOTE.match(ln.rstrip("\n"))
                if n and n.group(2) and n.group(1) in cbios:
                    out.setdefault(n.group(1), n.group(2).strip())
    return out


def generate(sym_path: str) -> str:
    syms = load_syms(sym_path)
    missing = [n for n in NAMES if n not in syms]
    if missing:
        raise SystemExit(f"FAIL: gen_resident_abi.py: not in {sym_path}: {', '.join(missing)}")
    notes = _scrape_origin()
    # A leading 0, as in pasmo's own symbol file: a value that starts with A-F must not read as a name. The comment comes along
    # because its `(N)` is the cell's width, which tools/ram_map.py reads.
    return HEAD + "".join(f"{n} equ 0{syms[n]:04X}H" + (f"   ; {notes[n]}" if notes.get(n) else "") + "\n" for n in NAMES)


def main() -> int:
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    if len(args) - check != 2:
        sys.exit(__doc__)
    sym, out = args[check:]
    text = generate(sym)
    if check:
        if not os.path.exists(out) or open(out).read() != text:
            print(f"FAIL: {out} is STALE: it does not agree with {sym}. `make disk` writes it again.", file=sys.stderr)
            return 1
        print(f"OK: {out} agrees with {sym} ({len(NAMES)} names)")
        return 0
    with open(out, "w") as fh:
        fh.write(text)
    print(f"wrote {out}: {len(NAMES)} names (from {sym})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
