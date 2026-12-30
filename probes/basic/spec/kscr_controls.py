#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kscr_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kscr_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kscr_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")]
DUMMY = [("it has to be a number", "number-only")]
CALL = [("the brackets may be left out", "no-brackets")]
CONTROLS = {
    "LOCATE": {"PLACE": [("the cursor moves on a drawing screen too", "moves-in-drawing"), ("the function keys do not count", "no-key-line")],
               "SWITCH": [("the switch is kept as it is given", "switch-raw")], "NUMBER": NUMBER,
               "FORM": [("a missing value is error 2", "missing-is-syntax"), ("the end is looked at first", "end-first")], "ORDER": [("the numbers are checked last", "checks-late")]},
    "CSRLIN": {"ROW": [("the first row is 1", "from-1"), ("the function keys do not count", "no-key-line")], "FORM": [("it may have an argument", "takes-brackets")]},
    "POS": {"COLUMN": [("CLS makes it 0", "cls-resets")], "ARGUMENT": DUMMY, "FORM": CALL},
    "LPOS": {"COLUMN": [("every code counts", "control-counts")], "ARGUMENT": DUMMY, "FORM": CALL},
    "WIDTH": {"SIZE": [("the same width clears the screen too", "same-clears"), ("POS(0) is 0 on a drawing screen too", "drawing-resets"), ("one width for all modes", "one-width")], "NUMBER": NUMBER,
              "FORM": [("the end is looked at first", "end-first")]},
    "CLS": {"CLEAR": [("the cursor moves on a drawing screen too", "moves-in-drawing"), ("POS(0) becomes 0", "cls-resets")], "FORM": [("the screen is cleared first", "clears-first")]},
    "COLOR": {"SET": [("SCREEN 0 shows the border's colour", "border-in-text")], "NUMBER": NUMBER, "FORM": [("every comma needs a colour", "comma-missing")],
              "ORDER": [("the numbers are checked last", "checks-late")]},
    "SCREEN": {"MODE": [("one width for all modes", "one-width"), ("the cursor moves on a drawing screen too", "moves-in-drawing")], "OPTIONS": [("the size is 0 in a new mode", "size-lost")], "NUMBER": NUMBER,
               "FORM": [("a missing value is error 2", "missing-is-syntax")], "ORDER": [("the mode is set last", "mode-late")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
