#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/BSAVE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): BSAVE --
probes/basic/spec/kbin.py (the loader and the model are kbin_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kbin_model as M  # noqa: E402

PAGE = "docs/keywords/BSAVE.md"
OUTPUTS = {"BSAVE": M.OUTPUTS["BSAVE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("BSAVE")


RULES = M.rules("BSAVE")
