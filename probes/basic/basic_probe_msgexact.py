#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Error-MESSAGE TEXT characterization -- the exact wording, on both references.

Zerobas used to keep house-style wording and never compared message text to the
reference (probes/basic/error_acceptance.py states that policy). The policy is
reversed: zerobas wants the exact reference message for every error, and this
probe is the denominator for that.

It measures the references, not zerobas's correctness: what exactly an MSX1
prints for error n, per machine, verbatim. The default walk also captures the zb
side, as the current-state column of a characterization table, not as pass/fail.

`--gate` compares zb against REF_TEXT, an embedded lock, not a fresh reference
reading. `--relock` re-measures both machines and diffs them against that lock,
so the two halves cannot drift into agreeing with each other: the reference half
is a constant that a separate mode has to keep reproducing. Without `--relock`
the gate would agree with itself.

The instrument: `ERROR n` in direct mode
========================================
`ERROR n` raises code n through the same dispatcher every real site funnels
into, prints its message, and returns to the prompt. A direct-mode walk over n
enumerates the whole message table in one boot per machine, with no per-site
trigger to invent. Codes are walked contiguously (1..26), not sampled: a gap in
the walk is where a wrong answer hides.

26 is one past the documented last entry (25, `Line buffer overflow`). It is the
control that proves the walk can see the table's end: if 26 reads the same as
25, the readout is not tracking the table.

The disk range (50..64) is a second, separate walk. The VG-8020 has no disk ROM
but answers 50..59 verbatim and falls to `Unprintable error` only from 60, while
the CF-3300 answers all of it with real disk wording. That disagreement shows
each machine is read on its own terms rather than one answer echoed for both. A
row where both refs agree in 60..64 would be the suspicious one.

What this probe cannot reach
============================
Four messages are not `ERROR n`-reachable and are not in the code walk:

  `Break`             CTRL-STOP / the STOP statement, not an ERR code at all
  `?Redo from start`  INPUT re-prompt -- needs interactive data entry
  `?Extra ignored`    INPUT surplus -- same
  `Verify error`      cassette VERIFY -- needs a tape image

The EXTRA battery covers the first three and the `verify` battery the last. An
unmeasured message stays unmeasured in the output table, spelled `<not-measured>`,
and is not taken from a published reference.

Readout
=======
`omsx_repl.screen_tail(raw, cmdline)` -- the rows between the echoed command and
the next prompt.

Two distinct empty sentinels, always. `None` = the echo row was never found, i.e.
the machine never ran the case (a wedge, a date prompt, a SCREEN-1 name table
read through a SCREEN-0 scraper). `""` = the case ran and printed nothing.
Collapsing them would report a dead machine as "this code is silent". They print
as `<none>` and `<empty>`.

Self-check: the readout must be able to disagree
================================================
`--selfcheck` runs before the walk and fails the whole run if it does not hold.
Two codes with known-different wording (2 `Syntax error`, 11 `Division by zero`)
must read back different strings on the same machine. A readout that returns a
constant (the scraper landing on the prompt row, say) would otherwise report
perfect agreement across all 41 rows.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))   # bas_tokenise
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
from bas_tokenise import make_multiline_program  # noqa: E402
from cas_encode import build_cas_basic  # noqa: E402
from omsx_run import _tcl_dquote  # noqa: E402
# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "lib"))
import omsx_preflight  # noqa: E402

OMSX = (os.environ.get("OPENMSX") or shutil.which("openmsx")
        or "/opt/homebrew/bin/openmsx")

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")
SRC_DSK = os.path.join(REPO, "disk", "test720.dsk")

# side -> how to drive it. Mirrors basic_probe_lnblank.py's SIDES. The CF-3300's
# leading "" is its boot date prompt (a bare CR accepts the default; at the BASIC
# prompt every later one is a no-op). Its 4.5 s cadence is measured: shorter ones
# ate keystrokes. `SCREEN 0` is explicit because the CF-3300 boots Disk BASIC in
# SCREEN 1, whose name table this scraper does not read.
SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW", "SCREEN 0", "CLS"), diska=None),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "NEW", "SCREEN 0", "CLS"), diska=SRC_DSK),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5,
                   reset=("NEW", "SCREEN 0", "CLS"), diska=None),
}
REF_SIDES = ("vg8020", "cf3300")

# The two walks: `main` is the dense err_msgtab domain plus one past its end;
# `disk` is the sparse disk range. Measured: the VG-8020 answers 50..59 verbatim
# (`FIELD overflow` ... `File not OPEN`) and only falls to `Unprintable error` at
# 60. So codes 50..59 live in main BASIC on a diskless machine and only 60..64 are
# the disk ROM's own; the references agree on 1..59 and differ only on 60..64.
MAIN_CODES = list(range(1, 27))
DISK_CODES = list(range(50, 65))

