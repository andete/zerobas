#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/CSAVE.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): CSAVE --
probes/basic/spec/ktap.py (the loader and the model are ktap_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktap_model as M  # noqa: E402

PAGE = "docs/keywords/CSAVE.md"
OUTPUTS = {"CSAVE": M.OUTPUTS["CSAVE"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("CSAVE")


RULES = M.rules("CSAVE")
