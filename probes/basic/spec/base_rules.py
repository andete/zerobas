#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/BASE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): BASE --
probes/basic/spec/kclock.py (the loader and the model are kclock_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kclock_model as M  # noqa: E402

PAGE = "docs/keywords/BASE.md"
OUTPUTS = {"BASE": M.OUTPUTS["BASE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("BASE")


RULES = M.rules("BASE")
