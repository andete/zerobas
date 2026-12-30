#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kspr_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kspr_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kspr_model as M  # noqa: E402
import kmem_controls  # noqa: E402

CONTROLS = {
    "SPRITE": {"SET": [("a shorter string is not filled up", "not-padded")], "GET": [("the zeros at the end are left out", "reads-short")], "BEYOND": [("nothing goes past the table", "stays-inside")],
               "SIZE": [("SCREEN without a size sets it to 0", "size-goes"), ("SCREEN clears the x too", "x-goes"), ("SCREEN always clears the shapes", "shapes-go")],
               "PLACE": [("the place is kept on the screen", "clips"), ("a negative x is not moved", "no-shift"), ("STEP is absolute", "step-is-absolute")], "LEFT": [("a place left out is put back", "forgets"), ("a missing value is error 2", "missing-is-syntax")],
               "PATTERN": [("up to 255 for the large ones too", "pattern-255"), ("the number is stored as it is", "pattern-as-is")], "MODE": [("SCREEN 0 takes them", "any-mode")], "STATE": [("STOP makes it 2", "stop-alone")],
               "EVENT": [("it runs once", "once"), ("STOP alone remembers", "stop-remembers"), ("it runs right behind SPRITE ON", "at-once")], "NUMBER": [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")],
               "FORM": [("the brackets may be left out", "no-brackets"), ("a missing value is error 2", "missing-is-syntax")], "ORDER": [("the first number is checked last", "late")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
