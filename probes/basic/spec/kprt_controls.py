#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kprt_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kprt_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kprt_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")]
VALUE = [("no blank behind a number", "no-blank")]
JOIN = [("items need a separator", "needs-separator")]
PLACE = [("TAB(n) writes n blanks", "tab-is-spc"), ("TAB( at the end ends the line", "gap-ends")]
MISSING = [("a missing value is error 2", "missing-is-syntax")]
CONTROLS = {
    "PRINT": {"VALUE": [("1E+14 is written in full", "long-numbers")], "JOIN": JOIN, "ZONE": [("the last zone goes on in the next line", "zones-wrap")], "PLACE": [*PLACE, ("CLS sets the column to 0", "cls-resets")],
              "WRAP": [("a number goes on in the next line as a text does", "numbers-wrap")], "NUMBER": NUMBER, "FORM": MISSING,
              "USING": [("a half goes to the even digit", "half-even"), ("no mark for a number that is too wide", "no-percent"), ("no column for the sign", "no-sign-column")],
              "TEXT": [("a short text is not filled up", "no-blanks")], "BAD": MISSING},
    "LPRINT": {"VALUE": VALUE, "JOIN": JOIN, "ZONE": [("the paper is as wide as the screen", "paper-as-wide")], "PLACE": PLACE, "LINE": [("an error leaves the line open", "line-stays")], "FORM": MISSING,
               "USING": [("the line stays open after an error", "line-stays")]},
    "KEY": {"TEXT": [("16 characters are kept", "sixteen"), ("the old text goes away in full", "clears-the-rest"), ("the line shows it later", "waits")], "NUMBER": NUMBER,
            "LINE": [("a text gets a tenth of the WIDTH", "narrow")], "LIST": [("only the text itself is written", "list-short")], "FORM": [*MISSING, ("the end is looked at first", "end-first")],
            "ORDER": [("the number is checked last", "checks-late")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
