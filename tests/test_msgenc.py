# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: main's user-visible error messages are the exact literal text.

docs/spec-basic-msgenc-carve.md §7. The messages are plain NUL-terminated text.
The invariant: the bytes in the ROM image are the text the reference prints.
The emulator differentials cover a handful of them end-to-end (error-trap's
ERROR 23..26, fat-error's 'load error', arrays' 'Illegal function call'); this
is the cheap layer that covers all of them, including ones no acceptance row
prints.

The test reads the ROM image; it does not re-derive the expected text from the
source line that produced it. The expected strings are typed out independently,
so a mis-spelled `db`, a dropped letter, a stray baked CRLF or a leftover
phrase escape byte all fail here.

Falsified (spec §7): corrupt any string -- e.g. change "Syntax error" to
"Syntax errer" in basic/arrays.asm -- and that row fails. Leave a phrase escape
in (`db "Verify",1,0`) and the control-byte check fails.
"""

import os
import re
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

ROM = tp("zb_msgenc_reloc.rom")
SYM = tp("zb_msgenc_reloc.sym")
# basic/main.asm BASIC_ORG, the image offset origin, read from the source
LOW = int(re.search(r"^BASIC_ORG:\s+equ\s+\$([0-9A-Fa-f]+)",
                    open(os.path.join(ROOT, "basic", "main.asm")).read(), re.M).group(1), 16)

# The text every message must produce, typed independently of the `db` lines
# that encode them. Capitalisation is load-bearing: the arrays arc's §9.5 pins
# its four strings to the reference's capitalised wording, while the house
# strings are lowercase.
# Messages that are not main-resident are not decoded here: they are pinned,
# with their exact text, in tests/test_msgsub.py's EXPECT dict, which reads the
# sub-ROM image the same way. Moving a message between the two images means
# moving its row between the dicts in the same edit, or the assertion is lost.
EXPECT = {
    "err_illegal_fn":       "Illegal function call",
    "err_unprintable":      "Unprintable error",
    "err_io":               "load error",
    "err_verify":           "Verify error",
    "err_mem":              "Out of memory",
    # err_too_complex / err_out_of_str / err_subscript / err_redim are pinned in
    # tests/test_msgsub.py's EXPECT (codes 16/14/9/10).
    "msg_redo":             "?Redo from start",
    "msg_extra":            "?Extra ignored",
    "err_illegal_fn_arr":   "Illegal function call",
    "err_mem_arr":          "Out of memory",
    "err_syntax":           "Syntax error",
    "err_no_resume":        "No RESUME",
}

# The aliases must still resolve to the same address as their target (the
# dedup must not be undone).
ALIASES = {
    "err_stack":         "err_mem",
    "err_prog_mem":      "err_mem",
    "err_subrom_absent": "err_illegal_fn",
}


def build():
    r = subprocess.run(["pasmo", "--bin", "basic/main.asm", ROM, SYM],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("pasmo failed")
    # The image may start below the BASIC origin (C-BIOS-padding islands); cut
    # it with the build's own splitter so LOW-based offsets hold.
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "tools"))
    from split_islands import split
    return split(open(ROM, "rb").read())[0], load_syms(SYM)


def load_syms(path):
    """pasmo .sym rows look like `err_syntax\tEQU 03CDEH`."""
    syms = {}
    for ln in open(path):
        parts = ln.split()
        if len(parts) >= 3 and parts[1].upper() == "EQU":
            tok = parts[2].rstrip("Hh")
            try:
                syms[parts[0]] = int(tok, 16)
            except ValueError:
                pass
    return syms


def decode(rom, addr):
    """The message as print_msg_stopcr walks it: NUL-terminated plain text.

    Any byte below $20 is refused: a baked CR/LF (the printer emits the CRLF,
    it is never stored -- spec §4.2) or a leftover phrase escape.
    MSGESC_SUB (err_subhosted) is deliberately not in EXPECT.
    """
    out, at = [], addr - LOW
    while rom[at] != 0:
        b = rom[at]
        if b < 0x20:
            raise AssertionError(f"raw control byte {b} at ${addr:04X} "
                                 f"(a baked CR/LF, or a leftover phrase escape)")
        out.append(chr(b))
        at += 1
    return "".join(out)


def main():
    rom, syms = build()

    fails = []
    for lbl, want in sorted(EXPECT.items()):
        if lbl not in syms:
            fails.append(f"{lbl}: absent from the sym file")
            continue
        try:
            got = decode(rom, syms[lbl])
        except AssertionError as e:
            fails.append(f"{lbl}: {e}")
            print(f"FAIL  {lbl:22} {e}")
            continue
        ok = got == want
        print(f"{'PASS' if ok else 'FAIL'}  {lbl:22} {got!r}")
        if not ok:
            fails.append(f"{lbl}: got {got!r}, want {want!r}")

    for alias, target in sorted(ALIASES.items()):
        if syms.get(alias) != syms.get(target):
            fails.append(f"{alias} no longer aliases {target} "
                         f"(${syms.get(alias, 0):04X} vs ${syms.get(target, 0):04X})")
        else:
            print(f"PASS  alias {alias:20} == {target}")

    # err_overflow and err_linebuf_overflow must not share a blob. Measured on
    # both references, ERR 6 is `Overflow` (capital) and ERR 25 is `Line buffer
    # overflow` (lowercase tail), so one blob cannot spell both. Re-sharing
    # would save 9 B but print `Line buffer Overflow` for ERR 25; a carve hunt
    # that spots those 9 B would corrupt it silently. The check itself lives
    # sub-side (see the end of this function).

    # Absent-sub-ROM fall-through: err_subhosted is one byte (MSGESC_SUB) sited
    # so that err_unprintable is the very next byte. With no sub-ROM,
    # subrom_call returns CF=1 without calling and pm_sub resumes the decode
    # loop right there, so the machine prints `Unprintable error` instead of
    # nothing. This does not rest on "ERROR 12 cannot be typed without the
    # sub-ROM", which is false for a program loaded already-tokenised from tape
    # or disk. Relocating or tidying a one-byte string would break it and
    # nothing else in the tree would notice.
    subgap = syms["err_unprintable"] - syms["err_subhosted"]
    if subgap != 1:
        fails.append(
            f"err_unprintable is no longer the byte AFTER err_subhosted "
            f"(gap {subgap}, want 1). The absent-sub-ROM fall-through in "
            f"print_msg_stopcr's pm_sub arm now decodes whatever sits between "
            f"them -- see basic/interp.asm and docs/spec-basic-msgsub.md §3.1.")
    else:
        print("PASS  adjacent err_unprintable directly follows err_subhosted")
    # The byte err_subhosted holds must still be the one escape the decoder
    # dispatches on; a plain-text "tidy-up" would print a raw control character
    # instead of reaching the sub-ROM tenant.
    if rom[syms["err_subhosted"] - LOW] != syms["MSGESC_SUB"]:
        fails.append(f"err_subhosted no longer holds MSGESC_SUB "
                     f"({rom[syms['err_subhosted'] - LOW]} vs {syms['MSGESC_SUB']})")
    else:
        print("PASS  escape   err_subhosted is exactly MSGESC_SUB")

    # The independence check for err_overflow / err_linebuf_overflow lives in
    # tests/test_msgsub.py: both strings are sub-ROM em_table rows there, each
    # compared exactly, so a re-shared blob (ERR 25 as `Line buffer Overflow`)
    # fails there. The reason for the control is unchanged: the 9 B saving is
    # tempting and nothing else notices.

    if fails:
        print("\n" + "\n".join(fails))
        return 1
    print(f"\nALL {len(EXPECT)} messages are their literal text")
    return 0


if __name__ == "__main__":
    sys.exit(main())
