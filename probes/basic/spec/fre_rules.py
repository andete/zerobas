#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/FRE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): FRE --
probes/basic/spec/kfre.py (the loader and the model are kfre_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfre_model as M  # noqa: E402

PAGE = "docs/keywords/FRE.md"
OUTPUTS = {"FRE": M.OUTPUTS["FRE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("FRE")


RULES = M.rules("FRE")