# --- the battery `ERROR n` cannot reach ---
# Four reference messages are not ERR codes raised through the dispatcher, so a
# code walk is blind to them. Each row is (label, mode, lines, echo-key).
#
#   brk / brk-run   `STOP`: prints `Break`, and in a RUN carries " in <line>".
#                   Not an ERR code (no err_msgtab entry, no ERR value).
#   redo / extra    INPUT's re-prompt and surplus-data notes. Driven in direct
#                   mode with the data line injected as its own step: after RUN
#                   the machine sits at INPUT's `?` prompt, so the next injected
#                   line is the answer. The echo key is the answer text; INPUT
#                   echoes it as `? X`, and _echo_idx matches on endswith.
#
# `Verify error` (ERR 20's wording, cassette VERIFY) needs a tape image and the
# CAS: harness; it is `<not-measured>` in this denominator.
#
# --- cont-bare, res-noerr, ovf-line ---
# `ERROR n` always enters through raise_error -> err_msgtab, so it exercises the
# table path and never the direct path. Three messages have a second, non-table
# print site that no `ERROR n` row reaches:
#
#   cont-bare   ex_cont_no      (basic/program.asm) stores ERRFLG=17 itself
#   res-noerr   raise_error_forced (basic/interp.asm) stores ERRFLG=22 itself
#   ovf-line    dl_overflow     (basic/program.asm) stores ERRFLG=TKOVF itself
#
# At those sites the ERRFLG store selects the text, so a wrong constant prints
# `Unprintable error` while the code walk stays green. These rows are the only
# witnesses. Knife K2 cuts ex_cont_no's `ld a,17` to `ld a,99` and predicts
# `cont-bare` red with code 17 green.
#
# `ovf-line`'s shape is lifted from basic_probe_linemax.py's `code-over`, the
# measured way to overrun TOKMAX_BODY: float literals expand under crunching, so
# 40 of them is 90 source characters and a 400+ byte body. A long line of text
# would shrink under crunching and overflow nothing.
EXTRA = [
    ("brk",      "direct", ["STOP"],                        "STOP"),
    ("brk-run",  "direct", ["10 STOP", "RUN"],              "RUN"),
    # STOP with the cursor mid-row starts `Break in` on its own row on the
    # reference, as an error message does. Scored on both rows (EXTRA_TEXT's `|`),
    # since head() alone reads `AB`.
    ("brk-mid",  "direct", ['10 PRINT"AB";:STOP', "RUN"],   "RUN"),
    ("redo",     "direct", ["10 INPUT A", "RUN", "X"],      "X"),
    ("extra",    "direct", ["10 INPUT A", "RUN", "1,2"],    "1,2"),
    ("cont-bare", "direct", ["CONT"],                       "CONT"),
    ("res-noerr", "direct", ["10 RESUME", "RUN"],           "RUN"),
    ("ovf-line",  "direct", ["20 A=" + "0#" * 40],          "0#0#"),
]

# --- the abort-path battery: shapes a direct-mode code walk cannot see ---
# (docs/spec-basic-msgsub.md §5)
#
# The 14 unimplemented codes' text lives in a sub-ROM page-1 tenant that emits
# through BIOS `CHPUT`, while main keeps the CRLF / " in <line>" tail and the
# PRDEST discipline. Every row in the main walk is direct mode, so it exercises
# one of the two arms of `fre_abort_low` and never the suffix. These rows
# exercise the other arm, each paired with a main-resident control of the
# identical shape: the control says the rig is sound when the subject row moves.
#
#   hole-run / ifc-run    RUN mode: does the sub-emitted body get main's own
#                         " in <line>" suffix, as a resident message does?
#                         (`ifc-run` is ERR 5, resident, same shape.)
#   prd-hole / prd-ifc    An error raised on the statement after a `PRINT#` to an
#                         open disk file: the message must still reach the
#                         screen, for a sub-hosted code and a resident one alike.
#   mid-ifc               An error raised inside a `PRINT#` -- the only shape that
#                         has PRDEST != 0 at raise time. See below.
#                         The three disk rows need a disk: CF-3300 + zb only.
#
# The prd-* pair does not measure PRDEST: `PRINT#1,"[";` restores PRDEST when the
# statement ends, so by the time the next statement raises, PRDEST is already 0.
# Knife K3 showed it: deleting `ld (PRDEST),a` from fre_abort_low changed neither
# row. A green row that cannot go red is not a measurement.
#
# `mid-ifc` does set PRDEST: the error is raised inside the PRINT# argument list
# (`ASC("")` -> ERR 5) while the channel is still the print destination. K3
# measured both directions on it: with the PRDEST zero the message is on the
# screen, without it the screen is empty and the message went into the file. It
# holds down the mechanism the sub-ROM path depends on.
#
# There is no mid-HOLE row: the fourteen sub-hosted codes are reachable only
# through the `ERROR n` statement, which cannot appear inside a `PRINT#` argument
# list, so a sub-hosted message is never raised with PRDEST set. That question is
# bounded away for this path rather than measured. prd-hole is kept because it
# measures that an open-channel state does not divert a sub-hosted message.
#
# Each row stores a program and most leave an open channel behind.
SUBX = [
    ("hole-run", ["10 ERROR 12", "RUN"],                      "RUN",  False),
    ("ifc-run",  ["10 ERROR 5",  "RUN"],                      "RUN",  False),
    ("prd-hole", ['10 OPEN"MSGP.TXT" FOR OUTPUT AS #1',
                  '20 PRINT#1,"[";', "30 ERROR 12", "RUN"],   "RUN",  True),
    ("prd-ifc",  ['10 OPEN"MSGQ.TXT" FOR OUTPUT AS #1',
                  '20 PRINT#1,"[";', "30 ERROR 5",  "RUN"],   "RUN",  True),
    ("mid-ifc",  ['10 OPEN"MSGR.TXT" FOR OUTPUT AS #1',
                  '20 PRINT#1,"[";ASC("")', "RUN"],           "RUN",  True),
    # A sub-hosted code must still trap, not print -- the one behavioural risk no
    # other row covers. A trap prints nothing: the message pointer is resolved
    # before raise_error_hl decides trap-vs-abort and is discarded on the trap
    # arm, so the CALSLT must never happen. If dispatch were wired at resolve time
    # instead of print time, this row would show `Illegal direct` where the
    # reference shows only the handler's own output, and every other row (all
    # aborts) would stay green.
    ("hole-trap", ["10 ON ERROR GOTO 40", "20 ERROR 12", "30 END",
                   ' 40 PRINT"T";ERR', "RUN"],                "RUN",  False),
    # The same question for a sparse code. 52/55/58/59/61 are in the tenant and
    # rerr_sparse / rerr_sparse2 are gone (basic/main.asm, basic/missing.asm);
    # their arms all ended at `jp raise_error_hl`, the trap decision. So the claim
    # is about the trap, not the message, and every other row aborts. Measured on
    # the CF-3300: these codes trap like any other. If they printed instead, this
    # row would show `Bad file number` where the handler's own output belongs.
    ("sparse-trap", ["10 ON ERROR GOTO 40", "20 ERROR 52", "30 END",
                     ' 40 PRINT"T";ERR', "RUN"],              "RUN",  False),
]
SUBX_DISK_SIDES = ("cf3300", "zb")   # rows flagged needs_disk run only on these

