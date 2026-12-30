#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The CONTROLS of kdev_model's rules (docs/spec-method.md §3a: a rule must be shown able to fail). Each one changes a single law of the model and must then be
wrong on some of the reference's cases.

    python3 probes/basic/spec/kdev_controls.py      (exit 1 when a control finds no case against it)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdev_model as M  # noqa: E402
import kmem_controls  # noqa: E402

NUMBER = [("a number is rounded", "rounds"), ("a number past 32767 is error 5", "one-error")]
BARE = [("the brackets may be left out", "no-brackets")]
CONTROLS = {
    "VDP": {"READ": [("register 7 is not kept", "forgets-7")], "STATUS": [("reading VDP(8) clears it", "status-clears")], "WRITE": [("COLOR's cells change too", "sets-colours")], "CHIP": [("only the copy is written", "copy-only")],
            "NUMBER": NUMBER, "FORM": [("a missing value is error 2", "missing-is-syntax"), *BARE], "ORDER": [("the value first", "value-first")]},
    "SOUND": {"WRITE": [("the value goes to the register below", "one-lower")], "MIXER": [("all eight bits change", "whole-mixer")], "MUSIC": [("SOUND ends the music", "sound-stops")], "NUMBER": NUMBER,
              "FORM": [("a missing value is error 2", "missing-is-syntax")], "ORDER": [("the value first", "value-first")]},
    "BEEP": {"TONE": [("the mixer stays", "keeps-mixer")], "MUSIC": [("the music goes on", "music-goes-on")], "FORM": [("the end is looked at first", "end-first")]},
    "STICK": {"KEYS": [("of two opposite keys one counts", "first-wins")], "PORT": [("the ports are the other way round", "ports-swapped")], "NUMBER": NUMBER, "FORM": BARE},
    "STRIG": {"SPACE": [("the space bar counts for all five", "space-is-all"), ("a pressed one is 1", "strig-is-1")], "PORT": [("a line that is low is a button", "low-is-button")], "TRAP": [("STOP makes it 2", "stop-alone")],
              "TRAPFORM": [("the brackets may be left out", "no-brackets")], "NUMBER": NUMBER, "FORM": BARE},
    "PAD": {"REST": [("a free port counts as touched", "free-touches")], "PLUGGED": [("a paddle counts as touched", "paddle-touches")], "ORDER": [("PAD(1) reads the pad itself", "reads-itself")], "NUMBER": NUMBER, "FORM": BARE},
    "PDL": {"REST": [("a free port is 0", "free-is-0")], "PLUGGED": [("1 to 6 are port 1", "by-sixes")], "NUMBER": NUMBER, "FORM": BARE},
    "MOTOR": {"SWITCH": [("MOTOR alone starts it", "always-on")], "FORM": [("the motor changes before a wrong word is seen", "changes-anyway")]},
}

if __name__ == "__main__":
    raise SystemExit(kmem_controls.main(CONTROLS, M))
