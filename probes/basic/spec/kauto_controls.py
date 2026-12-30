#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kauto_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kauto_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kauto_model as M  # noqa: E402

CONTROLS = {
    "AUTO": [("R-AUTO-NUMBERS", "an absent start is 10 with a comma too", "comma-start-10"),
             ("R-AUTO-NUMBERS", "AUTO n keeps the last step", "step-kept"),
             ("R-AUTO-LASTSTEP", "a comma without a step means 10", "comma-step-10"),
             ("R-AUTO-STAR", "no * for a line that exists", "no-star"),
             ("R-AUTO-STAR", "Return alone deletes the line", "empty-deletes"),
             ("R-AUTO-RETYPED", "a number typed over it does not count", "number-fixed"),
             ("R-AUTO-ERROR", "an error ends AUTO", "error-ends-auto"),
             ("R-AUTO-END", "Ok after CTRL+STOP", "break-ok"),
             ("R-AUTO-END", "it goes on past 65529", "no-end"),
             ("R-AUTO-LINE", "the rest of the line runs", "auto-goes-on"),
             ("R-AUTO-VARS", "a stored line keeps the variables", "auto-keeps-vars"),
             ("R-AUTO-ERRORS", "a step of 0 is accepted", "step-0-ok")],
    "LLIST": [("R-LLIST-RANGE", "LLIST n prints from n to the end", "from-n-on"),
              ("R-LLIST-PAPER", "a line is broken after 80 characters", "llist-wraps"),
              ("R-LLIST-PAPER", "it goes on behind what was printed", "llist-same-line"),
              ("R-LLIST-PAPER", "the listing is on the screen", "llist-to-screen"),
              ("R-LLIST-LINE", "the rest of the line runs", "llist-goes-on"),
              ("R-LLIST-WAIT", "CTRL+STOP ends it without an error", "llist-stop-silent"),
              ("R-LLIST-ERRORS", "a comma separates the range's ends", "comma-separates")],
}


def main():
    rc = 0
    for kw, controls in CONTROLS.items():
        cases, rules = M.load(kw)["ref"], {r.id: r for r in M.rules(kw)}
        for rid, what, alt in controls:
            hit = [c for c in cases if rules[rid].select(c)]
            wrong = [c.id for c in hit if not M.ok(c, frozenset([alt]))]
            print(f"{rid:16s} {what:42s} FALSE on {len(wrong):2d} of {len(hit):<2d}{'  e.g. ' + wrong[0] if wrong else '  <-- NO CASE AGAINST IT'}")
            rc |= not wrong
        for rid in sorted(set(rules) - {rid for rid, _, _ in controls}):
            print(f"{rid:16s} 🔴 NO CONTROL OF ITS OWN")
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