# Measured with `--walk subx`: both references agree on the two rows both can run;
# the CF-3300 is the oracle for the disk rows (the VG-8020 has no disk ROM, so it
# is skipped, not guessed). `mid-ifc` is the row that holds `fre_abort_low`'s
# PRDEST zero down: with the zero, `Illegal function call in 20` is on screen;
# without it the screen is empty and the message is in the file.
SUBX_TEXT = {
    "hole-run": "Illegal direct in 10",
    "ifc-run":  "Illegal function call in 10",
    "prd-hole": "Illegal direct in 30",
    "prd-ifc":  "Illegal function call in 30",
    "mid-ifc":  "Illegal function call in 20",
    # The only row asserted on its whole tail, not its head, and both rows of it
    # carry a claim. `T 12` says the handler ran and ERR is right, so `ERROR 12`
    # trapped and the sub-ROM was never called (a printed `Illegal direct` would
    # mean dispatch was wired at message-resolve time, not print time). `No RESUME
    # in 40` is the run falling off the end still owing a RESUME, which every side
    # does identically.
    "hole-trap": "T 12|No RESUME in 40",
    "sparse-trap": "T 52|No RESUME in 40",
}

# --- the self-check pair: two codes whose wording is known to differ ----------
# If these read back EQUAL, the readout is not reading the message.
SELFCHECK = (2, 11)

# =============================================================================
# The oracle lock
# =============================================================================
# Measured, docs/msgexact-msx1-characterization.md. Embedded rather than
# re-measured every run: booting both references costs ~4 minutes and these are
# ROM constants. `--relock` re-measures and diffs against this table, so the lock
# is falsifiable.
#
# 1..59 are values both references gave. 60..64 are CF-3300 only: the VG-8020 has
# no disk ROM and answers `Unprintable error` there, so the CF-3300 is the oracle
# for that span and the table says so per-code.
REF_TEXT = {
    1: "NEXT without FOR",        2: "Syntax error",
    3: "RETURN without GOSUB",    4: "Out of DATA",
    5: "Illegal function call",   6: "Overflow",
    7: "Out of memory",           8: "Undefined line number",
    9: "Subscript out of range",  10: "Redimensioned array",
    11: "Division by zero",       12: "Illegal direct",
    13: "Type mismatch",          14: "Out of string space",
    15: "String too long",        16: "String formula too complex",
    17: "Can't CONTINUE",         18: "Undefined user function",
    19: "Device I/O error",       20: "Verify error",
    21: "No RESUME",              22: "RESUME without error",
    23: "Unprintable error",      24: "Missing operand",
    25: "Line buffer overflow",   26: "Unprintable error",
    50: "FIELD overflow",         51: "Internal error",
    52: "Bad file number",        53: "File not found",
    54: "File already open",      55: "Input past end",
    56: "Bad file name",          57: "Direct statement in file",
    58: "Sequential I/O only",    59: "File not OPEN",
    60: "Bad FAT",                61: "Bad file mode",
    62: "Bad drive name",         63: "Bad sector number",
    64: "File still open",
}
CF_ONLY_CODES = frozenset(range(60, 65))

EXTRA_TEXT = {
    "brk": "Break", "brk-run": "Break in 10", "brk-mid": "AB|Break in 10",
    "redo": "?Redo from start", "extra": "?Extra ignored",
    # The direct-path witnesses (see EXTRA above).
    "cont-bare": "Can't CONTINUE",
    "res-noerr": "RESUME without error in 10",
    "ovf-line":  "Line buffer overflow",
}
VERIFY_TEXT = "Verify error"

# --- the holes: codes zerobas never raises ---
# Reachable only via `ERROR n`. Named, never silently skipped: a hole that starts
# agreeing with the reference is a finding (the code was implemented or the table
# grew an entry), and a silent skip would swallow it.
#
# Empty (docs/spec-basic-msgsub.md). The fourteen
#    12 15 18 19 50 51 53 54 56 57 60 62 63 64
# are hosted in the sub-ROM page-1 tenant SUBROM_IDX_ERRMSG and print the
# reference's own text, so every row in this walk is in scope and the gate has no
# expected-failure list.
#
# Kept as a named empty set, with its machinery: `HOLES = frozenset()` states
# "there are none left", checkable against the row count. Deleting the mechanism
# would make a future hole (a code added to REF_TEXT but not to the tenant) fail
# as a bare red row, and would delete the HOLE-SURPRISE report, which says "this
# hole got filled" rather than "this row broke". The two are opposite findings.
HOLES: frozenset[int] = frozenset()

