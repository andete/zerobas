#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BASICROM gate: a BASIC-PROGRAM CARTRIDGE runs at boot, and a program's
`$0D` line POINTERS are followed -- against the VG-8020, on BOTH machines.
`make basicrom-acceptance`.

🏗️ OUR OWN CARTRIDGES ONLY (Joost, 2026-10-12: a third-party ROM is run, never
decompiled, never in a permanent test). Each image is built here, at run time, to
the PUBLISHED cartridge header format -- `AB`, INIT / STATEMENT / DEVICE = 0,
TEXT = $8010 -- around a program tokenised by our own crunch
(probes/disk/bas_tokenise.py), linked for TXTTAB = TEXT + 1 (the VG-8020's value).

  boot     the program's first line records SCRMOD and LINLEN (the reference runs
           a cartridge in SCREEN 1 at width 29, and with a disk drive in SCREEN 0 at 37), then prints TXTTAB and VARTAB
           (TEXT + 1 and $C000), a variable and a string; after END, LIST and a
           probe line are typed.
  lptr     every line reference in the program is a `$0D` POINTER (the form the
           reference leaves after a jump has run: the address one byte before the
           target line), not a `$0E` number: GOSUB, GOTO, IF ... THEN, ON ... GOSUB.
           zerobas raised Syntax error on the first one. (RESTORE is NOT one: the
           VG-8020 answers a RESTORE pointer with Undefined line number.)
  init     a cartridge at $8000 with INIT, STATEMENT and DEVICE words: its INIT runs (a byte
           in RAM), and SLTATR, the published table, says which words it has.
  call     two cartridges with a STATEMENT word, at $4000 in slot 1 and at $8000 in slot 2:
           each `CALL name` goes to the one that knows it, whatever stands behind it on the
           line runs, and a name nobody knows is a Syntax error.

