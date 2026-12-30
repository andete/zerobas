#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of ktap_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/ktap_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktap_model as M  # noqa: E402
import kmem_controls  # noqa: E402

CONTROLS = {
    "CSAVE": {"BYTES": [("there are no zeros at the end", "no-zeros"), ("the rest of the line does not run", "ends-the-line")], "NAME": [("eight characters count", "eight"), ("the name is in capitals", "capitals"), ("a name may be empty", "no-name-is-fine")],
              "SPEED": [("the speed is for one time", "does-not-stay"), ("the speed is rounded", "rounded")], "FORM": [("the form is checked first", "checks-first")]},
    "CLOAD": {"FIND": [("any name will do", "any-name"), ("the name is in capitals", "capitals")], "LOAD": [("the variables stay", "keeps-variables"), ("the rest of the line runs", "goes-on"), ("a program sees the names too", "always-says-it")],
              "COMPARE": [("CLOAD? loads", "loads-it"), ("the variables stay", "keeps-variables")], "FORM": [("what stands behind the name counts", "reads-the-rest")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
