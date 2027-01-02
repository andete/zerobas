#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BASIC's $4601 called by a program with a text in RAM: what runs, what is shown, and whether the call comes back.

CLEAN-ROOM: our own machine code at $C000 (LD HL,$C100 / CALL $4601 / a mark in $C0FF) on the originals and on ours; the answer is the
screen and that mark.

  python3 probes/cartridge/newsttcall_probe.py --record     the originals -> evidence/newsttcall_probe.out
  python3 probes/cartridge/newsttcall_probe.py --check [OURS ...]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "newsttcall_probe.out")
REFS = ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSXTR_JP_DISK"]
CODE = [0x21, 0x00, 0xC1, 0xCD, 0x01, 0x46, 0x3E, 1, 0x32, 0xFF, 0xC0, 0xC9]
# The texts, in tokens
TEXTS = {":X=5": b":X\xEF\x16", ":X=5:X=6": b":X\xEF\x16:X\xEF\x17", ":REM": b":\x8F", "nothing": b"", ":END": b":\x81", ":)": b":)",
         ":CALL NONAME": b":\xCANONAME", ":GOTO 40": b":\x89 \x0E\x28\x00", ":GOSUB 50:X=7": b":\x8D \x0E\x32\x00:X\xEF\x18"}


def case(job):
    machine, text, how = job
    lines = ["CLEAR 200,&HBFFF", "DEFUSR=&HC000"]
    for at, data in (0xC000, CODE), (0xC0FF, [0]), (0xC100, TEXTS[text] + bytes(4)):
        lines += [f"POKE &H{at + i:X},{b}" for i, b in enumerate(data)]
    lines += ["10 X=0", "20 A=USR(0)", '30 PRINT"back":END', '40 PRINT"line 40":END', '50 PRINT"line 50":RETURN', "CLS",
              "RUN" if how == "RUN" else "A=USR(0)", 'PRINT"mark";PEEK(&HC0FF);X']
    s = msxrun.session(machine, lines, limit=90, silent=5)
    rows = [r.strip() for r in (s.screens[-1] if s.screens else [])]
    if how not in rows:
        return f"{how}, {text}: no answer"
    rows = [r for r in rows[rows.index(how) + 1:] if r and not r.startswith(("PRINT", "color"))]
    return f"{how}, {text}: " + " | ".join(rows)


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    cases = [(t, h) for h in ("RUN", "A=USR(0)") for t in TEXTS]
    with ThreadPoolExecutor(6) as ex:
        rows = list(ex.map(case, [(m, *c) for m in machines for c in cases]))
    got = {m: rows[k * len(cases):(k + 1) * len(cases)] for k, m in enumerate(machines)}
    if record:
        bad = [f"{m}: {a}  /  {b}" for m in machines for a, b in zip(got[machines[0]], got[m]) if a != b or "mark" not in b]
        if bad:
            print(*bad, "REFUSED: no answer, or the originals differ", sep="\n")
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/newsttcall_probe.py --record\n# the same on: " + ", ".join(machines)
                    + "\n# mark 0: the call did not come back; behind it X\n" + "\n".join(got[machines[0]]) + "\n")
        print(open(OUT).read())
        return 0
    want = [x.rstrip("\n") for x in open(OUT) if not x.startswith("#")]
    bad = [f"{m}: want {w}, got {g}" for m in machines for w, g in zip(want, got[m]) if w != g]
    print(*bad, f"newsttcall: {len(rows) - len(bad)} of {len(rows)} as the originals", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
