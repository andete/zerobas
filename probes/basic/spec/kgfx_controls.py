#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kgfx_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kgfx_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")]
MISSING = [("a missing value is error 2", "missing-is-syntax")]
OFF = [("a point outside counts as the one on the edge", "clips-dots")]
DOT = {"PLACE": [("PRESET has PSET's colour", "as-pset")], "OFF": OFF, "STEP": [("the last point stays where it was", "stays")],
       "COLOUR": [("a dot in the background's colour is set", "no-clear"), ("the eight dots never change places", "no-swap")], "MODE": [("a block is 8 by 8", "wide-blocks")],
       "NUMBER": NUMBER, "FORM": [*MISSING, ("the end is looked at first", "end-first")], "ORDER": [("the colour is looked at before the mode", "colour-first")]}
CONTROLS = {
    "PSET": {**DOT, "PLACE": [("without a colour the background's", "as-preset")]}, "PRESET": DOT,
    "POINT": {"DOT": [("the background's colour for a set dot", "reads-back")], "OFF": [("a point outside is error 5", "off-is-error")], "STEP": [("POINT moves the last point", "point-moves")],
              "MODE": [("a block is 8 by 8", "wide-blocks")], "NUMBER": [NUMBER[1]], "FORM": [("the brackets may be left out", "no-brackets")]},
    "LINE": {"LINE": [("the line runs from its first point", "has-direction"), ("the sum starts at 0", "rest-zero")], "PATH": [("the last point stays where it was", "stays")],
             "BOX": [("only the line across", "no-boxes")], "FILL": [("every dot is set by itself", "fill-as-dots")], "OFF": [("nothing is drawn", "skips")],
             "COLOUR": [("a dot in the background's colour is set", "no-clear"), ("the eight dots never change places", "no-swap")], "MODE": [("a block is 8 by 8", "wide-blocks")],
             "NUMBER": NUMBER, "FORM": [*MISSING, ("the end is looked at first", "end-first")], "ORDER": [("the colour is looked at before the mode", "colour-first")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
