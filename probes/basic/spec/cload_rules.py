#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/CLOAD.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): CLOAD --
probes/basic/spec/ktap.py (the loader and the model are ktap_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktap_model as M  # noqa: E402

PAGE = "docs/keywords/CLOAD.md"
OUTPUTS = {"CLOAD": M.OUTPUTS["CLOAD"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("CLOAD")


RULES = M.rules("CLOAD")
