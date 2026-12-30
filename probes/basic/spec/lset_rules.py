#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/LSET.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): LSET --
probes/basic/spec/kfil.py (the loader and the model are kfil_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfil_model as M  # noqa: E402

PAGE = "docs/keywords/LSET.md"
OUTPUTS = {"LSET": M.OUTPUTS["LSET"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("LSET")


RULES = M.rules("LSET")
