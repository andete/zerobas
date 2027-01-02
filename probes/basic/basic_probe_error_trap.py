#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Error-handling acceptance: trap/RESUME gate (docs/spec-basic-error-handling-
s2b-packet.md §10). Differential against the reference oracle Philips VG-8020,
driven through the typing-free KEYBUF-injection REPL driver (probes/lib/omsx_repl.py),
modelled on probes/basic/error_acceptance.py's family shapes.

Standing gate for the RESUME family (`make error-trap-acceptance`); resume_line also
gates ERR->0 with ERL kept after a RESUME.

Cases (observable-variable design throughout, as in error_acceptance.py: screen-scrape
only where the packet needs the message text or its structure, never as the sole
signal for a numeric fact):

  * TRAP_ERL   - trap fires; ERR/ERL correct inside the handler ("TRAP 5 20").
  * RESUME_BARE / RESUME_ZERO - retry the erroring statement (both forms; a handler
    mutates state so the retry succeeds and the run continues past it).
  * RESUME_NEXT_SAMELINE - RESUME NEXT across a mid-':'-line error whose own
    statement contains a quoted ':' (PRINT "a:b";SQR(-1):PRINT"AFTER"): the
    scan_stmt_end quote-awareness case (packet §5.5/§10).
  * RESUME_NEXT_EOL - RESUME NEXT where the erroring statement is the last on its
    line (advances to the next line's first statement).
  * RESUME_LINE - RESUME <line> (an explicit target).
  * NESTED_FORCED_ABORT - an error inside the handler with no intervening RESUME ->
    forced abort with the inner message (not a re-trap).
  * ON_ERROR_GOTO_0 - disables the handler -> falls back to the abort (" in N").
  * ON_ERROR_UNDEF - ON ERROR GOTO <undefined line> -> "Undefined line number" at
    definition time.
  * RESUME_NOERR - bare RESUME with no active trap -> ERR 22 ("resume without
    error").
  * ERROR_N_REGRESSION - ERROR 5 still prints the right message (matches
    error_acceptance.py's C_ERROR5_DIRECT case).
  * MSGTAB_BOUND - `ERROR 23..26` message text: err_msgtab's last entry (25, "Line
    buffer overflow") is live and 26 falls to "Unprintable error". raise_error's
    `cp` bound and the table's length are one fact in two places and drifted once,
    unnoticed because the sole raiser of 25 bypasses the table. Gates both
    directions: 25 in, 26 out.
  * ONEFLG_* - the ONEFLG reset scope (docs/archive/spec-basic-oneflg-reset-scope.md).
    `ONEFLG` ("inside a handler, no RESUME yet") must not survive the return to the
    REPL, or after a nested forced abort the next error force-aborts instead of
    trapping. The reference clears it on any abort and on any run termination, but
    not on a STOP/Break: a suspended run keeps its handler context so CONT can
    resume inside it. Seven rows, each naming the site it holds down: three that
    require the clear (stale/end/falloff), two that require its absence
    (keep/suspend_resume; these make the placement load-bearing, since a fix that
    just zeroes ONEFLG at the prompt passes the first three and fails these), plus
    the no-prior-error control and a direct-RESUME readout that reads the flag
    head-on ("RESUME without error" == ONEFLG is already 0).
  * E21_* - ERR 21 (docs/archive/spec-basic-err21-no-resume.md). Falling off the end of
    the program while still owing a RESUME is an error, `no resume in <line>`, not a
    silent stop. Twelve rows: three pin which line is named (the last executed one;
    the handler's line agrees only when it happens to be last), two pin where the
    abort records its CONT resume point (the fall-off position, not ra_abort's
    SAVTXT; visible only in the whole-screen marker counts), two cover the
    err_msgtab entry that `ERROR 21` needs, and five must-not rows of which
    `e21_typed` is the placement row: a typed line falls through dir_line's own
    $0000 link into the same exit, so the raise is DIRECTF-gated. Every row arms
    `ON ERROR`, so they live here and not beside the cont2_* family in
    basic_probe_abort_depth.py.
  * ONELIN_* - the ONELIN reset scope (docs/archive/spec-basic-onelin-reset-scope.md), the
    other half of §7. `ON ERROR` is disarmed exactly when the variable table is
    cleared: RUN, NEW, CLEAR (direct-mode and in-run, so MAXFILES too) and every
    program edit. Oracle-locked rows, some of which require the handler to survive,
    plus one judged on the abort line number because a stale handler pointer
    branches wild rather than simply not firing.
  * RESET_SCOPE_RUN / RESET_SCOPE_NEW / RESET_SCOPE_CLEAR - the §7 pin: a handler
    armed via a direct-mode `ON ERROR GOTO` (so the program itself never re-arms
    it), then RUN/NEW/CLEAR, then an error in a fresh minimal program. Straight
    differential, no hardcoded expectation. Each types a program line between the
    arm and the trigger, so it cannot tell an edit's disarm from RUN's or CLEAR's;
    the ONELIN_* rows are the unconfounded measurement.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import namedtuple

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import omsx_repl  # noqa: E402

REF_MACHINE = "Philips_VG_8020"
ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")

Case = namedtuple("Case", "label lines")


def read_R(raw):
    """The value(s) printed by `PRINT"R<";...;">"` -- the last `R<...>` marker on
    screen (observable-variable pattern, error_acceptance.py's read_A)."""
    if not raw:
        return None
    m = re.findall(r"R<([^<>]*)>", raw)
    return m[-1].strip() if m else None


def in_line_number(raw):
    """The <n> from an error message's ' in <n>' suffix, or None if absent
    (error_acceptance.py's own helper, same convention)."""
    if not raw:
        return None
    m = re.findall(r"\bin (\d+)\b", raw)
    return m[-1] if m else None


# --- Numeric-fact cases (observable-variable; differential vs the VG-8020) -----
NUM_CASES = [
    Case("trap_erl", [
        "10 X=-1", "20 ON ERROR GOTO 100", "30 B=SQR(X)",
        '100 PRINT"R<";ERR;",";ERL;">"',
        "RUN",
    ]),  # want "5,30"
    Case("resume_bare", [
        "10 X=-1", "20 ON ERROR GOTO 100", "30 B=SQR(X)",
        '40 PRINT"R<";B;">"',
        "100 X=4:RESUME",
        "RUN",
    ]),  # want "2" (retry succeeds once X:=4: SQR(4)=2, falls through to line 40)
    Case("resume_zero", [
        "10 X=-1", "20 ON ERROR GOTO 100", "30 B=SQR(X)",
        '40 PRINT"R<";B;">"',
        "100 X=4:RESUME 0",
        "RUN",
    ]),  # want "2" (RESUME 0 == RESUME)
    Case("resume_next_sameline", [
        "10 ON ERROR GOTO 100",
        '20 PRINT "a:b";SQR(-1):C=9',
        '30 PRINT"R<";C;">"',
        "100 RESUME NEXT",
        "RUN",
    ]),  # want "9": only reachable if scan_stmt_end skipped the quoted ':' in
         # "a:b" and landed on "C=9", not mid-string
    Case("resume_next_eol", [
        "10 ON ERROR GOTO 100", "20 B=SQR(-1)",
        '30 PRINT"R<";99;">"',
        "100 RESUME NEXT",
        "RUN",
    ]),  # want "99": the erroring stmt is the last on line 20; RESUME NEXT must
         # roll over to line 30
    Case("resume_line", [
        "10 ON ERROR GOTO 100", "20 B=SQR(-1)",
        '30 PRINT"R<";1;">"',
        '40 PRINT"R<";ERR;"/";ERL;">"',
        "100 RESUME 40",
        "RUN",
    ]),  # RESUME 40 branches to 40 and skips line 30's "R<1...>". Line 40 prints
         # ERR/ERL: after any RESUME the reference resets ERR to 0 but keeps ERL
         # (measured on the VG-8020, all four forms -> "0/20"); both are gated below.
    Case("on_error_goto_0", [
        "10 ON ERROR GOTO 100", "20 ON ERROR GOTO 0", "30 B=SQR(-1)",
        '100 PRINT"R<";7;">"',
        "RUN",
    ]),  # want no "R<7>" on screen (handler disabled -> abort instead);
         # checked via absence below, not read_R
    Case("error_n_regression", ["ERROR 5"]),  # zerobas-only text check, below
]

# --- Trap-class cases: a statement-level syntax error must trap, not abort ----
# Measured on the VG-8020: every malformed statement raises a trappable ERR 2 into
# an armed handler -- a bad FOR lvalue, a bad NEXT, an unknown statement, a
# dangling GOTO -- with one exception, `FOR A$=`, which is ERR 13. A path that
# prints and aborts (stmt_error) would hide them from an ON ERROR program and from
# any probe that reads a printed tag.
TRAPCLASS_CASES = [
    Case("tc_for_num",   ["10 ON ERROR GOTO 100", "20 FOR 1=0 TO 1:NEXT",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_for_str",   ["10 ON ERROR GOTO 100", "20 FOR A$=0 TO 1:NEXT",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 13
    Case("tc_for_paren", ["10 ON ERROR GOTO 100", "20 FOR (I)=0 TO 1:NEXT",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_for_kw",    ["10 ON ERROR GOTO 100", "20 FOR PRINT=0 TO 1:NEXT",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_for_bare",  ["10 ON ERROR GOTO 100", "20 FOR",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_for_noeq",  ["10 ON ERROR GOTO 100", "20 FOR I 0 TO 1",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_for_noto",  ["10 ON ERROR GOTO 100", "20 FOR I=0 1",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_next_junk", ["10 ON ERROR GOTO 100", "20 NEXT 1",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2 (NOT 1)
    Case("tc_next_nofor",["10 ON ERROR GOTO 100", "20 NEXT",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 1: a bare NEXT is still "next without for"
    Case("tc_swap",      ["10 ON ERROR GOTO 100", "20 SWAP 1,A",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_unknown",   ["10 ON ERROR GOTO 100", "20 FOO 1,A",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_bareword",  ["10 ON ERROR GOTO 100", "20 ZORK",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_juxt",      ["10 ON ERROR GOTO 100", "20 A 1",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    Case("tc_dangling",  ["10 ON ERROR GOTO 100", "20 PRINT:GOTO",
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 2
    # ...and the loop that is fine must stay fine (a too-eager lvalue check would
    # break every FOR in the corpus).
    Case("tc_for_ok",    ["10 ON ERROR GOTO 100", "20 FOR I=0 TO 1:NEXT",
                          '30 PRINT"R<";42;">":END',
                          '100 PRINT"R<";ERR;">"', "RUN"]),          # 42 (END keeps line 30 out of the handler)
    Case("tc_resume_next", ["10 ON ERROR GOTO 100", "20 FOO 1,A", "30 A=5",
                            '40 PRINT"R<";A;">"',
                            "100 RESUME NEXT", "RUN"]),              # 5: the trap is resumable
]

# --- Structural / message-text cases (screen-scrape; zerobas + differential) ---
NESTED_ABORT = Case("nested_forced_abort", [
    "10 ON ERROR GOTO 100", "20 B=SQR(-1)",
    '100 PRINT"INHANDLER":C=1/0',
    "RUN",
])  # want "INHANDLER" printed, then a forced abort with the inner "Division by zero"
    # (not a re-trap into line 100) and " in 100"

ON_ERROR_UNDEF = Case("on_error_undef", ["10 ON ERROR GOTO 999", "RUN"])
# want "Undefined line number"-class report at definition time (ex_goto_undef's
# landmark), matching plain GOTO's own undefined-line report (basic/interp.asm
# ex_goto_undef)

RESUME_NOERR = Case("resume_noerr", ["RESUME"])
# want "RESUME without error" (ERR 22); zerobas-only
# text check, not diffed (same policy as error_acceptance.py's family B/C
# message-text cases)

# --- ONEFLG: the stale in-handler flag (spec-basic-oneflg-reset-scope.md) -----
# Every row re-enters with `GOTO 200` into a program tail that re-arms its own
# handler at 200, so ONELIN is fresh and only ONEFLG can decide trap vs
# force-abort. Marker printed -> trapped; `illegal function call in 210` ->
# force-aborted.
#
# The marker is `PRINT"R<";1;">"`, not `PRINT"R<TRAP>"`: the literal form's own
# source echo contains `R<TRAP>`, so a force-aborted case scraped the marker off
# the typed line and scored as a trap. The numeric form's echo yields '";1;"' and
# its output yields '1'; the two never collide. The readout is part of the
# measurement.
ONEFLG_TAIL = ["200 ON ERROR GOTO 300", "210 B=SQR(-1)",
               '300 PRINT"R<";1;">":END']
ONEFLG_CASES = [
    # a nested forced abort must not leave ONEFLG=1 behind
    Case("oneflg_stale", ["10 ON ERROR GOTO 100", "20 B=SQR(-1)", "30 END",
                          "100 C=1/0"] + ONEFLG_TAIL + ["RUN", "GOTO 200"]),
    # two-sided control: identical shape, line 20 does not error, so nothing ever
    # set ONEFLG -- both machines trap here with or without the clear
    Case("oneflg_ctl", ["10 ON ERROR GOTO 100", "20 B=1", "30 END",
                        "100 C=1/0"] + ONEFLG_TAIL + ["RUN", "GOTO 200"]),
    # the handler ENDs the run: no abort anywhere, so clearing on abort alone
    # leaves this red
    Case("oneflg_end", ["10 ON ERROR GOTO 100", "20 B=SQR(-1)", "30 END",
                        "100 END"] + ONEFLG_TAIL + ["RUN", "GOTO 200"]),
    # over-clear guard: a STOP suspends the run, it does not end it. The handler
    # context must survive to the prompt, so this re-entry force-aborts on both
    # machines. Any placement that clears at the prompt / at the run-loop exit
    # (shared by END and STOP) turns this row red.
    Case("oneflg_keep", ["10 ON ERROR GOTO 100", "20 B=SQR(-1)", "30 END",
                         "100 STOP"] + ONEFLG_TAIL + ["RUN", "GOTO 200"]),
    # over-clear guard from the CONT side: after CONT the handler's own RESUME
    # still has to work, which needs ONEFLG intact across the whole suspension.
    Case("oneflg_suspend_resume",
         ["10 ON ERROR GOTO 100", "20 B=SQR(-1)", "30 END", "100 STOP",
          "110 RESUME 120", '120 PRINT"R<";1;">":END', "RUN", "CONT"]),
]
ONEFLG_TRAPS = {"oneflg_stale": True, "oneflg_ctl": True, "oneflg_end": True,
                "oneflg_keep": False, "oneflg_suspend_resume": True}

# Direct `RESUME` readouts -- these read ONEFLG head-on rather than through a
# trap decision: with ONEFLG==0 the RESUME family reports ERR 22 "without error".
ONEFLG_RESUME_DIFF = Case("oneflg_direct_resume", [
    "10 ON ERROR GOTO 100", "20 B=SQR(-1)", "30 END", "100 C=1/0",
    "RUN", "RESUME",
])  # both machines: "RESUME without error" (a stale flag would resume into
    # line 20 and re-raise "division by zero in 100")
ONEFLG_RESUME_ZB = Case("oneflg_falloff", [
    "10 ON ERROR GOTO 100", "20 B=SQR(-1)", "30 END", "100 A=1",
    "RUN", "RESUME",
])  # The handler runs off the end of the program, then a direct RESUME reads the
    # flag head-on. A full two-machine text differential: the reference raises ERR 21
    # "no resume in 100" before its "RESUME without error", and zerobas raises it
    # too, so both lines are compared (docs/archive/spec-basic-oneflg-reset-scope.md §5/§8.3).
    # The abort funnel clears ONEFLG on the way out of the ERR 21 abort
    # (docs/archive/spec-basic-err21-no-resume.md §2.2).

# --- ERR 21 `no resume`: falling off the END still owing a RESUME -------------
# docs/archive/spec-basic-err21-no-resume.md. The run loop's $0000-link exit is a run stop
# when ONEFLG is clear and an error when it is set. Twelve rows; every one arms
# `ON ERROR`, so they live here and not beside the cont2_* family in
# basic_probe_abort_depth.py, whose invariant is that no row may arm `ON ERROR`
# (arming one selects raise_error's trap branch and turns that file into a copy of
# a different gate; see its docstring).
#
# Message text is compared case-folded; both machines print `No RESUME`. The
# wording and the line number are compared exactly, so this is a real differential.
#
# Markers are `PRINT"R<";n;">"`, never a literal: the echo yields `R<";7;">` and
# the output yields `R< 7 >`, so the occurrence counts below cannot be fooled by
# the source echo.
E21 = namedtuple("E21", "label lines anchor want_tail want_r want_counts absent")
E21_H = "10 ON ERROR GOTO 100"     # the arm
E21_E = "20 B=SQR(-1)"             # the erroring line -> traps into 100
# a run suspended inside the handler, the only way ONEFLG reaches the prompt
# (docs/archive/spec-basic-oneflg-reset-scope.md §3 rule 2).
E21_SUSPEND = [E21_H, E21_E, "30 END", "100 STOP", "110 RESUME 120",
               '120 PRINT"R<";5;">":END']
E21_ERRERL = 'PRINT"R<";ERR;",";ERL;">"'

E21_CASES = [
    # -- must raise ------------------------------------------------------------
    # Discriminates which line is named: the handler is 100 and the last executed
    # line is 110. The reference says 110; `CURLINE := ONELIN` (planned in
    # docs/archive/spec-basic-cont-record.md §4) would say 100. A program whose handler
    # line is also its last line cannot tell them apart (spec §2.1(1)).
    E21("e21_falloff", [E21_H, E21_E, "30 END", "100 A=1", "110 A=2",
                        "RUN", E21_ERRERL],
        "RUN", "no resume in 110", "21 , 110", {}, None),
    # the same fact with the handler branching away first...
    E21("e21_falloff_goto", [E21_H, E21_E, "30 END", "100 GOTO 200", "200 A=2",
                             "RUN", E21_ERRERL],
        "RUN", "no resume in 200", "21 , 200", {}, None),
    # ...and with a live GOSUB frame, which changes nothing.
    E21("e21_falloff_gosub", [E21_H, E21_E, "30 END", "100 GOSUB 200",
                              "200 A=2", "RUN", E21_ERRERL],
        "RUN", "no resume in 200", "21 , 200", {}, None),
    # -- the CONT resume point -------------------------------------------------
    # Discriminates where the abort records: the fall-off position, not ra_abort's
    # SAVTXT. A SAVTXT record would resume at line 110's last statement and reprint
    # `R< 8 >`; a fresh-line record would reprint `R< 7 >` as well. The reference
    # reprints neither, so both counts stay 1 (spec §2.1(2)).
    E21("e21_cont", [E21_H, E21_E, "30 END", "100 A=1",
                     '110 PRINT"R<";7;">":PRINT"R<";8;">"', "RUN", "CONT"],
        "RUN", "r< 7 >|r< 8 >|no resume in 110", None,
        {"R< 7 >": 1, "R< 8 >": 1}, None),
    # ...and the point is not consumed: the second CONT is silent too. This row
    # alone cannot see a wrong record (the resumed run stops again and re-records);
    # e21_cont above can.
    E21("e21_cont_twice", [E21_H, E21_E, "30 END", "100 A=1",
                           '110 PRINT"R<";7;">"', "RUN", "CONT", "CONT"],
        "RUN", "r< 7 >|no resume in 110", None, {"R< 7 >": 1}, None),
    # -- the err_msgtab entry (a second raiser, free) ---------------------------
    E21("e21_error_n", ["ERROR 21"], "ERROR 21", "no resume", None, {}, None),
    E21("e21_error_n_prog", ["10 ERROR 21", "RUN", E21_ERRERL],
        "RUN", "no resume in 10", "21 , 10", {}, None),
    # -- must not raise --------------------------------------------------------
    # The placement row. A typed line ends by falling through dir_line's own $0000
    # link into the exit the raiser hooks, so without the DIRECTF gate a benign
    # `PRINT 1` at a `Break in 100` prompt aborts with `no resume`. It also guards
    # the other side: with ONEFLG cleared at the prompt, the typed line kills the
    # handler context and the CONT reports `resume without error in 110` instead
    # of reaching 120 (spec §2.2, row c1).
    E21("e21_typed", E21_SUSPEND + ["RUN", "PRINT 1", "CONT"],
        "CONT", "r< 5 >", "5", {"R< 5 >": 1}, "no resume"),
    # its green control: identical, without the typed line. A red e21_typed beside
    # a green e21_ctl_typed says the typed line is what did it, not the suspension
    # shape.
    E21("e21_ctl_typed", E21_SUSPEND + ["RUN", "CONT"],
        "CONT", "r< 5 >", "5", {"R< 5 >": 1}, "no resume"),
    # no handler armed at all -> falling off the end is an ordinary silent stop.
    E21("e21_ctl_nohandler", ["10 A=1", "20 A=2", "RUN", E21_ERRERL],
        "RUN", "", "0 , 0", {}, "no resume"),
    # the handler ENDs the run deliberately -> silent, and ERR/ERL keep the
    # original error (5 in 20), which proves nothing re-raised.
    E21("e21_ctl_end", [E21_H, E21_E, "30 END", "100 A=1", "110 END",
                        "RUN", E21_ERRERL],
        "RUN", "", "5 , 20", {}, "no resume"),
    # the RESUME was paid, and the run then falls off the end anyway -> silent.
    # Pins the rule as "falling off still owing a RESUME" rather than "falling off
    # out of a handler".
    E21("e21_ctl_resume", [E21_H, E21_E, "30 GOTO 200", "100 RESUME NEXT",
                           "200 A=3", "RUN", E21_ERRERL],
        "RUN", "", "0 , 20", {}, "no resume"),
]

# --- ONELIN: what disarms `ON ERROR` (spec-basic-onelin-reset-scope.md) -------
# The §7 reset-scope cases below are confounded for placement: each types a
# program line between the direct-mode arm and the trigger, so "the edit disarmed
# it" and "RUN/CLEAR disarmed it" are indistinguishable there. These rows type the
# whole program first and arm last, so every trigger is measured alone.
#
# Measured rule (VG-8020): `ON ERROR` is disarmed exactly when the variable table
# is cleared -- RUN, NEW, CLEAR (direct-mode and in-run, so MAXFILES too) and
# every program edit. Nothing else disarms it.
#
# The `edit_append` row rules out "ONELIN holds a resolved link address,
# invalidated when what it points into moves": appending line 200 moves nothing
# and the reference disarms anyway.
# Markers are `PRINT"R<";1;">"`, never a literal (see ONEFLG above).
ONELIN_H = '100 PRINT"R<";1;">"'      # the handler line
ONELIN_E = "10 B=SQR(-1)"             # the erroring line
ONELIN_CASES = [
    # -- direct-mode triggers, no edit between the arm and the trigger ---------
    Case("onelin_ctl_goto", [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", "GOTO 10"]),
    Case("onelin_run_arm", [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", "RUN"]),
    Case("onelin_clear_direct",
         [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", "CLEAR", "GOTO 10"]),
    Case("onelin_print_direct",
         [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", "PRINT 0", "GOTO 10"]),
    # -- program EDITS, arm already in place -----------------------------------
    Case("onelin_edit_retype",
         [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", ONELIN_E, "GOTO 10"]),
    Case("onelin_edit_append",
         [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", "200 REM", "GOTO 10"]),
    # -- in-run triggers -------------------------------------------------------
    Case("onelin_inrun_clear", ["10 ON ERROR GOTO 100", "20 CLEAR",
                                "30 B=SQR(-1)", "40 END", ONELIN_H, "RUN"]),
    Case("onelin_inrun_ctl", ["10 ON ERROR GOTO 100", "20 REM CLEAR",
                              "30 B=SQR(-1)", "40 END", ONELIN_H, "RUN"]),
    Case("onelin_inrun_rearm", ["10 ON ERROR GOTO 100", "20 CLEAR",
                                "25 ON ERROR GOTO 100", "30 B=SQR(-1)",
                                "40 END", ONELIN_H, "RUN"]),
    Case("onelin_inrun_dim", ["10 ON ERROR GOTO 100", "20 DIM Q(50)",
                              "30 B=SQR(-1)", "40 END", ONELIN_H, "RUN"]),
    Case("onelin_inrun_str", ["10 ON ERROR GOTO 100", '20 A$="X"+"Y"',
                              "30 B=SQR(-1)", "40 END", ONELIN_H, "RUN"]),
    Case("onelin_stop_cont", ["10 ON ERROR GOTO 100", "20 STOP",
                              "30 B=SQR(-1)", "40 END", ONELIN_H, "RUN", "CONT"]),
    Case("onelin_clear_before_arm", ["10 ON ERROR GOTO 100", "20 B=SQR(-1)",
                                     "30 END", ONELIN_H, "CLEAR", "RUN"]),
]
# The reference's recorded answers, oracle-locked so a row that starts reading
# differently trips the gate instead of quietly redefining the target.
# False = the handler was disarmed. The "must NOT" rows are what make the
# placement load-bearing (a cheap-but-wrong placement passes every "must" row).
ONELIN_FIRES = {
    "onelin_ctl_goto": True,            # control: the shape itself works
    "onelin_run_arm": False,            # RUN disarms -- measured, not assumed
    "onelin_clear_direct": False,       # must disarm
    "onelin_print_direct": True,        # must not
    "onelin_edit_retype": False,        # must disarm
    "onelin_edit_append": False,        # must disarm (rules out the "it moved" theory)
    "onelin_inrun_clear": False,        # must disarm
    "onelin_inrun_ctl": True,           # must not (REMmed-out control)
    "onelin_inrun_rearm": True,         # must not: a re-arm restores the trap, so
                                        # the CLEAR zeroed the arm, not a "mode"
    "onelin_inrun_dim": True,           # must not: keeps the zero out of ary_reset
    "onelin_inrun_str": True,           # must not: ...and out of heap_reset
    "onelin_stop_cont": True,           # must not: a suspension is not a reset
    "onelin_clear_before_arm": True,    # must not: a CLEAR before the arm
}
# One row cannot be judged on the marker. Inserting a line before the erroring
# line moves the handler line; a stale ONELIN link would follow into the moved
# text and branch wild (`syntax error in 4850`, a line that does not exist).
# Marker-wise that is "did not fire", which agrees with the reference while doing
# something far worse. So this row is judged on the abort line number: both
# machines must report the error at line 10.
ONELIN_INSERT = Case("onelin_edit_insert",
                     [ONELIN_H, ONELIN_E, "ON ERROR GOTO 100", "5 REM", "GOTO 10"])

# --- what an error leaves behind ------------------------------------------------
# RUN n clears before it looks for line n; a GOSUB to a missing line pushes no frame; a typed
# number naming no line changes nothing (CONT and RND go on); a non-number after ON ERROR GOTO
# is GOTO 0. Scored with the numeric facts: the value is the VG-8020's.
AFTER_STOP = '10 X=5:PRINT RND(1):STOP:PRINT"R<";X;">"'
AFTER_CASES = [
    Case("after_run_var", ["10 X=5:STOP", "RUN", "RUN 15", 'PRINT"R<";X;">"']),
    Case("after_run_cont", [AFTER_STOP, "RUN", "RUN 15", 'PRINT"R<";7;">"', "CONT"]),
    Case("after_gosub", ["10 ON ERROR GOTO 90", "20 GOSUB 65000:W=W+1:RETURN",
                         '90 IF ERR=3 THEN PRINT"R<";W;">":END', "95 RESUME NEXT", "RUN"]),
    Case("after_ongosub", ["10 ON ERROR GOTO 90", "20 ON 1 GOSUB 65000:W=W+1:RETURN",
                           '90 IF ERR=3 THEN PRINT"R<";W;">":END', "95 RESUME NEXT", "RUN"]),
    Case("after_del_cont", [AFTER_STOP, "RUN", "20", "CONT"]),
    Case("after_del_rnd", ["10 A=RND(1):STOP", "RUN", "20", 'PRINT"R<";INT(RND(1)*1000);">"']),
    Case("after_edit_rnd", ["10 A=RND(1):STOP", "RUN", "20 REM", 'PRINT"R<";INT(RND(1)*1000);">"']),
    Case("after_onerr_var", ["10 ON ERROR GOTO 100", "20 ERROR 200", "100 ON ERROR GOTO A",
                             "RUN", 'PRINT"R<";ERR;ERL;">"']),
    # SWAP creates a new second variable and then raises, so the retry exchanges.
    Case("after_swap_new", ["10 ON ERROR GOTO 100", "20 A=1:SWAP A,B",
                            '30 PRINT"R<";A;B;">":END', "100 RESUME", "RUN"]),
]

# --- §7 reset-scope cases (packet §7; answered by the ONELIN rows above) ------
# A handler armed via direct mode (never touched by the program body), then a
# reset hook, then a fresh minimal erroring program. Straight differential, no
# hardcoded expectation.
RESET_SCOPE_CASES = [
    Case("reset_scope_run", [
        ONELIN_H,
        "ON ERROR GOTO 100",
        "10 B=SQR(-1)",
        "RUN",
    ]),
    Case("reset_scope_new", [
        ONELIN_H,
        "ON ERROR GOTO 100",
        "NEW",
        "10 B=SQR(-1)",
        "RUN",
    ]),
    Case("reset_scope_clear", [
        ONELIN_H,
        "ON ERROR GOTO 100",
        "10 B=SQR(-1)",
        "CLEAR",
        "RUN",
    ]),
]
# The reference's recorded answers. Judged on the numeric marker like every other
# row and oracle-locked: a literal marker line `100 PRINT"R<LEAKED>"` is matched by
# its own source echo on every machine, so such a test is vacuous (a claim in
# spec-basic-filechan-alloc.md §5d.5 that the reference fires the handler on
# reset_scope_clear was read off one).
RESET_SCOPE_FIRES = {"reset_scope_run": False, "reset_scope_new": False,
                     "reset_scope_clear": False}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", default=REF_MACHINE, help="reference oracle machine")
    ap.add_argument("--zb-machine", dest="zb_machine", default=ZB_MACHINE,
                    help="zerobas machine")
    ap.add_argument("--only", help="run only cases whose label contains this substring")
    ap.add_argument("--ref-only", action="store_true", help="oracle-lock only")
    ap.add_argument("--boot-per-case", dest="boot_per_case", action="store_true")
    args = ap.parse_args()
    batch = not args.boot_per_case
    ok = True

    def sel(cases):
        return [c for c in cases if not args.only or args.only in c.label]

    # ---------------- numeric-fact cases: differential vs the VG-8020 ----------
    want_num = {
        # PRINT renders ";"-separated numerics with sign-spaces: `PRINT ERR;",";ERL`
        # -> " 5 , 30 " (read_R strips only the outer edges).
        "trap_erl": "5 , 30", "resume_bare": "2", "resume_zero": "2",
        "resume_next_sameline": "9", "resume_next_eol": "99",
        # trap-class (a statement-level syntax error TRAPS, ERR 2 -- ERR 13 for
        # the one string-lvalue shape, ERR 1 only for a genuine bare NEXT)
        "tc_for_num": "2", "tc_for_str": "13", "tc_for_paren": "2",
        "tc_for_kw": "2", "tc_for_bare": "2", "tc_for_noeq": "2",
        "tc_for_noto": "2", "tc_next_junk": "2", "tc_next_nofor": "1",
        "tc_swap": "2", "tc_unknown": "2", "tc_bareword": "2", "tc_juxt": "2",
        "tc_dangling": "2", "tc_for_ok": "42", "tc_resume_next": "5",
        "after_run_var": "0", "after_run_cont": "7", "after_gosub": "1", "after_ongosub": "1",
        "after_del_cont": "5", "after_del_rnd": "106", "after_edit_rnd": "595",
        "after_onerr_var": "200  20", "after_swap_new": "0  1",
    }
    ncases = [c for c in sel(NUM_CASES + TRAPCLASS_CASES + AFTER_CASES) if c.label in want_num]
    if ncases:
        specs = [("direct", c.lines) for c in ncases]
        print(f"--- numeric-fact oracle-lock ({args.machine}) ---")
        if args.ref_only:
            ref = omsx_repl.run_cases(args.machine, specs, batch=batch,
                                      reset=("NEW", "CLS"))
            zb = [None] * len(ncases)
            verdicts = [read_R(r) == want_num[c.label]
                        for c, r in zip(ncases, ref)]
        else:
            # run_differential, not two run_cases calls (same reason as the onelin
            # family below). `tc_next_nofor` once read `";ERR;"`, the echo of its own
            # `100 PRINT"R<";ERR;">"` (read_R falls back to it when no result row
            # exists), and the screen said why:
            #
            #     ZBN ERROR GOTO 100      <- `10 O` was EATEN by the injector
            #     syntax error
            #     ZB20 NEXT
            #     next without for in 20  <- so nothing was armed, nothing printed
            #
            # The line was not delivered. openMSX is deterministic, so a harness
            # race reproduces exactly and "it fails every time" is not evidence that
            # it is semantic. The self-heal re-runs any disagreeing row
            # boot-per-case and re-judges it, so the verdicts equal a full
            # boot-per-case run: a delivery mangle costs one pair of boots and a
            # real divergence still fails.
            def num_ok(i, r, z):
                want = want_num[ncases[i].label]
                got_r = read_R(r)
                return got_r == want and read_R(z) == got_r
            verdicts, ref, zb = omsx_repl.run_differential(
                args.machine, args.zb_machine, specs, num_ok,
                batch=batch, reset=("NEW", "CLS"))
        ref_val = {}
        for c, r in zip(ncases, ref):
            got = read_R(r)
            ref_val[c.label] = got
            want = want_num[c.label]
            good = got == want
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} {c.label:24} ref={got!r} (want {want!r})")
        if not args.ref_only:
            print(f"\n--- numeric-fact: zerobas == reference ({args.zb_machine}) ---")
            for c, r in zip(ncases, zb):
                got = read_R(r)
                want = ref_val.get(c.label)
                # judged on the self-healed raws (run_differential replaced any
                # disagreeing row's capture with its boot-per-case re-run), so
                # this verdict equals a full boot-per-case run.
                good = got is not None and got == want
                ok = ok and good
                print(f"{'PASS' if good else 'FAIL':5} {c.label:24} zb={got!r} ref={want!r}")

    # ---------------- resume_line: RESUME <line> branches + skips intervening ---
    # RESUME <line> must branch to <line> (line 40) and skip the intervening
    # statement (line 30's "R< 1 ...>"). Line 40 prints "R< ERR / ERL >": after any
    # RESUME the reference resets ERR to 0 but keeps ERL (measured on the VG-8020,
    # all four RESUME forms -> "0 / 20"). Gated on both machines: line 30 skipped,
    # ERR reset to 0, ERL kept at 20.
    if not args.only or "resume_line" in (args.only or ""):
        rl = next(c for c in NUM_CASES if c.label == "resume_line")
        print(f"\n--- resume_line: RESUME <line> -> 40, skip 30, ERR->0, ERL kept ---")
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            raw = omsx_repl.run_case(machine, "direct", rl.lines)
            markers = [m.strip() for m in re.findall(r"R<([^<>]*)>", raw or "")]
            skipped = not any(m.startswith("1") for m in markers)  # "R< 1 >" must not appear
            errerl = markers[-1] if markers else None               # "0 / 20"
            parts = [p.strip() for p in (errerl or "").split("/")]
            err_reset = len(parts) == 2 and parts[0] == "0"         # ERR reset to 0
            erl_kept = len(parts) == 2 and parts[1] == "20"         # ERL kept at 20
            good = skipped and err_reset and erl_kept
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [{tag}] resume_line line-30-skipped="
                  f"{skipped} (want True); ERR/ERL-after-RESUME={errerl!r} "
                  f"(want '0 / 20': ERR reset, ERL kept)")

    # ---------------- on_error_goto_0: handler disabled ------------------------
    if not args.only or "on_error_goto_0" in (args.only or ""):
        oe0 = next(c for c in NUM_CASES if c.label == "on_error_goto_0")
        print(f"\n--- on_error_goto_0: GOTO 0 disables -> S1 abort, handler skipped ---")
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            raw = omsx_repl.run_case(machine, "direct", oe0.lines)
            handled = "R<7>" in (raw or "")
            aborted_at_30 = in_line_number(raw) == "30"
            good = (not handled) and aborted_at_30
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [{tag}] on_error_goto_0 "
                  f"handled={handled} (want False) in-line={in_line_number(raw)!r} "
                  f"(want '30')")

    # ---------------- nested forced abort: inner message -----------------------
    if not args.only or "nested" in (args.only or ""):
        print(f"\n--- nested_forced_abort: error inside handler -> forced abort, INNER msg ---")
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            raw = omsx_repl.run_case(machine, "direct", NESTED_ABORT.lines)
            entered = "INHANDLER" in (raw or "")
            good = entered
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [{tag}] nested_forced_abort "
                  f"entered-handler={entered} (want True)")
        # the message text is checked on zerobas alone (not diffed)
        if not args.ref_only:
            raw = omsx_repl.run_case(args.zb_machine, "direct", NESTED_ABORT.lines)
            has_msg = "division by zero" in (raw or "").lower()
            in100 = in_line_number(raw) == "100"
            good = has_msg and in100
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [zb]  nested_forced_abort "
                  f"message contains 'Division by zero'={has_msg}, in-line={in_line_number(raw)!r} "
                  f"(want '100')")

    # ---------------- ON ERROR GOTO <undefined> ---------------------------------
    if not args.only or "on_error_undef" in (args.only or ""):
        print(f"\n--- on_error_undef: ON ERROR GOTO <undefined line> ---")
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            raw = omsx_repl.run_case(machine, "direct", ON_ERROR_UNDEF.lines)
            undef = "undefined line number" in (raw or "").lower()
            ok = ok and undef
            print(f"{'PASS' if undef else 'FAIL':5} [{tag}] on_error_undef "
                  f"'Undefined line number' present={undef} (want True)")

    # ---------------- RESUME without error (ERR 22), zerobas-only text ---------
    if not args.only or "resume_noerr" in (args.only or ""):
        print(f"\n--- resume_noerr: bare RESUME with no active trap -> ERR 22 ---")
        raw = omsx_repl.run_case(args.zb_machine, "direct", RESUME_NOERR.lines)
        has_msg = "resume without error" in (raw or "").lower()
        ok = ok and has_msg
        print(f"{'PASS' if has_msg else 'FAIL':5} [zb] resume_noerr "
              f"message contains 'RESUME without error'={has_msg}")

    # ---------------- ERROR n regression (S2a) ----------------------------------
    if not args.only or "error_n_regression" in (args.only or ""):
        print(f"\n--- error_n_regression: ERROR 5 still reports correctly (S2a) ---")
        raw = omsx_repl.run_case(args.zb_machine, "direct", ["ERROR 5"])
        has_msg = "illegal function call" in (raw or "").lower()
        no_inline = in_line_number(raw) is None
        good = has_msg and no_inline
        ok = ok and good
        print(f"{'PASS' if good else 'FAIL':5} [zb] error_n_regression "
              f"message={has_msg} in-line={in_line_number(raw)!r} (want None, direct mode)")

    # ---------------- ERROR n argument validation --------------------------------
    # The faithful ERROR <n> domain is 1..255 (measured on the VG-8020): 0, 256, and
    # any value out of range within int16 raise ERR 5 (illegal function call), while
    # 1..255 raise that code verbatim. Straight ERR-value differential (via a
    # handler). |n| that overflows int16 (e.g. 32768 -> ref ERR 6 Overflow, zb ERR 5)
    # is a separate int-arg-coercion seam, out of scope here (zerobas does not
    # overflow-check int-arg coercion for any statement).
    if not args.only or "error_arg" in (args.only or ""):
        print(f"\n--- error_arg: ERROR <n> domain 1..255 else ERR 5 (int16 range) ---")
        arg_cases = ["0", "256", "-1", "1000", "32767", "-32768",  # -> 5
                     "1", "5", "200", "255"]                       # -> verbatim
        for n in arg_cases:
            prog = ["10 ON ERROR GOTO 100", f"20 ERROR {n}",
                    '100 PRINT"A<";ERR;">"', "RUN"]
            ref = omsx_repl.run_case(args.machine, "direct", prog)
            rv = (re.findall(r"A<([^<>]*)>", ref or "") or [None])[-1]
            rv = rv.strip() if rv else None
            if args.ref_only:
                print(f"  [ref] ERROR {n:>6} -> ERR {rv!r}")
                continue
            zbc = omsx_repl.run_case(args.zb_machine, "direct", prog)
            zv = (re.findall(r"A<([^<>]*)>", zbc or "") or [None])[-1]
            zv = zv.strip() if zv else None
            good = zv == rv
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} ERROR {n:>6} -> zb ERR {zv!r} "
                  f"ref ERR {rv!r}")

    # ---------------- err_msgtab bound: the last in-table code, and the first out
    # `raise_error`'s range test and the table's length are one fact in two places
    # (`cp ERR_MSGTAB_N`, derived from the table, basic/missing.asm), and they have
    # drifted before: an entry past the test is dead table. `ERROR 23..26` straddle
    # the bound, so the row catches a drift in either direction.
    #
    # Message text differential, compared case-insensitively: only the wording is the
    # claim. Both sides must read something: a row where both scrape None would
    # otherwise score PASS while measuring nothing. The disk codes 50..69 are not
    # gated here.
    if not args.only or "msgtab_bound" in (args.only or ""):
        print(f"\n--- msgtab_bound: ERROR 23..26 message text (the table's last entry) ---")
        bound_cases = ["ERROR 23", "ERROR 24", "ERROR 25", "ERROR 26"]
        specs = [("direct", [c]) for c in bound_cases]
        ref = omsx_repl.run_cases(args.machine, specs, batch=batch, reset=("NEW", "CLS"))
        if args.ref_only:
            for c, r in zip(bound_cases, ref):
                print(f"  [ref] {c:<9} -> {omsx_repl.screen_tail(r, c)!r}")
        else:
            zb = omsx_repl.run_cases(args.zb_machine, specs, batch=batch,
                                     reset=("NEW", "CLS"))
            for c, r, z in zip(bound_cases, ref, zb):
                rt = omsx_repl.screen_tail(r, c)
                zt = omsx_repl.screen_tail(z, c)
                read = rt is not None and zt is not None   # neither side may be blind
                good = read and rt.lower() == zt.lower()
                ok = ok and good
                print(f"{'PASS' if good else 'FAIL':5} {c:<9} zb {zt!r} ref {rt!r}"
                      f"{'' if read else '  <- UNREADABLE on one side, not a measurement'}")

    # ---------------- ONEFLG: the stale in-handler flag ------------------------
    # Oracle-lock against the measured want (spec §2's table) and a differential,
    # the same shape the numeric-fact family uses. `oneflg_keep` /
    # `oneflg_suspend_resume` want the opposite of the others: they fail if the
    # clear is placed anywhere that also catches a STOP.
    ofcases = sel(ONEFLG_CASES)
    if ofcases:
        print(f"\n--- D-ONEFLG reset scope: abort/END clear it, a STOP must NOT ---")
        specs = [("direct", c.lines) for c in ofcases]
        ref = omsx_repl.run_cases(args.machine, specs, batch=batch, reset=("NEW", "CLS"))
        ref_trap = {}
        for c, r in zip(ofcases, ref):
            got = read_R(r) == "1"            # "1" only from the PRINTed marker
            ref_trap[c.label] = got
            want = ONEFLG_TRAPS[c.label]
            good = got == want
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [ref] {c.label:22} trapped={got} "
                  f"(want {want})")
        if not args.ref_only:
            zb = omsx_repl.run_cases(args.zb_machine, specs, batch=batch,
                                     reset=("NEW", "CLS"))
            for c, r in zip(ofcases, zb):
                got = read_R(r) == "1"
                good = got == ref_trap[c.label] and got == ONEFLG_TRAPS[c.label]
                ok = ok and good
                print(f"{'PASS' if good else 'FAIL':5} [zb]  {c.label:22} trapped={got} "
                      f"(ref={ref_trap[c.label]}, want {ONEFLG_TRAPS[c.label]})")

    # ---------------- ONEFLG: the direct-RESUME readouts -----------------------
    if not args.only or "oneflg" in (args.only or ""):
        print(f"\n--- D-ONEFLG direct RESUME: ERR 22 == the flag is already 0 ---")
        # differential: after a nested forced abort both machines must answer a
        # typed RESUME with "RESUME without error", compared case-insensitively.
        # Both sides must read something: a row where both
        # scrape nothing would otherwise score PASS while measuring nothing.
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            raw = omsx_repl.run_case(machine, "direct", ONEFLG_RESUME_DIFF.lines)
            said = "resume without error" in (raw or "").lower()
            ok = ok and said
            print(f"{'PASS' if said else 'FAIL':5} [{tag}] oneflg_direct_resume "
                  f"'RESUME without error'={said} (want True)")
        # oneflg_falloff: a full two-machine text differential. The reference
        # prints ERR 21 first and zerobas raises it too, so both lines are compared,
        # case-folded.
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            low = (omsx_repl.run_case(machine, "direct",
                                      ONEFLG_RESUME_ZB.lines) or "").lower()
            raised = "no resume in 100" in low     # the fall-off is an error...
            said = "resume without error" in low   # ...and it cleared ONEFLG (abort funnel)
            good = raised and said
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [{tag}] oneflg_falloff "
                  f"'No RESUME in 100'={raised} 'RESUME without error'={said} "
                  f"(want True/True -- falling off the end while still owing a "
                  f"RESUME aborts, and the abort ends the handler context)")

    # ---------------- ERR 21: `no resume` (spec-basic-err21-no-resume.md) ------
    e21cases = [c for c in E21_CASES if not args.only or args.only in c.label]
    if e21cases:
        print("\n--- D-ERR21: falling off the END still owing a RESUME ---")

        # The readout is part of the measurement, and this trim lets these rows anchor
        # on a command that is not the last one. omsx_repl.screen_tail ends the tail
        # at a row that equals a prompt: true on the reference, where "Ok" gets its
        # own row, but not on zerobas, which prints "ZB" as a prefix of the next echo
        # row ("ZBCONT"). Gates that anchor on the last command end at a bare prompt
        # row either way. These rows must read the abort text and then print ERR/ERL,
        # so they anchor mid-script. Cut at the first row that begins a new prompt:
        # anything at or after it belongs to a later command, and no expected value
        # here starts with a prompt.
        def _cut(tail):
            out = []
            for row in tail.split("|"):
                if row == "ok" or row.startswith("zb"):
                    break
                out.append(row)
            return "|".join(out)

        def e21_facts(c, raw):
            """(tail, r, counts) -- the compared readout. Text case-folded."""
            tail = omsx_repl.screen_tail(raw, c.anchor)
            return ((tail if tail is None else _cut(tail.strip().lower())),
                    read_R(raw),
                    {m: (raw or "").count(m) for m in c.want_counts})

        # Boot-per-case (run_case), not batched: half these rows suspend a run and
        # resume it from the prompt, and such a row flaked once on a shared boot (see
        # the onelin note below): two extra REPL round trips are two extra chances
        # to be raced.
        for c in e21cases:
            ref_f = None
            for machine, tag in ([(args.machine, "ref")] +
                                 ([(args.zb_machine, "zb")] if not args.ref_only else [])):
                raw = omsx_repl.run_case(machine, "direct", c.lines)
                tail, r, counts = e21_facts(c, raw)
                # `absent` is a whole-screen check and lets the must-not rows say why
                # they failed. Deleting the DIRECTF gate and restoring the ONEFLG
                # clear at the prompt both turn e21_typed red, and both show the same
                # `resume without error in 110` at the CONT anchor: the spurious ERR
                # 21 the missing gate raises aborts through the abort funnel, which
                # clears ONEFLG, which is what the restored clear does directly. The
                # tail alone cannot tell them apart; the spurious message, printed
                # earlier against the typed line, can (measured).
                seen = c.absent is not None and c.absent in (raw or "").lower()
                good = (tail == c.want_tail and counts == c.want_counts
                        and not seen)
                if c.want_r is not None:
                    good = good and r == c.want_r
                if ref_f is not None:
                    good = good and (tail, r, counts, seen) == ref_f
                else:
                    ref_f = (tail, r, counts, seen)
                ok = ok and good
                extra = f" counts={counts}" if c.want_counts else ""
                extra += f" {c.absent!r}-seen={seen}" if c.absent else ""
                print(f"{'PASS' if good else 'FAIL':5} [{tag}] {c.label:20} "
                      f"tail={tail!r} (want {c.want_tail!r}) r={r!r}"
                      f"{extra}")

    # ---------------- ONELIN: what disarms ON ERROR ----------------------------
    olcases = sel(ONELIN_CASES)
    if olcases:
        print(f"\n--- D-ONELIN: the variable-clear disarm (spec §3, oracle-locked) ---")
        specs = [("direct", c.lines) for c in olcases]
        # run_differential, not two run_cases calls: `onelin_stop_cont` flaked once
        # in a shared boot (zb scored "did not fire"; boot-per-case it fires on both
        # machines). A row that suspends a run and resumes it from the prompt has two
        # extra REPL round trips to be raced on a batched timeline. The self-heal
        # re-runs any row that misses the oracle-lock boot-per-case, so the verdicts
        # equal a full boot-per-case run and a flake costs one pair of boots, not a
        # red gate.
        def ol_ok(i, r, z):
            want = ONELIN_FIRES[olcases[i].label]
            return (read_R(r) == "1") == want and (read_R(z) == "1") == want
        if args.ref_only:                       # oracle-lock only
            ref = omsx_repl.run_cases(args.machine, specs, batch=batch,
                                      reset=("NEW", "CLS"))
            zb, verdicts = [None] * len(ref), [
                (read_R(r) == "1") == ONELIN_FIRES[c.label]
                for c, r in zip(olcases, ref)]
        else:
            verdicts, ref, zb = omsx_repl.run_differential(
                args.machine, args.zb_machine, specs, ol_ok,
                batch=batch, reset=("NEW", "CLS"))
        for c, r, z, v in zip(olcases, ref, zb, verdicts):
            want = ONELIN_FIRES[c.label]
            ok = ok and v
            zbs = "n/a" if args.ref_only else str(read_R(z) == "1")
            print(f"{'PASS' if v else 'FAIL':5} {c.label:26} "
                  f"ref={read_R(r) == '1'} zb={zbs} (want {want})")

    # ---------------- ONELIN: the stale-pointer row, judged on the line --------
    if not args.only or "onelin" in (args.only or ""):
        print(f"\n--- D-ONELIN edit_insert: judged on the ABORT LINE, not the marker ---")
        for machine, tag in ([(args.machine, "ref")] +
                             ([(args.zb_machine, "zb")] if not args.ref_only else [])):
            raw = omsx_repl.run_case(machine, "direct", ONELIN_INSERT.lines)
            fired = read_R(raw) == "1"
            line = in_line_number(raw)
            good = (not fired) and line == "10"
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [{tag}] onelin_edit_insert "
                  f"fired={fired} (want False) abort-line={line!r} (want '10' -- a "
                  f"stale ONELIN branches WILD into the moved text and reports a "
                  f"line that does not exist)")

    # ---------------- §7 reset-scope: raw differential, no hardcoded want ------
    rscases = sel(RESET_SCOPE_CASES)
    if rscases:
        print(f"\n--- §7 reset-scope (ANSWERED by D-ONELIN; oracle-locked) ---")
        specs = [("direct", c.lines) for c in rscases]
        ref = omsx_repl.run_cases(args.machine, specs, batch=batch, reset=("NEW", "CLS"))
        for c, r in zip(rscases, ref):
            got = read_R(r) == "1"
            want = RESET_SCOPE_FIRES[c.label]
            good = got == want
            ok = ok and good
            print(f"{'PASS' if good else 'FAIL':5} [ref] {c.label:20} "
                  f"handler-fired={got} (want {want})")
        if not args.ref_only:
            zb = omsx_repl.run_cases(args.zb_machine, specs, batch=batch, reset=("NEW", "CLS"))
            for c, r, rr in zip(rscases, zb, ref):
                got = read_R(r) == "1"
                want = RESET_SCOPE_FIRES[c.label]
                good = got == (read_R(rr) == "1") and got == want
                ok = ok and good
                print(f"{'PASS' if good else 'FAIL':5} [zb]  {c.label:20} "
                      f"handler-fired={got} (ref={read_R(rr) == '1'}, want {want})")

    print("\nALL PASS" if ok else "\nSOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
