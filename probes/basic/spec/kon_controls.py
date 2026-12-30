#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kon_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kon_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kon_model as M  # noqa: E402
import kmem_controls  # noqa: E402

CONTROLS = {"ON": {
    "FORMS": [("a missing value is error 2", "missing-is-syntax")],
    "NUMBER": [("it stops at 32767", "signed"), ("the number is rounded", "rounded")],
    "PERIOD": [("the first call comes at once", "at-once")],
    "LINE": [("without a line the trap is off", "no-line-is-off")],
    "SWITCH": [("after OFF one call waits", "off-remembers"), ("all missed calls come", "counts-them-all"), ("STOP alone remembers too", "stop-alone"), ("a second ON INTERVAL goes on counting", "count-goes-on")],
    "RUNS": [("the next call does not wait", "never-stops"), ("STOP stays after the RETURN", "stop-stays"), ("calls come in the error's subroutine too", "in-the-error-too")],
    "ENDS": [("RUN keeps the trap", "run-keeps-it"), ("all missed calls come", "counts-them-all")],
}}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