Prediction (2026-10-12, after the fix): both SAME on both builds.
Clean room: our own images, typed BASIC, the screen.
"""
from __future__ import annotations

import os
import re
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
os.environ.setdefault("ZEROBAS_REFCACHE", "0")   # the image is built per run: no cache
import omsx_repl  # noqa: E402
import bas_tokenise  # noqa: E402

REF = "Philips_VG_8020"
# With a disk ROM the program starts on the start-up screen instead: the VG-8020 with an NMS 1200 does it so.
REF_DISK = "REF_VG_8020_NMS_1200"
OURS = ("zerobas_MSX1_EU", "zerobas_MSX1_EU_DISK")
TEXT = 0x8010

BOOT = [(5, "M=PEEK(&HFCAF):W=PEEK(&HF3B0):SCREEN 0"),
        (10, 'PRINT "ZBROM";M;W'),
        (20, "PRINT PEEK(&HF676)+256*PEEK(&HF677);PEEK(&HF6C2)+256*PEEK(&HF6C3)"),
        (30, 'A=5:B$="X":PRINT A;B$'),
        (40, "END")]
LPTR = [(5, "SCREEN 0"),
        (10, "GOSUB 200"),
        (20, "GOTO 40"),
        (30, 'PRINT "NO"'),
        (40, "I=2:ON I GOSUB 210,220"),
        (50, "IF I=2 THEN 70"),
        (60, 'PRINT "NO2"'),
        (70, "PRINT D"),
        (80, "END"),
        (200, 'PRINT "A";:RETURN'),
        (210, 'PRINT "X";:RETURN'),
        (220, 'PRINT "B";:RETURN')]


def build(path, program, pointers=False):
    base = TEXT + 1
    body = bytearray(bas_tokenise.make_multiline_program(program, base))
    if pointers:
        # each line's address, then every `$0E lo hi` naming a line -> `$0D ptr`
        addr, at, lines = base, 0, {}
        while True:
            link = body[at] | body[at + 1] << 8
            if link == 0:
                break
            lines[body[at + 2] | body[at + 3] << 8] = addr
            at, addr = link - base, link
        i, done = 0, 0
        while i < len(body) - 2:
            if body[i] == 0x0E:
                n = body[i + 1] | body[i + 2] << 8
                if n in lines:
                    body[i] = 0x0D
                    body[i + 1:i + 3] = struct.pack("<H", lines[n] - 1)
                    i += 3
                    done += 1
                    continue
            i += 1
        if done != pointers:
            raise SystemExit(f"rewrote {done} line references, expected {pointers} -- "
                             "the image is not the one the case claims")
    img = bytearray(b"\xff" * 0x4000)
    img[0:16] = b"AB" + bytes(6) + struct.pack("<H", TEXT) + bytes(6)
    img[TEXT - 0x8000] = 0
    img[TEXT - 0x8000 + 1:TEXT - 0x8000 + 1 + len(body)] = body
    open(path, "wb").write(bytes(img))


def rom_image(path, base, init=b"", first="", device=False):
    """A cartridge at `base` with INIT code, and a STATEMENT handler for the names that begin with `first`."""
    # CHPUT a `!`, then HL past the arguments. Any other name: CF = 1.
    handler = (bytes([0x3A, 0x89, 0xFD, 0xFE, ord(first or "?"), 0x28, 0x02, 0x37, 0xC9, 0x3E, ord("!"), 0xCD, 0xA2, 0x00])
               + bytes([0x7E, 0xB7, 0xC8, 0xFE, ord(":"), 0xC8, 0x23, 0x18, 0xF7]))
    img = bytearray(b"\xff" * 0x4000)
    img[0:16] = b"AB" + struct.pack("<HHHH", base + 0x10 if init else 0, base + 0x20 if first else 0,
                                    base + 0x20 if device else 0, 0) + bytes(6)
    img[0x10:0x10 + len(init)] = init
    img[0x20:0x20 + len(handler)] = handler
    open(path, "wb").write(bytes(img))
    return f"insert {{{path}}} -romtype Normal{base:04X}"


def run(machine, rom, typed):
    slots = [rom] if isinstance(rom, str) else rom
    raw = omsx_repl.run_cases(machine, [("direct", typed)], batch=False, reset=("",),
                              run_gap=8.0, prologue=(*(f"cart{c} {r}" for c, r in zip("ab", slots)), "reset"))[0] or ""
    flat = raw.replace("\n", "")
    rows = [flat[i:i + 40].strip() for i in range(0, len(flat), 40) if flat[i:i + 40].strip()]
    # the prompt is "ZB" on zerobas by design, "Ok" on the reference: not compared
    rows = [r for r in rows if r not in ("Ok", "ZB") and not r.startswith("color")]
    if not isinstance(rom, str) and typed[0] in rows:       # these boot to the prompt: without the title
        rows = rows[rows.index(typed[0]):]
    return rows


CASES = {
    "boot": (BOOT, 0, ["LIST", "PRINT PEEK(&HF676)+256*PEEK(&HF677)"]),
    # GOSUB, GOTO, ON (x2), THEN. NOT RESTORE: given a $0D the VG-8020 raises
    # "Undefined line number" (the first run of this gate) -- it never makes one
    # there, its jump-time conversion rewrites jumps only.
    "lptr": (LPTR, 5, []),
}
# SLTATR's entries of slots 1 and 2 (a disk ROM has its own, in slot 3)
TABLE = 'FOR I=16 TO 47:P=PEEK(-823+I):PRINT MID$(STR$(I)+STR$(P)+" ",1,-8*(P>0));:NEXT'
ROMS = {
    "init": ([(0x8000, dict(init=bytes([0x21, 0x00, 0xC0, 0x36, 0x77, 0xC9]), first="H", device=True))],
             ["PRINT PEEK(&HC000)", TABLE]),
    "call": ([(0x4000, dict(first="H")), (0x8000, dict(first="Q"))],
             ['CALL HELLO:PRINT "N"', 'CALL QQ(1,2):PRINT "M"', "_HI", "CALL ZZ", TABLE]),
}


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="zb_basicrom_gate_")
    bad = 0
    jobs = []
    for name, (prog, ptrs, typed) in CASES.items():
        path = os.path.join(tmp, f"{name}.rom")
        build(path, prog, ptrs)
        jobs.append((name, f"{{{path}}}", typed))
    for name, (images, typed) in ROMS.items():
        jobs.append((name, [rom_image(os.path.join(tmp, f"{name}{i}.rom"), base, **kw)
                            for i, (base, kw) in enumerate(images)], typed))
    for name, rom, typed in jobs:
        ref = {m: run(m, rom, typed) for m in ((REF, REF_DISK) if name == "boot" else (REF,))}
        for m, rows in ref.items():
            if not rows:
                print(f"{name:5s} INSTRUMENT FAULT: {m} gave no reading")
                return 2
            print(f"{name:5s} {m} {rows}", flush=True)
        for m in OURS:
            got = run(m, rom, typed)
            same = got == ref.get(REF_DISK if m.endswith("_DISK") else REF, ref[REF])
            bad += not same
            print(f"{name:5s} {m:30s} {'SAME' if same else 'DIVERGES ' + str(got)}",
                  flush=True)
    print("-------------------")
    print("basicrom gate:", "PASS" if not bad else f"FAIL ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
