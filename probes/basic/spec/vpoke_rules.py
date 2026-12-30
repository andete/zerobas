#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/VPOKE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): VPOKE --
probes/basic/spec/kmem.py (the loader and the model are kmem_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model as M  # noqa: E402

PAGE = "docs/keywords/VPOKE.md"
OUTPUTS = {"VPOKE": M.OUTPUTS["VPOKE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("VPOKE")


RULES = M.rules("VPOKE")
