#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kply_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kply_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kply_model as M  # noqa: E402
import kmem_controls  # noqa: E402

CONTROLS = {"PLAY": {
    "NOTE": [("C- goes an octave down", "leaves-the-octave")],
    "NUMBER": [("N1 is a C", "from-C")],
    "LENGTH": [("the ticks are rounded", "rounds-the-length"), ("half a tick of a dot is lost", "cuts-the-dots"), ("a note may be shorter", "no-shortest")],
    "REST": [("R takes L's length", "rest-takes-L")],
    "TEMPO": [("the ticks are rounded", "rounds-the-length"), ("a note may be shorter", "no-shortest")],
    "VOLUME": [("every note after M has the period", "always-the-period"), ("the number is a byte", "whole-byte")],
    "OCTAVE": [("the number is a byte", "whole-byte")],
    "BARE": [("a letter alone keeps what was set", "bare-keeps")],
    "KEEPS": [("each PLAY starts afresh", "fresh-each-time"), ("BEEP changes nothing", "beep-changes-nothing"), ("the voices share their settings", "one-setting")],
    "VARIABLE": [("the value is rounded", "rounds-variables")],
    "SUBSTRING": [("what X sets ends with it", "string-has-its-own")],
    "VOICES": [("the voices share their settings", "one-setting"), ("a fourth string is looked at first", "four-voices")],
    "FUNCTION": [("PLAY(1) looks at all voices", "any-of-them"), ("BEEP changes nothing", "beep-changes-nothing")],
    "FORM": [("< and > change the octave", "octave-signs")],
    "ERROR": [("a string plays before the next is read", "one-by-one"), ("a fourth string is looked at first", "four-voices")],
}}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