# What a hole must print instead: the exact-cased out-of-table text.
HOLE_TEXT = "Unprintable error"

# --- predicted sets, locked before the build (spec §5.1 / §5.2) ---
# Written down so the gate cannot be retro-fitted to what the build produced.
# The spec §5.1 prediction (25 red rows) was low: the pre-edit gate returned
# forty. Both misses were rows reasoned about as "not part of the wording change"
# that are:
#
#   the 14 HOLES  print `err_unprintable`, which is itself one of the strings
#                 being case-flipped; a hole shares code 23's string. Out of scope
#                 for new text is not out of scope for the case fix.
#   code 20       the err_msgtab[20] -> err_verify repoint is part of this slice
#                 (§3.3) and the row was omitted.
#
# The green prediction was exactly right (5/45, precisely PREDICT_GREEN), which is
# the half that guards the design. A prediction corrected after seeing the answer
# is not a prediction, so the miss stays on record.
PREDICT_RED = (frozenset({1, 2, 3, 4, 6, 7, 8, 11, 13, 14, 17, 20, 21, 22, 23,
                          24, 26, 52, 55, 58, 59, 61})
               | HOLES | {"brk", "brk-run", "redo", "extra"})
# The five already-exact messages. 5 and 25 are load-bearing: 5 rides the string
# the merge keeps (err_illegal_fn_arr), 25 rides the string whose fall-through
# the slice breaks (err_linebuf_overflow). If either reddens, the design is wrong.
PREDICT_GREEN = frozenset({5, 9, 10, 16, 25})

# =============================================================================
# The abort-path slice's own predicted sets (docs/spec-basic-msgsub.md §5.1),
# locked before the build. Recorded beside the exact-wording slice's, not
# replacing them: a prediction records what the slice believed.
#
# Derived from the edit list, not the scope list: a predicted red set must not
# inherit scope. The edit list is one new escape byte in the decoder, a 1 B marker
# string, four err_msgtab entries, one `ld hl` operand in rerr_unprintable, and a
# new sub-ROM tenant. That can move only the fourteen holes and the two SUBX hole
# rows, because the escape byte is a value no existing message contains and both
# repoints have a target whose text equals the tenant's fallback.
MSGSUB_PREDICT_RED = frozenset(
    {12, 15, 18, 19, 50, 51, 53, 54, 56, 57, 60, 62, 63, 64}
    | {"hole-run", "prd-hole"})
# The rows that must not move. Five are load-bearing:
#   26           rides the new sparse routing (rerr_unprintable -> err_subhosted)
#                and is answered by the tenant's own fallback. If the dispatch,
#                the tenant or the CALSLT is wrong, this reddens; it is the only
#                green row in the walk that exercises the new mechanism.
#   23           the unchanged main-resident `Unprintable error`. Pairs with 26
#                to separate "the tenant is broken" from "the string is broken".
#   52 59 55 58 61  matched by rerr_sparse / rerr_sparse2 before the fall-through.
#                If the new routing swallowed them they would redden.
# Plus the exact-wording slice's {5,9,10,16,25} and the four EXTRA rows, all
# untouched.
#
# `mid-ifc` is not part of the 33/49 baseline: it was added after that run, when
# knife K3 showed the prd-* pair could not see PRDEST. It was green before the
# edit and green after (it rides a resident message), so it changes no verdict,
# but counting it in the "before" figure would retro-fit the prediction. The
# baseline is 33/49; the post-edit gate is 50/50.
MSGSUB_PREDICT_GREEN = frozenset(
    set(REF_TEXT) - set(MSGSUB_PREDICT_RED)
) | {"brk", "brk-run", "redo", "extra", "ifc-run", "prd-ifc", "mid-ifc",
   "hole-trap"}

# =============================================================================
# The message-migration slice's predicted sets (docs/spec-basic-msgmigrate.md
# §7.1), locked before the build. Recorded beside the two above.
#
# The predicted-red set is empty, and that is a claim. The edit list is sixteen
# pointer operands, sixteen deleted strings, two deleted selector routines, two
# deleted phrases, one `jp` target, one push/pop fence and sixteen tenant rows,
# and none of them changes a byte of any message. A green gate says "nothing
# broke", not "the migration happened": this battery is a control, and the knives
# (spec §8) are the instrument that generates red.
#
# The three EXTRA rows added with this slice are predicted green like the rest,
# but they are the only rows that ride the direct print sites (see EXTRA's
# header), and K2 predicts `cont-bare` red with code 17 still green. A row whose
# knife cannot redden it is not a row.
MSGMIGRATE_PREDICT_RED: frozenset = frozenset()
MSGMIGRATE_PREDICT_GREEN = frozenset(
    set(REF_TEXT)
) | {"brk", "brk-run", "redo", "extra", "cont-bare", "res-noerr", "ovf-line",
     "hole-run", "ifc-run", "prd-hole", "prd-ifc", "mid-ifc", "hole-trap",
     "sparse-trap"}

# The load-bearing controls, named so a green reading cannot be over-read
# (spec §7.3). The resident ones ride strings this slice does not touch, so their
# greenness is compatible with the migration being entirely broken: they guard the
# unchanged half only. 26 is the only pre-existing row that rides the tenant, and
# the other mechanism rows are the ones that ride the direct sites.
MSGMIGRATE_CONTROLS_RESIDENT = frozenset({5, 23, "brk", "brk-run"})
MSGMIGRATE_CONTROLS_MECHANISM = frozenset({26, "cont-bare", "res-noerr",
                                           "ovf-line", "mid-ifc", "sparse-trap"})


