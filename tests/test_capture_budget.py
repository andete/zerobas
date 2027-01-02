#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CAPGAP -- WHICH KNOB BUYS A CASE ITS RUN->CAPTURE BUDGET.

Pure host Python: no emulator, no ROM. It reads the Tcl `_tcl` actually
generates and pins the one fact every caller has to know:

  * the capture fires at `run_gap` past RUN when one is given, and at `step`
    past RUN otherwise;
  * **`cap_gap` NEVER MOVES IT.** It is the gap AFTER the capture -- inter-case
    spacing and the scheduled exit -- and buys the case that owns it nothing
    (docs/archive/spec-probe-budget.md S1).

🔴 WHY THIS FILE EXISTS, AND IT IS NOT THAT THE FACT WAS UNKNOWN. S1 of that
spec states it in bold, and `_tcl` repeats it in a comment beside the code. It
was still missed, because the two places that carry it are the two places a
CALLER never reads: the parameter list carries no docstring, and `cap_gap` is a
name that reads like "the gap before the capture". D-TWOFILE spent five wrong
diagnoses -- a hang, a silent abort, a dead screen -- on one probe that passed
`cap_gap=70.0` to buy a 4.4 s program some room and actually bought it 3.0 s,
so the capture landed mid-program and read a half-drawn screen as a defect.
An emulator-free row cannot go silent and does not need the fact restated in
prose, which is why the pin is here rather than in another comment.

"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "probes", "lib"))
import omsx_repl  # noqa: E402

fails = []


def check(label, got, want):
    if got != want:
        fails.append(f"{label}: got {got!r}, want {want!r}")
    print(f"  {'PASS' if got == want else 'FAIL'}  {label:<54} {got!r}")


CASES = [("c", ["10 PRINT 1", "RUN"])]
BOOT, STEP = 8.0, 3.0
RUN_AT = BOOT + omsx_repl.LINE_GAP        # the case has one program line


def cap_time(**kw):
    """The emulated time at which case 0's capture is scheduled.

    Taken from the GENERATED Tcl, not from a re-derivation of the schedule: a
    reconstruction would have to redo the chunking and would agree with a bug
    in it (the reasoning `slots_out` is built on).
    """
    tcl = omsx_repl._tcl("/dev/null", CASES, BOOT, STEP,
                         kw.pop("cap_gap"), (), **kw)
    m = [float(t) for t in re.findall(
        r"after time ([0-9.]+) \{ puts \$__f \"case\.0=", tcl)]
    assert len(m) == 1, f"expected one scheduled capture, found {m}"
    return m[0]


print("R1  cap_gap DOES NOT MOVE THE CAPTURE")
base = cap_time(cap_gap=2.5)
check("a 2.5 s cap_gap and a 70 s cap_gap schedule the SAME capture",
      cap_time(cap_gap=70.0), base)
check("...and so does a 1000 s one", cap_time(cap_gap=1000.0), base)

print("R2  the budget a case actually gets is `step`")
# Two typed lines, so RUN is injected at BOOT + 1*STEP and the capture one
# STEP later. Spelled as the arithmetic rather than a literal so a change to
# the injection schedule fails this row instead of silently redefining it.
check("capture = RUN + step", round(base - RUN_AT, 6), STEP)

print("R3  run_gap IS the knob, and it only ever pushes the capture LATER")
check("run_gap=60 moves the capture to RUN + 60",
      round(cap_time(cap_gap=2.5, run_gap=60.0) - RUN_AT, 6), 60.0)
check("run_gap raises the capture above the cap_gap-only schedule",
      cap_time(cap_gap=2.5, run_gap=60.0) > base, True)
# A case may end in an explicit @WAIT that advances the clock on purpose; the
# driver takes max(t, t_run + run_gap) so such a wait is never discarded. A
# run_gap SHORTER than the natural schedule must therefore change nothing.
check("a run_gap shorter than `step` never pulls the capture EARLIER",
      cap_time(cap_gap=2.5, run_gap=0.5), base)

print("R4  $ZEROBAS_RUN_GAP raises the budget and NEVER lowers it")
# The budget control (D-CAPGAP) answers "was this suite's capture early?" by
# running the REAL suite with and without the override and diffing its rows. It
# is only sound if the switch cannot pull a capture EARLIER -- a suite that ends
# in an explicit @WAIT, or one whose call site already passes a larger run_gap,
# must be untouched.
import importlib  # noqa: E402


def cap_with_env(val, **kw):
    os.environ["ZEROBAS_RUN_GAP"] = val
    try:
        importlib.reload(omsx_repl)
        return cap_time(**kw)
    finally:
        del os.environ["ZEROBAS_RUN_GAP"]
        importlib.reload(omsx_repl)


check("the env var raises a case with no run_gap of its own",
      round(cap_with_env("45", cap_gap=2.5) - RUN_AT, 6), 45.0)
check("it does NOT lower a call site that already asks for more",
      round(cap_with_env("10", cap_gap=2.5, run_gap=60.0) - RUN_AT, 6),
      60.0)
# NEGATIVE: with the variable unset the schedule must be exactly what it was,
# or every suite in the tree would be silently re-timed by importing this.
check("NEGATIVE: unset leaves the schedule untouched", cap_time(cap_gap=2.5),
      base)
check("NEGATIVE: a non-numeric value is ignored, not crashed",
      cap_with_env("later", cap_gap=2.5), base)

print("R5  KNIFE: this file can SEE a capture that moved")
# Without this row every check above would pass just as happily against a
# regex that matched nothing and a `cap_time` that returned a constant.
check("cap_time is sensitive to the schedule at all (run_gap=90 differs)",
      cap_time(cap_gap=2.5, run_gap=90.0) != base, True)
check("...and reports the value the knob asked for, not a fixed one",
      round(cap_time(cap_gap=2.5, run_gap=90.0)
            - cap_time(cap_gap=2.5, run_gap=60.0), 6), 30.0)

print("R6  the early timetable: the same events, and only where it may run")
early = omsx_repl._tcl("/dev/null", CASES, BOOT, STEP, 2.5, (), early=True)
plain = omsx_repl._tcl("/dev/null", CASES, BOOT, STEP, 2.5, ())
times = [float(x) for x in re.findall(r"lappend ::__evt ([0-9.]+);", early)]
check("every timed event of the plain script is in the early list, in order of time",
      times, sorted(float(x) for x in re.findall(r"^after time ([0-9.]+) \{", plain, re.M)))


def may(machine="zerobas_MSX1_EU", lines=("PRINT 1",), prologue=(), holds=None, settle_n=0, watch=()):
    return omsx_repl._may_be_early(machine, [("direct", list(lines))], prologue, holds, settle_n, None, False, watch)


os.environ.pop("ZEROBAS_EARLY", None)
check("our machine, a plain case: early", may(), True)
check("an original keeps the timetable", may(machine="Philips_VG_8020"), False)
check("a held key keeps the timetable", may(holds=["x"]), False)
check("a run that reads its timings keeps it", may(settle_n=3), False)
check("a prologue with its own clock keeps it", may(prologue=["after time 3 {}"]), False)
os.environ["ZEROBAS_EARLY"] = "0"
check("ZEROBAS_EARLY=0 keeps it everywhere", may(), False)
del os.environ["ZEROBAS_EARLY"]

print()
if fails:
    print(f"{len(fails)} FAILED:")
    for f in fails:
        print(f"  {f}")
    sys.exit(1)
print("test_capture_budget: all rows passed")
