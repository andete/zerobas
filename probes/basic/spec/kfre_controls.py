#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kfre_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kfre_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfre_model as M  # noqa: E402
import kmem_controls  # noqa: E402

FREE = [("what is unfinished takes nothing", "free")]
CONTROLS = {
    "FRE": {"NUMBER": [("it gives its argument back", "argument")], "POOL": [("a string gives free memory too", "one-kind"), ("a constant takes string space", "all-in-pool")],
            "STORE": [("an array is only its elements and bounds", "no-header"), ("DEF FN makes no variables", "no-variables")], "OPEN": FREE, "WITHIN": FREE,
            "FUNCTION": FREE + [("every argument takes the same", "flat")], "STATEMENT": [("every statement holds what LET does", "as-let")], "FORM": [("the bracket may stay open", "open-bracket")]},
    "FN": {"VALUE": [("the result keeps its own type", "own-type")], "PRIVATE": [("a parameter is the variable itself", "shared-parameters"), ("DEF FN makes no variables", "no-variables")],
           "NESTED": [("a body sees the outer parameters", "sees-outer")], "MISSING": [("an unknown name takes nothing", "leaves-nothing")], "ARGUMENTS": [("a parameter takes any type", "any-type")],
           "DEFINE": [("DEF FN looks at the `=`", "checks-body"), ("a missing value is error 2", "missing-is-syntax")], "MEMORY": FREE + [("DEF FN makes no variables", "no-variables")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
