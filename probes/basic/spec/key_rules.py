#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""docs/keywords/KEY.md's EXECUTABLE RULES (docs/spec-method.md §3a, docs/keywords/spec-plan.md): KEY --
probes/basic/spec/kprt.py (the loader and the model are kprt_model)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kprt_model as M  # noqa: E402

PAGE = "docs/keywords/KEY.md"
OUTPUTS = {"KEY": M.OUTPUTS["KEY"]}
OUTPUTS_DESC = M.OUTPUTS_DESC


def cases():
    return M.load("KEY")


RULES = M.rules("KEY")
