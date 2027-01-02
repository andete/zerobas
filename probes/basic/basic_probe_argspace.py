#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""argspace-acceptance (D-ARGSPACE): blanks where a statement or a function reads its arguments.
A space after `(` or `,` (or SPRITE$'s `=`) in front of a string function's STRING argument is
ignored, as on the VG-8020; so is one in front of the comma of a list (`ON 2 GOTO 80 , 70`), while
the `(` of STRIG(n) ON and of MID$(a$,n)= must stand right behind the word (probes/basic/blankcomma_measure.bas).
And which numbers DRAW's and PLAY's letters take: C and A go by the number's low byte, C257 is C1 (probes/basic/mclrange_measure.bas).
And which negative arguments EXP answers with 0 and which with Overflow (probes/basic/expneg_measure.bas).

Found 2026-10-31 by a D-REREAD batch 7 reviewer and measured the same day
(evidence/argspace_run.out, evidence/argspace_sprite_probe.py@3934b4f4d): zerobas raised
Type mismatch for `STRING$(2, "AB")`, `LEFT$( "ABCDE",2)` and relatives, because
three sites stepped past the delimiter with `inc hl`, which skips nothing. The
program prints each answer and ends; both zerobas targets against the VG-8020,
row for row.

Clean-room: typed keys in; the printer port out.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "programs"))
import run_programs                                  # noqa: E402

PROGS = (("argspace", "probes/basic/argspace_measure.bas", 8),
         ("blankcomma", "probes/basic/blankcomma_measure.bas", 23),
         ("mclrange", "probes/basic/mclrange_measure.bas", 85),
         ("expneg", "probes/basic/expneg_measure.bas", 104))


def one(name, prog, rows):
    bad = 0
    text = open(os.path.join(REPO, prog)).read()
    ref = run_programs.run(run_programs.REF, name, text)
    rl = ref[1].replace("\r", "").splitlines()
    print(f"{prog}\n  {run_programs.REF:30} {ref[0]}  {len(rl)} rows")
    for r in rl:
        print(f"      {r!r}")
    if len(rl) != rows:
        print(f"  the reference printed {len(rl)} rows, not {rows}: the program did not run as written")
        bad += 1
    for m in run_programs.ZB:
        zb = run_programs.run(m, name, text)
        zl = zb[1].replace("\r", "").splitlines()
        diff = [(a, b) for a, b in zip(rl, zl) if a != b]
        ok = len(rl) == rows and zl == rl and zb[0].split()[0] == "ENDED"
        bad += not ok
        print(f"  {m:30} {zb[0]}  {len(diff)} differ  {'SAME' if ok else 'DIVERGES'}")
        for a, b in diff:
            print(f"      ref {a!r}  zb {b!r}")
    return bad


def main():
    bad = sum(one(*p) for p in PROGS)
    print(f"\n{'PASS' if not bad else 'FAIL'}: arguments are read as on the VG-8020")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
