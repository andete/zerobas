#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/MERGE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): MERGE --
probes/basic/spec/kprg.py (the loader and the model are kprg_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kprg_model as M  # noqa: E402

PAGE = "docs/keywords/MERGE.md"
OUTPUTS = {"MERGE": M.OUTPUTS["MERGE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("MERGE")


RULES = M.rules("MERGE")
