#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/LINE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): LINE --
probes/basic/spec/kgfx.py (the loader and the model are kgfx_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx_model as M  # noqa: E402

PAGE = "docs/keywords/LINE.md"
OUTPUTS = {"LINE": M.OUTPUTS["LINE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("LINE")


RULES = M.rules("LINE")
