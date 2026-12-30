#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/DSKO$.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): DSKO$ --
probes/basic/spec/kdsk.py (the loader and the model are kdsk_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdsk_model as M  # noqa: E402

PAGE = "docs/keywords/DSKO$.md"
OUTPUTS = {"DSKO$": M.OUTPUTS["DSKO$"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("DSKO$")


RULES = M.rules("DSKO$")
