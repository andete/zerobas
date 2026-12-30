#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kmem_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kmem_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model as M  # noqa: E402

ADDRESS = [("a number of 32768 and more is refused", "signed-address"), ("any number is taken modulo 65536", "any-address"), ("a fraction is rounded", "rounds"),
           ("a fraction is rounded down", "rounds-down")]
PORT = ADDRESS[:2]
VRAM = [("the address wraps at 16384", "vram-wraps"), ("a number past 32767 is error 5", "one-error"), ("a fraction is rounded", "rounds")]
VALUE = [("the value wraps at 256", "byte-wraps"), ("a number past 32767 is error 5", "one-error"), ("a fraction is rounded", "rounds")]
FUNCTION = [("the brackets can be left out", "no-brackets")]
STATEMENT = [("a missing value is error 2", "missing-is-syntax"), ("a third argument is seen before the byte goes out", "end-first")]
ORDER = [("the value is worked out first", "address-checked-late")]
CONTROLS = {
    "PEEK": {"READ": [("the byte is signed", "signed-byte")], "ADDRESS": ADDRESS, "FORM": FUNCTION},
    "POKE": {"ADDRESS": ADDRESS, "VALUE": VALUE, "FORM": STATEMENT, "ORDER": ORDER},
    "INP": {"READ": [("the byte is signed", "signed-byte")], "PORT": PORT, "FORM": FUNCTION},
    "OUT": {"PORT": PORT, "VALUE": VALUE, "FORM": STATEMENT, "ORDER": ORDER},
    "WAIT": {"TEST": [("x is not used", "no-xor"), ("all bits of m have to be there", "all-bits")], "PORT": PORT, "VALUE": VALUE[:2],
             "FORM": [("a missing value is error 2", "missing-is-syntax")], "ORDER": [("m is checked after x is worked out", "checks-together")]},
    "VPEEK": {"READ": [("the byte is signed", "signed-byte")], "ADDRESS": VRAM, "FORM": FUNCTION},
    "VPOKE": {"ADDRESS": VRAM, "VALUE": VALUE, "FORM": STATEMENT, "ORDER": ORDER},
}


def main(table=CONTROLS, M=M):
    rc = 0
    for kw, laws in table.items():
        cases, rules = M.load(kw)["ref"], {r.id: r for r in M.rules(kw)}
        for law, controls in laws.items():
            rid = f"R-{kw}-{law}"
            hit = [c for c in cases if rules[rid].select(c)]
            for what, alt in controls:
                wrong = [c.id for c in hit if not M.ok(c, frozenset([alt]))]
                print(f"{rid:16s} {what:50s} FALSE on {len(wrong):2d} of {len(hit):<2d}{'  e.g. ' + wrong[0] if wrong else '  <-- NO CASE AGAINST IT'}")
                rc |= not wrong
        for rid in sorted(set(rules) - {f"R-{kw}-{law}" for law, c in laws.items() if c}):
            print(f"{rid:16s} 🔴 NO CONTROL OF ITS OWN")
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
