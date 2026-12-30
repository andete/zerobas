#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/DEF.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): DEF --
probes/basic/spec/kwrd.py (the loader and the model are kwrd_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kwrd_model as M  # noqa: E402

PAGE = "docs/keywords/DEF.md"
OUTPUTS = {"DEF": M.OUTPUTS["DEF"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("DEF")


RULES = M.rules("DEF")
