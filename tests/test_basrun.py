#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""probes/lib/basrun.py without an emulator: which programs it refuses, and how answers are compared."""
import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import basrun  # noqa: E402

bad = []


def check(name, got, want):
    if got != want:
        bad.append(f"{name}: {got!r}, not {want!r}")


for line, rom in (("10 A=PEEK(&HF3B0)", False), ("10 A=PEEK(&HF3B0+I)", False), ("10 a=peek (&hf41f + x%)", False), ("10 PRINT 1", False),
                  ("10 A=PEEK(&H2D)", True), ("10 A=PEEK(X)", True), ("10 A=PEEK(0)", True), ("10 A=PEEK(&HF3B0-X)", True),
                  ("10 A=PEEK(&HF3B0):B=PEEK(&H7FFF)", True), ("10 A=PEEK(VARPTR(X))", True)):
    check(line, basrun.peeks_rom(line), rom)
for program, machine in (("PRINT 1", "zerobas_MSX1_EU_DISK"), ("10 " + "A" * 252, "zerobas_MSX1_EU_DISK"), ("10 A=PEEK(0)", "National_CF-3300")):
    try:
        basrun.run(program, [machine])
        bad.append("not refused: " + program[:20])
    except ValueError:
        pass
for machine, drive in (("Philips_VG_8020", False), ("Philips_VG_8020+Sony_HBD-F1", True), ("National_CF-3300", True), ("zerobas_MSX1_EU", False),
                       ("zerobas_MSX1_EU_DISK", True), ("zerobas_MSX2_EU+zerobas-disk", True)):
    check(machine, basrun.has_drive(machine), drive)
try:
    basrun.run("10 PRINT 1", ["zerobas_MSX1_EU"], {"A.TXT": b""})
    bad.append("not refused: a file for a machine without a drive")
except ValueError:
    pass
A = basrun.Answer
for name, answers, rc, last in (("same", {"a": A(["1"], [], ""), "b": A(["1"], [], "")}, 0, "SAME on all"),
                                ("other", {"a": A(["1"], [], ""), "b": A(["2"], [], "")}, 1, "2 DIFFERENT answers"),
                                ("printer", {"a": A(["1"], ["x"], ""), "b": A(["1"], [], "")}, 1, "2 DIFFERENT answers"),
                                ("failed", {"a": A([], [], "no Ok")}, 1, "FAILED")):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        check(name, basrun.show(answers), rc)
    check(name, out.getvalue().split("\n")[-2], last)
print("\n".join(["RED " + x for x in bad] or ["test_basrun: PASS"]))
sys.exit(bool(bad))
