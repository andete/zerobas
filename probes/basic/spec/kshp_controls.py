#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kshp_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kshp_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kshp_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")]
FORM = [("a missing value is error 2", "missing-is-syntax"), ("the end is looked at first", "end-first")]
COLOUR = [("a dot in the background's colour is set", "no-clear")]
LAST = [("the last point stays where it was", "stays")]
MODE = [("a block is 8 by 8", "wide-blocks")]
CONTROLS = {
    "CIRCLE": {"CIRCLE": [("a half is rounded down", "half-down")], "ASPECT": [("the distance is cut", "cuts"), ("only the height changes", "always-flat")], "NEGATIVE": [("GXPOS has the number without its sign", "no-sign")],
               "OFF": [("a dot outside goes to the edge", "clips-dots")], "LAST": LAST, "ARC": [("an end before the start changes nothing", "no-swap-ends")], "SPOKE": [("no lines", "no-spokes")],
               "COLOUR": COLOUR, "MODE": MODE, "NUMBER": [*NUMBER, ("every angle is allowed", "any-angle")], "FORM": FORM, "ORDER": [("every angle is allowed", "any-angle")]},
    "PAINT": {"FILL": [("the fill goes round corners", "diagonal"), ("every dot is set by itself", "fill-as-dots")], "BORDER": [("the border given counts in SCREEN 2", "own-border")], "NOTHING": [("the first dot is always painted", "always-fills")],
              "LAST": LAST, "OFF": [("a first dot outside does nothing", "off-is-quiet")], "MODE": [("a row in the paint's colour is crossed", "crosses")], "NUMBER": NUMBER, "FORM": FORM, "ORDER": [("a first dot outside does nothing", "off-is-quiet")]},
    "DRAW": {"LETTER": [("the turns go clockwise", "clockwise")], "MOVE": [("N does not come back", "no-return")], "OFF": [("the last point goes to the edge too", "edge-stays")], "SCALE": [("S has no effect", "no-scale")], "ANGLE": [("A turns clockwise", "clockwise")],
             "COLOUR": [("the foreground of COLOR", "own-colour")], "VARIABLE": [("X starts without B and N", "fresh-flags")], "MODE": [("the text is worked out first", "mode-last"), *MODE], "NUMBER": [("the whole number counts for C and A", "whole-byte"), NUMBER[1]],
             "FORM": FORM},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
