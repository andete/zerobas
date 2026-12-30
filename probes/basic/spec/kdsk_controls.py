#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kdsk_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kdsk_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdsk_model as M  # noqa: E402
import kmem_controls  # noqa: E402

BYTE = [("a drive has any number", "any-drive"), ("a drive above 255 wraps", "byte-wraps")]
SECTOR = [("the number is rounded", "rounded"), ("it stops at 32767", "signed"), ("the track counts in full", "all-of-the-track")]
ORDER = [("the drive is looked for first", "drive-first")]
CONTROLS = {
    "DSKF": {"ONE": [("an open file counts in full", "open-counts")], "DRIVE": BYTE, "FORM": [("a missing value is error 24", "missing-is-24")]},
    "DSKI$": {"ONE": [("it has a value", "has-a-value")], "SECTOR": SECTOR, "DRIVE": BYTE, "FORM": [("a missing value is error 24", "missing-is-24")], "ORDER": ORDER},
    "DSKO$": {"ONE": [("nothing is written", "no-write")], "SECTOR": SECTOR, "DRIVE": BYTE, "FORM": [("it writes before it reads the end", "writes-first"), ("a missing value is error 2", "missing-is-syntax")], "ORDER": ORDER},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
