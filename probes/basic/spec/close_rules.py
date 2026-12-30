#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/CLOSE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): CLOSE --
probes/basic/spec/kopn.py (the loader and the model are kopn_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kopn_model as M  # noqa: E402

PAGE = "docs/keywords/CLOSE.md"
OUTPUTS = {"CLOSE": M.OUTPUTS["CLOSE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("CLOSE")


RULES = M.rules("CLOSE")
