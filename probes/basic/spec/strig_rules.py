#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/STRIG.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): STRIG --
probes/basic/spec/kdev.py (the loader and the model are kdev_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdev_model as M  # noqa: E402

PAGE = "docs/keywords/STRIG.md"
OUTPUTS = {"STRIG": M.OUTPUTS["STRIG"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("STRIG")


RULES = M.rules("STRIG")
