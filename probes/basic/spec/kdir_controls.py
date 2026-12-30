#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kdir_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kdir_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdir_model as M  # noqa: E402
import kmem_controls  # noqa: E402

MANY = [("only the first file counts", "only-the-first")]
OPEN = [("an open file is no hindrance", "open-is-fine"), ("the spelling does not matter", "any-spelling")]
NAME = [("a device is error 56", "device-is-56")]
FORM = [("a missing value is error 2", "missing-is-syntax")]
HIDDEN = ("hidden files are seen", "sees-hidden")
LISTS = {"LIST": [*MANY, HIDDEN], "NAME": NAME, "FORM": [("the form is checked first", "end-first")], "ORDER": [("the form is checked first", "end-first")]}
CONTROLS = {
    "KILL": {"ONE": [HIDDEN], "MANY": MANY, "OPEN": OPEN, "NAME": NAME, "FORM": FORM, "ORDER": [("the disk comes first", "disk-first")]},
    "NAME": {"ONE": [HIDDEN], "TAKEN": [("two files can have one name", "name-twice"), ("a hidden file does not count", "hidden-is-free")], "MANY": [*MANY, ("two files can have one name", "name-twice")], "OPEN": OPEN, "NAME": NAME, "FORM": [*FORM, ("the form is checked first", "end-first")],
             "ORDER": [("the disk comes last", "disk-last")]},
    "COPY": {"ONE": [HIDDEN, ("the date is always new", "date-is-new"), ("a copy goes behind the last file", "always-behind")], "OVER": [("the date is always new", "date-is-new")], "ITSELF": [("a file goes onto itself", "onto-itself")],
             "SMALL": [("a small letter makes no difference", "small-is-the-same")], "MANY": [*MANY, ("new files have no turn", "walks-the-old-list")], "OPEN": OPEN, "NAME": NAME, "FORM": FORM, "ORDER": [("the disk comes first", "disk-first")]},
    "FILES": {**LISTS, "PLACE": [("the list goes on in the row", "same-row"), ("one name a row", "one-a-row"), ("there is always a dot", "always-a-dot")]},
    "LFILES": {**LISTS, "PLACE": [("the names go behind each other", "rows-as-files"), ("there is always a dot", "always-a-dot")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
