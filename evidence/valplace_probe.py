#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""VAL inside an expression: does reading its number in place leave the pending left operand alone?

CLEAN-ROOM: typed BASIC, compared by what it prints.

    python3 -u evidence/valplace_probe.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import omsx_repl  # noqa: E402

E = ['1+VAL("2.5")','2.5+VAL("7")','VAL("1.5")*VAL("-2")','VAL("12345678")-VAL("1.25")','1.5#+VAL("99999")','VAL("32768")','VAL("-32768")','VAL("-0.0")','VAL("1E-65")','VAL("1D3")','VAL("7%")','VAL("70000%")','VAL("1E99")','VAL(" - 1 2.5 E 1")','VAL("123456789012345678")','VAL(".")','VAL("-.5")','LEN(STR$(VAL("1.5#")))','VAL("5")+VAL("&HFF")','(3>VAL("2.9"))','VAL("40000")\\VAL("7")','-VAL("9999995!")','1/VAL("3")','2^VAL("10")','VAL("0.00001")','VAL("12345")','VAL("99999.5")+1.25']

cases = [("direct", ["PRINT " + e]) for e in E]
got = []
for m in ("Philips_VG_8020", "zerobas_MSX1_EU"):
    out = omsx_repl.run_cases(m, cases, batch=True)
    got.append([" ".join((r or "").split()).replace("ZB", "Ok").split("PRINT ", 1)[-1][-60:] for r in out])
for e, a, b in zip(E, *got):
    print(f"{'SAME' if a == b and a else 'DIFF'} {e:34} | {a} | {b}")
