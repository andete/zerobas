#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/LOAD.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): LOAD --
probes/basic/spec/kprg.py (the loader and the model are kprg_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kprg_model as M  # noqa: E402

PAGE = "docs/keywords/LOAD.md"
OUTPUTS = {"LOAD": M.OUTPUTS["LOAD"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("LOAD")


RULES = M.rules("LOAD")
