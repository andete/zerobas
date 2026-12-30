#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/WIDTH.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): WIDTH --
probes/basic/spec/kscr.py (the loader and the model are kscr_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kscr_model as M  # noqa: E402

PAGE = "docs/keywords/WIDTH.md"
OUTPUTS = {"WIDTH": M.OUTPUTS["WIDTH"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("WIDTH")


RULES = M.rules("WIDTH")
