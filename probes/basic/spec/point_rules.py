#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/POINT.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): POINT --
probes/basic/spec/kgfx.py (the loader and the model are kgfx_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx_model as M  # noqa: E402

PAGE = "docs/keywords/POINT.md"
OUTPUTS = {"POINT": M.OUTPUTS["POINT"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("POINT")


RULES = M.rules("POINT")