def in_scope(code: int) -> bool:
    """A code zerobas emits its own message for (so the gate asserts the text)."""
    return code in REF_TEXT and code not in HOLES


def expected(code: int) -> str:
    return HOLE_TEXT if code in HOLES else REF_TEXT[code]


def cases_for(codes: list[int]) -> list[tuple[str, list[str]]]:
    return [("direct", [f"ERROR {n}"]) for n in codes]


def measure(side: str, codes: list[int], *, omsx: str | None = None,
            boot_per_case: bool = False) -> dict[int, str | None]:
    """Drive one side over `codes`, returning code -> screen_tail (or None).

    One boot for the whole walk: no row reads state a previous row left behind,
    since every case raises its own code and prints its own message. (A battery
    whose control reads the previous row's ERRCODE, like basic_probe_lnblank.py's
    `err`, cannot batch.)
    """
    cfg = dict(SIDES[side])
    machine = cfg.pop("machine")
    diska = cfg.pop("diska")
    reset = cfg.pop("reset")
    tmp = None
    if diska:
        # A /tmp copy, never the committed image.
        tmp = tempfile.NamedTemporaryFile(suffix=".dsk", prefix=f"msgx_{side}_",
                                          delete=False).name
        shutil.copy(diska, tmp)
    try:
        cases = cases_for(codes)
        raws = omsx_repl.run_cases(machine, cases, batch=not boot_per_case,
                                   reset=reset, capture="screen",
                                   omsx=omsx, diska=tmp, **cfg)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    out: dict[int, str | None] = {}
    for n, raw in zip(codes, raws):
        out[n] = omsx_repl.screen_tail(raw, f"ERROR {n}")
    return out


def measure_extra(side: str, *, omsx: str | None = None
                  ) -> dict[str, str | None]:
    """Drive the EXTRA battery (the messages `ERROR n` cannot reach).

    The reset lines are prepended to each case body, not passed as `reset`: the
    CF-3300's boot date-prompt CR and the SCREEN 0 the scraper needs live there.
    Without them it sits at a date prompt read through a SCREEN-0 scraper
    (`<none>` on every row, reported as "the CF-3300 declines to answer").
    """
    cfg = dict(SIDES[side])
    machine = cfg.pop("machine")
    diska = cfg.pop("diska")
    reset = cfg.pop("reset")
    tmp = None
    if diska:
        tmp = tempfile.NamedTemporaryFile(suffix=".dsk", prefix=f"msgx_{side}_",
                                          delete=False).name
        shutil.copy(diska, tmp)
    try:
        cases = [(mode, list(reset) + lines) for _, mode, lines, _ in EXTRA]
        raws = omsx_repl.run_cases(machine, cases, batch=True, reset=(),
                # Batched: scratchpad/batchcheck.py ran the suite both ways and
                # every row was identical, the only evidence that makes batching
                # safe (a wrongly batched suite silently corrupts later rows).
                # `reset=()` stays as that control tested it: the cases are
                # self-contained, and adding a reset would be a change the
                # both-ways diff never scored.
                
                                   capture="screen", omsx=omsx, diska=tmp, **cfg)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    return {label: omsx_repl.screen_tail(raw, key)
            for (label, _, _, key), raw in zip(EXTRA, raws)}


def measure_subx(side: str, *, omsx: str | None = None
                 ) -> dict[str, str | None]:
    """Drive the abort-path battery (SUBX).

    The disk rows force a disk on both sides, including zb: SIDES['zb'] carries
    `diska=None` because the code walk needs none, but `prd-hole` OPENs a file, and
    with no disk mounted that OPEN raises its own error and the row measures that
    instead while still printing a plausible message. Rows that need a disk are
    flagged in SUBX; the VG-8020 (no disk ROM) is skipped for them rather than fed
    a disk it cannot use. A skipped row reads `<skipped>`, never `<none>`, so it
    cannot be mistaken for "the machine declined to answer".
    """
    cfg = dict(SIDES[side])
    machine = cfg.pop("machine")
    diska = cfg.pop("diska")
    reset = cfg.pop("reset")
    rows = [r for r in SUBX if not r[3] or side in SUBX_DISK_SIDES]
    if not rows:
        return {}
    if any(r[3] for r in rows):
        diska = diska or SRC_DSK
    tmp = None
    if diska:
        tmp = tempfile.NamedTemporaryFile(suffix=".dsk", prefix=f"msgs_{side}_",
                                          delete=False).name
        shutil.copy(diska, tmp)
    try:
        cases = [("direct", list(reset) + lines) for _, lines, _, _ in rows]
        raws = omsx_repl.run_cases(machine, cases, batch=True, reset=(),
                # Batched: scratchpad/batchcheck.py ran the suite both ways and
                # every row was identical, the only evidence that makes batching
                # safe (a wrongly batched suite silently corrupts later rows).
                # `reset=()` stays as that control tested it: the cases are
                # self-contained, and adding a reset would be a change the
                # both-ways diff never scored.
                
                                   capture="screen", omsx=omsx, diska=tmp, **cfg)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    return {label: omsx_repl.screen_tail(raw, key)
            for (label, _, key, _), raw in zip(rows, raws)}


