#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kvar_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kvar_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_controls  # noqa: E402
import kvar_model as M  # noqa: E402

CONTROLS = {
    "VARPTR": {"SIMPLE": [("every value takes 8 bytes", "one-size"), ("the whole name counts", "long-names")], "MOVES": [("arrays do not move", "stays")],
               "CHANNEL": [("the blocks are 256 bytes apart", "no-header"), ("15 channels, whatever MAXFILES is", "any-channel")],
               "FORM": [("the bracket may stay open", "open-bracket")], "ELEMENT": [("the last subscript counts fastest", "last-first")], "MISSING": [("a simple variable is made", "creates")],
               "SIGN": [("the address is a positive number", "positive")]},
    "USR": {"ARGUMENT": [("it becomes an integer", "integer-argument")], "ONCE": [("the call comes before the bracket closes", "early-call")], "STRING": [("a constant is kept", "keeps"), ("a variable's string is copied first", "copy"), ("the result has the argument's type", "same-type")],
            "RESULT": [("the result is what HL holds", "from-hl")],
            "DEFINE": [("CLEAR empties the slots", "clear-forgets"), ("the address is rounded down", "rounds-down"), ("any number is taken modulo 65536", "any-address")],
            "FORM": [("a missing value is error 2", "missing-is-syntax")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
