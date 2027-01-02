#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""playeq-acceptance (D-PLAYEQ): PLAY takes `=name;` for a command's number.

Found by the program ladder's L3_turtle: `PLAY "T=T;O4XM$;"` was ERR 5 here.
Measured (evidence/playeq_measure.out): T V N O L S M R take `=name;`, a note
does not; the value is cut as CINT cuts and past an int16 is 6; an undefined
name is 0, a string 13, a missing `;` 5, spaces are skipped, a literal or `(` is
5. Thirty rows, each PLAY's error code; `O=X9;` / `O=X8;` and `T=Y1;` / `T=Y2;`
prove the VALUE is read (9 and 31 are out of range). An array element
(`V=I%(1);`) is not a row: D-PLAYEQARR.
One program, probes/basic/playeq_probe.bas; both zerobas targets against the
VG-8020.

A second one, probes/basic/playnlen_probe.bas: `N` and its number may be followed by a
length once a `;` has ended the number (`N40;8`, `N=A;4.`), as a note letter's
number is one. Each row is PLAY's error code, or `plays` and 1 when it lasts more
than 9 ticks. Measured: evidence/playnlen_measure.out.

Clean-room: typed keys and a tape in; the printer port out.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "programs"))
import run_programs                                  # noqa: E402

PROGS = [("playeq", "probes/basic/playeq_probe.bas", 31), ("playnlen", "probes/basic/playnlen_probe.bas", 34)]


def compare(name, prog, rows):
    text = open(os.path.join(REPO, prog)).read()
    ref = run_programs.run(run_programs.REF, name, text)
    rl = ref[1].replace("\r", "").splitlines()
    print(f"{name}: {run_programs.REF:30} {ref[0]}  {len(rl)} rows")
    bad = 0
    for m in run_programs.ZB:
        zb = run_programs.run(m, name, text)
        zl = zb[1].replace("\r", "").splitlines()
        diff = [(a, b) for a, b in zip(rl, zl) if a != b]
        ok = len(rl) == rows and zl == rl
        bad += not ok
        print(f"{name}: {m:30} {zb[0]}  {len(zl)} rows, {len(diff)} differ  {'SAME' if ok else 'DIVERGES'}")
        for a, b in diff:
            print(f"      ref {a!r}  zb {b!r}")
    return bad


def main():
    bad = sum(compare(*p) for p in PROGS)
    print(f"\n{'PASS' if not bad else 'FAIL'}: PLAY takes =name; and a length after N's number as on the VG-8020")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