# --- the `verify` battery: ERR 20's wording, via a real cassette mismatch ---
# `Verify error` via `ERROR n` does not prove the wording of the string the tape
# path actually prints. Rig: type a program that POKEs 0x98, mount a tape holding
# the 0x99 version, `CLOAD?` -> the compare fails -> the message.
#
# This cannot reuse basic_probe_cas_verify.py: it hardcodes `-machine ZB_MACHINE`
# + `-cart`, so it can only read zerobas, and its assertion is
# `"verify error" in scr.lower()`, case-insensitive, so it cannot see the wording
# measured here.
#
# VG-8020 only, because of the tape image: the tokenised CAS is built with
# absolute line links for TXTBASE $8001, the VG-8020's BASIC text base. The
# CF-3300 boots Disk BASIC with a higher TXTTAB, so the same image does not
# describe its memory, and running it there would measure the tape format, not the
# message. This is a single-reference reading, not a two-reference lock.
TXTBASE = 0x8001
WITNESS = 0xD0FF
VERIFY_MACHINE = "Philips_VG_8020"


def measure_verify(*, machine: str = VERIFY_MACHINE, omsx: str | None = None,
                   cap_time: float = 60.0, timeout: float = 140.0) -> str | None:
    """Drive one CLOAD? mismatch on `machine`; return the collapsed screen text.

    Returns None if the capture never landed (a wedge), distinct from "" for a
    screen that captured but printed nothing: the same two-sentinel rule as the
    rest of this probe.
    """
    binary = omsx or OMSX
    tmp = tempfile.mkdtemp(prefix="msgx_verify_")
    cas = os.path.join(tmp, "v_diff.cas")
    # tape holds the 0x99 program; memory will hold 0x98 -> a one-byte mismatch
    with open(cas, "wb") as f:
        f.write(build_cas_basic("V", make_multiline_program(
            [(10, f"POKE&H{WITNESS:04X},&H99")], TXTBASE)))
    out = os.path.join(tmp, "cap.txt")
    # Timings are the VG-8020's, not basic_probe_cas_verify.py's: that probe types
    # at 6.0 s on the REPACK machine, which on the VG-8020 is before the prompt
    # (omsx_repl.SIDES gives it boot=8.0). Everything is pushed past the real boot.
    typed = [(12.0, f"10 POKE&H{WITNESS:04X},&H98"), (15.0, "\r"),
             (18.0, "CLOAD?"), (20.0, "\r")]
    # The `-command` below no longer stops autorun in current openMSX;
    # omsx_preflight.guarded() removes the armed breakpoint for every tape launch
    # instead (scratchpad/noautorun_diag.out). Kept: harmless.
    # `autoruncassettes` must be off: openMSX types CLOAD+RUN by itself when a
    # cassette is mounted, which consumes the tape before the probe's own CLOAD?
    # runs, so the readout would measure a tape at its end, not a verify mismatch.
    lines = ["set throttle off",
             "set autoruncassettes off",
             "set renderer none; set sound_driver null"]
    for delay, text in typed:
        lines.append(f"after time {delay} {{ type {_tcl_dquote(text)} }}")
    lines += [
        "proc cap {} {",
        f"  set f [open {{{out}}} w]",
        "  binary scan [debug read_block {VRAM} 0x0000 960] H* h0; puts $f \"s0=$h0\"",
        "  close $f; exit }",
        f"after time {cap_time} {{ cap }}",
    ]
    tcl = out + ".tcl"
    with open(tcl, "w") as f:
        f.write("\n".join(lines) + "\n")
    # Order matters: openMSX processes command-line options in sequence and the
    # auto-run fires when the cassette is inserted, so the setting must be off
    # before `-cassetteplayer`; set in the -script it runs too late and the tape is
    # consumed at boot.
    cmd = [binary, "-machine", machine,
           "-command", "set autoruncassettes off",
           "-cassetteplayer", cas, "-script", tcl]

    def launch():
        proc = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.time() + timeout
        while proc.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        if proc.poll() is None:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            return "TIMEOUT"
        return "ok"
    # A VG-8020 reading: served from the reference store when the machine's bytes,
    # this Tcl and the tape are unchanged; a watchdog kill is never stored
    # (probe_refcache.cached_run)
    import probe_refcache
    probe_refcache.cached_run(cmd, [out], launch, ok=lambda v: v == "ok")
    scr = None
    if os.path.exists(out):
        scr = ""
        for ln in open(out):
            k, _, v = ln.strip().partition("=")
            if k == "s0":
                scr += "".join(chr(c) if 32 <= c < 127 else " "
                               for c in bytes.fromhex(v))
        scr = re.sub(r"\s+", " ", scr).strip()
    shutil.rmtree(tmp, ignore_errors=True)
    return scr


def show(v: str | None) -> str:
    """Two distinct empty sentinels, never collapsed."""
    if v is None:
        return "<none>"
    if v == "":
        return "<empty>"
    return v


def selfcheck(readings: dict[int, str | None], side: str) -> list[str]:
    a, b = SELFCHECK
    va, vb = readings.get(a), readings.get(b)
    problems = []
    if va is None or vb is None:
        problems.append(
            f"{side}: selfcheck codes {a}/{b} did not both read "
            f"({show(va)} / {show(vb)}) -- the walk never reached them")
    elif va == vb:
        problems.append(
            f"{side}: selfcheck FAILED -- ERROR {a} and ERROR {b} read the SAME "
            f"string {va!r}. The readout is not tracking the message; every "
            f"'agrees' below would be an artefact.")
    return problems


def head(v: str | None) -> str | None:
    """First screen row of a reading. `redo` trails INPUT's re-prompt and the
    function-key row, which differ between machines; the message is the head."""
    return None if v is None else v.split("|")[0].strip()


