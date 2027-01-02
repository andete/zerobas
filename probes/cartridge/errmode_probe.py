#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When an error or a break in a graphics screen brings the text screen back: the screen mode at each published hook on the way.

CLEAN-ROOM: own programs; at the published hooks the screen mode (SCRMOD), the stack against SAVSTK, and A and DE. No ROM byte is read.

    python3 probes/cartridge/errmode_probe.py --record              measure the originals into the .out
    python3 probes/cartridge/errmode_probe.py --check MACHINE ...    compare with the .out
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "errmode_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
CASES = ["ERROR5", "SCREEN2:ERROR5", "SCREEN3:ERROR5", "SCREEN1:ERROR5", "SCREEN2:PSET(9,9):ERROR5", "SCREEN2:STOP", "SCREEN3:STOP",
         "SCREEN2:PRINT\"A\";:ERROR5", "SCREEN2:END"]
MSX2 = ["SCREEN5:ERROR5", "SCREEN5:STOP"]
HOOKS = {"ERRO": 0xFFB1, "TOTE": 0xFDBD, "STKE": 0xFEDA, "ERRP": 0xFEFD, "ERRF": 0xFF02, "MAIN": 0xFF0C}
TCL = """set on 0; proc w {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc hk {n} { if {$::on} { set d [expr {([reg SP] - [w 0xF6B1])}]; if {$n eq {ERRP}} { append n " A[reg A] D[expr {[reg DE] >> 8}] E[expr {[reg DE] & 255}]" }
  if {$n in {ERRF} || [string match ERRP* $n]} { append n " S$d" }; mr_note "$n m[debug read memory 0xFCAF]," } }
"""


def read(m):
    before = TCL + "".join("debug set_bp 0x%04X {} {hk %s}\n" % (v, k) for k, v in HOOKS.items())
    cases = CASES + (MSX2 if not re.search("VG_8020|CF-3300|MSX1", m) else [])
    lines = []
    for case in cases:
        lines += ["SCREEN0", "NEW", "10 " + case, "!set on 1", "RUN", "!set on 0; mr_note |"]
    got = msxrun.session(m, lines, before=before)
    # the hooks from the program's start on: RUN's own H.STKE comes first; the prompt's H.MAIN ends it
    rows = [" ".join(x.split()) for x in got.notes.split("|")[:-1]]
    return dict(zip(cases, rows)) if len(rows) == len(cases) else {"-": got.messages[-300:]}


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = {tuple(ln.split("\t")[:2]): ln.rstrip("\n").split("\t")[2] for ln in open(OUT) if ln.count("\t") == 2}
        bad = n = 0
        with ThreadPoolExecutor(4) as ex:
            for m, got in zip(a[1:], ex.map(read, a[1:])):
                g = "MSX1" if "MSX1" in m or "8020" in m else "MSX2"
                for c in [c for h, c in want if h == g]:
                    n += 1
                    if got.get(c) != want[g, c]:
                        bad += 1
                        print(f"  DIFF {m} {c}\n    original {want[g, c]}\n    ours     {got.get(c) or got}")
        print(f"errmode: {n - bad} of {n} as the originals")
        return 1 if bad or not n else 0
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(REFS, ex.map(read, REFS)))
    text = ["# command: python3 probes/cartridge/errmode_probe.py --record", "# at each hook: m = SCRMOD, S = SP - SAVSTK; machines: " + " ".join(REFS)]
    for g, ms in (("MSX1", REFS[:2]), ("MSX2", REFS[2:])):
        for c in got[ms[0]]:
            rows = {got[m].get(c, str(got[m])) for m in ms}
            text += [f"{g}\t{c}\t{r}" for r in sorted(rows)]
    if a == ["--record"]:
        open(OUT, "w").write("\n".join(text) + "\n")
    print("\n".join(text))


if __name__ == "__main__":
    sys.exit(main())
