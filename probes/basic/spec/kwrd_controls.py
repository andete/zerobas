#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kwrd_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kwrd_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kwrd_model as M  # noqa: E402
import kmem_controls  # noqa: E402

REFUSED = {"REFUSED": [("it is error 2", "is-syntax"), ("what stands behind it is read", "reads-first")], "WORD": [("it is a variable in an expression", "is-a-variable")]}
CONTROLS = {
    **{x: REFUSED for x in ("CMD", "IPL", "SET")},
    "ATTR$": {"REFUSED": [("it is error 2", "is-syntax")], "WORD": [("it is a variable", "is-a-variable")]},
    "CALL": {"NOBODY": [("a name that no one knows is error 5", "unknown-is-5"), ("it does nothing", "does-nothing")], "NONE": [("no name is error 24", "none-is-24")], "TEXT": [("small letters stay", "as-typed")]},
    "DEF": {"ALONE": [("DEF alone does nothing", "does-nothing")], "WORDS": [("a blank makes no difference", "blank-is-fine")]},
    "INKEY$": {"WAITING": [("the newest key comes first", "last-key"), ("all keys come at once", "all-the-keys")], "WAIT": [("it waits", "waits")], "FORM": [("it is a variable", "is-a-variable")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