def run_gate(*, omsx: str | None = None, with_verify: bool = False) -> int:
    """Assert zerobas == the measured reference text, per row. Returns 0/1."""
    # Guard the instrument before trusting a row. A SUBX row added but not yet
    # measured sits at None; `have == None` is merely False, so it would read as an
    # ordinary red ("zerobas is wrong") when the truth is "nobody has measured what
    # right looks like". Those are opposite findings.
    unmeasured = [k for k, v in SUBX_TEXT.items() if v is None]
    if unmeasured:
        print(f"REFUSING TO GATE: SUBX rows {unmeasured} have no measured "
              f"reference value yet. Run `--walk subx --sides vg8020,cf3300,zb` "
              f"and lock them into SUBX_TEXT first.", file=sys.stderr)
        return 2
    codes = MAIN_CODES + DISK_CODES
    print(f"# gate: driving zb ({SIDES['zb']['machine']}) over {len(codes)} codes"
          f" + {len(EXTRA)} extras ...", file=sys.stderr, flush=True)
    got = measure("zb", codes, omsx=omsx)
    got_x = measure_extra("zb", omsx=omsx)
    got_s = measure_subx("zb", omsx=omsx)

    fails: list[str] = []
    hole_surprises: list[str] = []
    npass = 0
    for n in codes:
        want, have = expected(n), head(got.get(n))
        if have == want:
            npass += 1
            continue
        if n in HOLES:
            # A hole reading the real reference text is not a failure: the code
            # got implemented. Report it separately, not as a red row or a silent
            # skip.
            if have == REF_TEXT[n]:
                hole_surprises.append(
                    f"  code {n}: hole now prints the REFERENCE text "
                    f"{have!r} -- implemented? update HOLES.")
                continue
        fails.append(f"  code {n:3d}: want {want!r}, got {show(have)}")
    for label, _, _, _ in EXTRA:
        want = EXTRA_TEXT[label]
        # a `|` in the expected text scores the WHOLE reading, not its head row
        have = (got_x.get(label) if "|" in want else head(got_x.get(label)))
        if have == want:
            npass += 1
        else:
            fails.append(f"  {label:8s}: want {want!r}, got {show(have)}")
    # SUBX: the RUN-mode arm and the PRDEST!=0 arm. Two subject rows, each with a
    # main-resident control of the identical shape, so a green subject row that
    # agrees for the wrong reason (a rig that prints the same whatever it is
    # asked) is caught by its control moving too.
    for label, _, _, _ in SUBX:
        want = SUBX_TEXT[label]
        # A `|` in the locked value means "assert every screen row", not just the
        # first. head() is the default because most rows trail machine-specific
        # junk, but a row whose full tail agrees on all three sides is held to all
        # of it.
        raw_s = got_s.get(label)
        have = (raw_s.strip() if ("|" in want and raw_s is not None)
                else head(raw_s))
        if have == want:
            npass += 1
        else:
            fails.append(f"  {label:8s}: want {want!r}, got {show(have)}")

    total = len(codes) + len(EXTRA) + len(SUBX)
    if with_verify:
        total += 1
        scr = measure_verify(omsx=omsx)
        if scr and VERIFY_TEXT in scr:
            npass += 1
        else:
            fails.append(f"  verify  : want {VERIFY_TEXT!r} on screen, "
                         f"got {show(scr)}")

    print()
    print(f"msgexact gate: {npass}/{total}")
    print(f"  in-scope rows "
          f"{sum(1 for n in codes if in_scope(n)) + len(EXTRA) + len(SUBX)}"
          f", named holes {len(HOLES)}"
          f"{' , verify row' if with_verify else ''}")
    if hole_surprises:
        print("\nHOLE SURPRISES (not failures -- but do not ignore):")
        for h in hole_surprises:
            print(h)
    if fails:
        print("\nFAIL:")
        for f in fails:
            print(f)
        # The prediction is checked here, not in a comment: a predicted set nobody
        # diffs against the run is a wish. If the pre-edit baseline disagrees with
        # the 16 predicted red rows of 49, that is the reading and the prediction
        # stays on record rather than being widened to fit.
        red = {int(f.split()[1].rstrip(':')) if f.strip().startswith("code")
               else f.split(':')[0].strip() for f in fails}
        extra_red = red - set(MSGSUB_PREDICT_RED)
        missing = set(MSGSUB_PREDICT_RED) - red
        print(f"\nvs D-MSGSUB PREDICT_RED ({len(MSGSUB_PREDICT_RED)} rows): "
              f"{len(red)} red")
        if extra_red:
            print(f"  UNPREDICTED red: {sorted(map(str, extra_red))}")
        if missing:
            print(f"  predicted red but GREEN: {sorted(map(str, missing))}")
        if not extra_red and not missing:
            print("  exact match")
        return 1
    print("\nALL PASS -- every message zerobas emits matches the reference "
          "verbatim, and there are no named holes left.")
    return 0


