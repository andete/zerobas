#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/LFILES.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): LFILES --
probes/basic/spec/kdir.py (the loader and the model are kdir_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdir_model as M  # noqa: E402

PAGE = "docs/keywords/LFILES.md"
OUTPUTS = {"LFILES": M.OUTPUTS["LFILES"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("LFILES")


RULES = M.rules("LFILES")
