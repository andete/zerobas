#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kopn_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kopn_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kopn_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error"), ("every channel's number will do", "any-number")]
FORM = [("a missing value is error 2", "missing-is-syntax")]
CONTROLS = {
    "OPEN": {"MODE": [("OUTPUT keeps the old text", "old-text-stays")], "APPEND": [("the ^Z stays", "mark-stays"), ("a length of 256 is as any other", "never-over")],
             "NAME": [("small letters stay", "lower-case-stays"), ("what is behind eight characters is dropped", "rest-is-dropped")], "DEVICE": [("a device takes every mode", "any-mode")],
             "CHANNEL": [("a file may be open twice", "twice-is-fine")], "NUMBER": [*NUMBER, ("a disk file may be #7", "disk-on-7")], "LENGTH": [("LEN= may stand behind FOR", "len-anywhere")],
             "WRITE": [("a line has no end", "lines-run-on"), ("there is no ^Z", "no-mark")], "READ": [("a ^Z is text", "mark-is-text"), ("quotes are text", "quotes-are-text")],
             "DIRECTION": [("all are Bad file mode", "one-direction-error")], "FORM": FORM, "ORDER": [("the disk comes first", "disk-first")]},
    "CLOSE": {"WRITE": [("there is no ^Z", "no-mark")], "WHICH": [("CLOSE alone closes the first", "only-the-first")], "NUMBER": NUMBER, "FORM": FORM, "ORDER": [("all numbers are read first", "list-first")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
