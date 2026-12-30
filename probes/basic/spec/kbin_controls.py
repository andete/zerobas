#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kbin_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kbin_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kbin_model as M  # noqa: E402
import kmem_controls  # noqa: E402

FORM = [("a missing value is error 2", "missing-is-syntax")]
NUMBER = [("a number past the range is error 5", "one-error")]
CONTROLS = {
    "BLOAD": {"PLACE": [("the bytes come one place further", "one-further")], "LENGTH": [("the whole file is loaded", "whole-file")], "OFFSET": [("only the run address moves", "bytes-stay")],
              "RUN": [("the code at the start address runs", "runs-the-start")], "VIDEO": [("addresses do not go round", "no-wrap")], "HEAD": [("every file will do", "any-file")], "NAME": [("a device is a file", "device-is-file")],
              "NUMBER": NUMBER, "FORM": FORM, "ORDER": [("the disk comes first", "disk-first")]},
    "BSAVE": {"FILE": [("the end address is left out", "without-the-last")], "EXEC": [("the start is always the run address", "start-is-run")], "VIDEO": [("the bytes come from memory", "always-memory")],
              "RANGE": [("every range will do", "any-range")], "NUMBER": [*NUMBER, ("a fraction is cut off everywhere", "fraction-goes")], "NAME": [("a device is a file", "device-is-file")], "FORM": FORM, "ORDER": [("the range is checked last", "range-last")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
