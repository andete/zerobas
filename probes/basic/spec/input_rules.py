#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/INPUT.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): INPUT --
probes/basic/spec/kinp.py (the loader and the model are kinp_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kinp_model as M  # noqa: E402

PAGE = "docs/keywords/INPUT.md"
OUTPUTS = {"INPUT": M.OUTPUTS["INPUT"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("INPUT")


RULES = M.rules("INPUT")
