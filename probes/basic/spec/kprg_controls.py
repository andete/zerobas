#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kprg_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kprg_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kprg_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NAME = [("small letters stay small", "lower-case-stays"), ("too many letters are dropped", "rest-is-dropped")]
CONTROLS = {
    "SAVE": {"FILE": [("there is no &HFF", "no-mark")], "TEXT": [(",A makes no difference", "always-codes"), ("the line goes on", "text-goes-on")], "DEVICE": [("LPT: goes to the screen too", "all-on-the-screen")],
             "CHANNELS": [("an open file is replaced", "twice-is-fine")], "NAME": NAME[1:], "FORM": [("a comma alone is error 24", "missing-is-24")], "ORDER": [("the old file goes first", "old-goes-first")]},
    "LOAD": {"PROGRAM": [("the memory is cleared first", "clears-first"), ("the line goes on", "goes-on")], "TEXT": [("the lines are added", "adds"), ("an LF ends a line", "lf-ends"), ("&H1A does not end the file", "mark-is-text")],
             "DIRECT": [("the line is left out", "skips-it")], "RUN": [(",R does nothing", "never-runs")], "CHANNELS": [("files stay open", "never-closes"), ("files are always closed", "always-closes"), ("an open file is read", "twice-is-fine")],
             "NAME": [("a device is error 5", "device-is-5")], "FORM": [("a comma alone is error 24", "missing-is-24")], "ORDER": [("the disk comes first", "disk-first")]},
    "MERGE": {"LINES": [("the old program goes", "replaces-all"), ("an LF ends a line", "lf-ends"), ("&H1A does not end the file", "mark-is-text")], "ENDS": [("the line goes on", "goes-on")],
              "KIND": [("a program file is loaded", "loads-codes"), ("a line without a number is left out", "skips-it")], "CHANNELS": [("files stay open", "never-closes"), ("an open file is read", "twice-is-fine")],
              "NAME": [("a device is error 5", "device-is-5")], "FORM": [("options are left out", "options")], "ORDER": [("the disk comes first", "disk-first")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
