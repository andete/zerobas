#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/LOCATE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): LOCATE --
probes/basic/spec/kscr.py (the loader and the model are kscr_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kscr_model as M  # noqa: E402

PAGE = "docs/keywords/LOCATE.md"
OUTPUTS = {"LOCATE": M.OUTPUTS["LOCATE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("LOCATE")


RULES = M.rules("LOCATE")
