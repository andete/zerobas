#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/LLIST.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): LLIST --
probes/basic/spec/kauto.py (the loader and the model are kauto_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kauto_model as M  # noqa: E402

PAGE = "docs/keywords/LLIST.md"
OUTPUTS = M.OUTPUTS
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("LLIST")


RULES = M.rules("LLIST")