def run_relock(*, omsx: str | None = None) -> int:
    """Re-measure both references and DIFF against the embedded REF_TEXT.

    The lock has to be falsifiable; otherwise REF_TEXT is a constant nobody can
    re-derive, indistinguishable from a confident guess.
    """
    codes = MAIN_CODES + DISK_CODES
    live = {s: measure(s, codes, omsx=omsx) for s in REF_SIDES}
    bad = []
    for n in codes:
        vg, cf = head(live["vg8020"].get(n)), head(live["cf3300"].get(n))
        want = REF_TEXT.get(n)
        oracle = cf if n in CF_ONLY_CODES else vg
        if n not in CF_ONLY_CODES and vg != cf:
            bad.append(f"  code {n}: references DISAGREE vg={show(vg)} cf={show(cf)}")
        elif oracle != want:
            bad.append(f"  code {n}: locked {want!r}, machine says {show(oracle)}")
    print()
    if bad:
        print("RELOCK MISMATCH:")
        for b in bad:
            print(b)
        return 1
    print(f"relock OK -- all {len(codes)} locked values reproduce on the machines")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.split("\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sides", default="vg8020,cf3300",
                    help="comma-separated: vg8020,cf3300,zb (default both refs)")
    ap.add_argument("--walk", default="main,disk",
                    help="comma-separated: main (1..26), disk (50..64), "
                         "extra (the non-ERROR-n messages), subx (D-MSGSUB's "
                         "abort-path rows)")
    ap.add_argument("--omsx", default=None)
    ap.add_argument("--boot-per-case", action="store_true",
                    help="isolation escape hatch: one boot per code")
    ap.add_argument("--gate", action="store_true",
                    help="assert zb == the locked reference text (D-MSGEXACT)")
    ap.add_argument("--relock", action="store_true",
                    help="re-measure both references and diff against REF_TEXT")
    args = ap.parse_args()

    if args.gate:
        return run_gate(omsx=args.omsx, with_verify="verify" in args.walk.split(","))
    if args.relock:
        return run_relock(omsx=args.omsx)

    sides = [s for s in args.sides.split(",") if s]
    walks = [w for w in args.walk.split(",") if w]
    for s in sides:
        if s not in SIDES:
            print(f"unknown side {s!r}", file=sys.stderr)
            return 2

    codes: list[int] = []
    if "main" in walks:
        codes += MAIN_CODES
    if "disk" in walks:
        codes += DISK_CODES
    want_extra = "extra" in walks
    want_subx = "subx" in walks
    want_verify = "verify" in walks
    if want_verify:
        print(f"# measuring Verify error on {VERIFY_MACHINE} (cassette rig) ...",
              file=sys.stderr, flush=True)
        vscr = measure_verify(omsx=args.omsx)
        print()
        print(f"VERIFY ({VERIFY_MACHINE}, single-reference -- see module notes)")
        print("  screen: " + show(vscr))
        print()
        if not codes and not want_extra and not want_subx:
            return 0
    if not codes and not want_extra and not want_subx:
        print("no walk selected", file=sys.stderr)
        return 2

    readings: dict[str, dict[int, str | None]] = {}
    extras: dict[str, dict[str, str | None]] = {}
    subxs: dict[str, dict[str, str | None]] = {}
    for s in sides:
        if codes:
            print(f"# measuring {s} ({SIDES[s]['machine']}) over {len(codes)} codes ...",
                  file=sys.stderr, flush=True)
            readings[s] = measure(s, codes, omsx=args.omsx,
                                  boot_per_case=args.boot_per_case)
        else:
            readings[s] = {}
        if want_extra:
            print(f"# measuring {s} extra battery ({len(EXTRA)} cases, "
                  f"boot-per-case) ...", file=sys.stderr, flush=True)
            extras[s] = measure_extra(s, omsx=args.omsx)
        if want_subx:
            print(f"# measuring {s} SUBX battery (boot-per-case) ...",
                  file=sys.stderr, flush=True)
            subxs[s] = measure_subx(s, omsx=args.omsx)

    problems = []
    if "main" in walks:
        for s in sides:
            problems += selfcheck(readings[s], s)

    print()
    if codes:
        print("ERR | " + " | ".join(s.ljust(28) for s in sides))
        print("----+-" + "-+-".join("-" * 28 for _ in sides))
        for n in codes:
            cells = [show(readings[s].get(n)).ljust(28) for s in sides]
            print(f"{n:3d} | " + " | ".join(cells))
        print()
    if want_extra:
        print("EXTRA   | " + " | ".join(s.ljust(28) for s in sides))
        print("--------+-" + "-+-".join("-" * 28 for _ in sides))
        for label, _, _, _ in EXTRA:
            cells = [show(extras[s].get(label)).ljust(28) for s in sides]
            print(f"{label:7s} | " + " | ".join(cells))
        print(f"{'verify':7s} | " + " | ".join(
            "<not-measured>".ljust(28) for _ in sides))
        print()
    if want_subx:
        print("SUBX     | " + " | ".join(s.ljust(34) for s in sides))
        print("---------+-" + "-+-".join("-" * 34 for _ in sides))
        for label, _, _, needs_disk in SUBX:
            cells = []
            for s in sides:
                # Three sentinels here, not two: a row this side never ran (no
                # disk) must not read as `<none>` ("the machine declined").
                if needs_disk and s not in SUBX_DISK_SIDES:
                    cells.append("<skipped:no-disk>".ljust(34))
                else:
                    cells.append(show(subxs[s].get(label)).ljust(34))
            print(f"{label:8s} | " + " | ".join(cells))
        print()

    # Agreement summary across the two references only: a rule both show is a
    # property of MSX-BASIC.
    refs = [s for s in sides if s in REF_SIDES]
    if len(refs) == 2:
        a, b = refs
        same = [n for n in codes if readings[a].get(n) == readings[b].get(n)]
        diff = [n for n in codes if readings[a].get(n) != readings[b].get(n)]
        print(f"references agree on {len(same)}/{len(codes)} codes")
        if diff:
            print(f"references DIFFER on: {', '.join(str(n) for n in diff)}")

    if problems:
        print()
        for p in problems:
            print("!! " + p)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
