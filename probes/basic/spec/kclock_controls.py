#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kclock_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kclock_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kclock_model as M  # noqa: E402
import kmem_controls  # noqa: E402

CONTROLS = {
    "TIME": {"READ": [("a value past 32767 is negative", "signed-time"), ("it is an integer", "integer")], "STORE": kmem_controls.ADDRESS,
             "RUNS": [("it stands still", "stands-still"), ("it stays at 65535", "no-wrap")], "FORM": [("a missing value is error 2", "missing-is-syntax")]},
    "BASE": {"READ": [("it is an integer", "integer"), ("n is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")],
             "STORE": [("any address below 16384", "any-address"), ("the step is 1024 for all", "one-step"), ("SCREEN 2 has the other modes' steps", "screen-2-as-others"),
                       ("a fraction is rounded down", "rounds-down"), ("a number past 32767 is error 5", "one-error")],
             "OTHER": [("the screen changes for any mode", "always-at-once")],
             "OWN": [("the screen waits for the next SCREEN", "not-at-once"), ("each mode is set from its own addresses", "own-mode")],
             "FORM": [("a missing value is error 2", "missing-is-syntax")], "ORDER": [("the address is worked out first", "address-first")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
