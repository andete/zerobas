#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kinp_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kinp_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kinp_model as M  # noqa: E402
import kmem_controls  # noqa: E402

CONTROLS = {"INPUT": {
    "PROMPT": [("the prompt has a row of its own", "own-row"), ("a text has no question mark", "no-mark-behind-text")],
    "LIST": [("the rest is asked with one question mark", "one-mark"), ("too many parts are a mistake", "extra-is-redo")],
    "EMPTY": [("RETURN alone is an empty part", "empty-counts")],
    "NUMBER": [("a number for A% is rounded", "rounds")],
    "OVERFLOW": [("a number too large is a mistake as any other", "overflow-is-redo")],
    "REDO": [("the wrong part changes nothing", "keeps-the-old-one")],
    "STRING": [("the quotes are kept", "quotes-stay"), ("the blanks in front are kept", "blanks-stay")],
    "EDIT": [("the prompt is part of the answer", "prompt-counts")],
    "DIRECT": [("INPUT is for programs only", "not-direct")],
    "FORM": [("the name is looked at first", "checks-first")],
    "LATE": [("nothing is stored after a mistake", "all-or-nothing")],
    "LINE": [("the line is read as INPUT does", "as-input")],
    "LINEFORM": [("the variable is looked at after the answer", "asks-first")],
    "KEYS": [("the screen shows the keys", "shows-the-keys"), ("the number is rounded", "rounds")],
    "KEYSFORM": [("the closing bracket is looked at first", "bracket-first")],
}}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
