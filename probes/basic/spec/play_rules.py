#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/PLAY.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): PLAY --
probes/basic/spec/kply.py (the loader and the model are kply_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kply_model as M  # noqa: E402

PAGE = "docs/keywords/PLAY.md"
OUTPUTS = {"PLAY": M.OUTPUTS["PLAY"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("PLAY")


RULES = M.rules("PLAY")
