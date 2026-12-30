#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kfil_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kfil_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfil_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error"), ("every channel's number will do", "any-number")]
FORM = [("a missing value is error 2", "missing-is-syntax")]
SET = {"PLACE": [("what is not written stays", "rest-stays")], "TARGET": [("the text gets the new length", "takes-the-length")], "TYPE": [("the type is looked at later", "any-type")], "FORM": FORM}
RECORD = [("the fraction goes without rounding", "cuts-only"), ("every number below 0 counts from 65536", "wraps-all")]
FUNCTION = {"NUMBER": NUMBER, "DEVICE": [("it is Bad file mode", "one-mode-error")], "FORM": [("the brackets may be left out", "no-brackets")]}
CONTROLS = {
    "FIELD": {"PIECES": [("every piece starts at 0", "all-from-0")], "AGAIN": [("a new FIELD ends the old one", "again-clears")], "LIVES": [("CLOSE ends it", "close-ends-it")], "WIDTH": [("256 is the limit", "always-256")],
              "MODE": [("any mode will do", "any-mode"), ("a device is Bad file mode", "one-mode-error")], "NUMBER": NUMBER, "FORM": FORM, "ORDER": [("the room is looked at before the type", "room-first")]},
    "LSET": SET, "RSET": {**SET, "PLACE": [*SET["PLACE"], ("the last characters are taken", "keeps-the-end")]},
    "GET": {"RECORD": [("records count from 0", "from-0")], "END": [("a record must be there whole", "whole-only"), ("LOC stays after an error", "loc-stays")], "LENGTH": [("a record takes 256 bytes", "always-256")],
            "MODE": [("a device is Bad file mode", "one-mode-error")], "NUMBER": [*NUMBER, *RECORD], "FORM": FORM, "ORDER": [("the record's number comes first", "number-first")]},
    "PUT": {"RECORD": [("records count from 0", "from-0")], "LONGER": [("the file ends behind the record", "ends-there")], "LENGTH": [("a record takes 256 bytes", "always-256")],
            "MODE": [("a device is Bad file mode", "one-mode-error")], "NUMBER": [*NUMBER, *RECORD, ("LOC stays after an error", "loc-stays")], "FORM": FORM, "ORDER": [("the record's number comes first", "number-first")]},
    "LOC": {"RANDOM": [("it is the next record", "loc-is-next")], "INPUT": [("it counts what was read", "bytes-read")], "OUTPUT": [("it counts what was printed", "counts-now")], **FUNCTION},
    "LOF": {"RANDOM": [("it is counted in 256s", "lof-in-256s")], "INPUT": [("a ^Z does not count", "lof-to-the-end"), ("it is counted in 256s", "lof-in-256s")], "OUTPUT": [("it counts what was printed", "counts-now")], **FUNCTION},
    "EOF": {"END": [("a ^Z is not the end", "only-the-end")], "KEEPS": [("EOF takes a character", "eof-reads")], "MODE": [("any mode will do", "any-mode")], **FUNCTION},
    "FPOS": {"DISK": [("it is 0", "fpos-works")], **FUNCTION},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
