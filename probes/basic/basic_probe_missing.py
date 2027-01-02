#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""LOCATE / SWAP / TRON / TROFF / MOTOR -- the MISSING class, characterised.

Why this exists
===============
docs/archive/kwsweep-msx1-coverage.md classifies the 34 absent MSX1 reserved words into
SILENT-GAP (a wrong answer, no error), MISSING (an honest syntax error) and
NO-ORACLE. The SILENT-GAP class is empty. This probe measures the five MISSING
statements. `DEF FN`/`FN` is out of scope: it is an arc (a definition table,
argument binding, re-entrant evaluation), not a slice.

For these words zerobas says `syntax error`, so the risk is not "is it wrong"
but "what exactly does the reference do". Four of the five have surfaces that
are easy to guess wrong:

  LOCATE   three arguments, two of them omittable (`LOCATE ,3`), with a bound
           check whose limit is the current WIDTH, not 40.
  SWAP     the only statement that writes two lvalues. Its type rule (must the
           two agree? numeric vs string, or int vs sng vs dbl?) is not
           derivable from anything else.
  TRON     emits output around other statements. Its decoration format and its
           scope (direct mode? does RUN reset it?) are pure convention.
  MOTOR    its whole effect is electrical. This probe measures its language
           surface only; a screen scrape cannot see a relay.

The bracket convention collides with TRON
=========================================
Every other probe reads a value out of `PRINT "[";X;"]"`. The reference's TRON
decoration is itself bracketed (`[10][20]`), so a trace row read through
`result_span` would return a slice of the trace as the answer. Trace rows use a
different readout (`screen`, the whole collapsed screen after an in-program
`CLS`) and never touch `result_span`.

The instrument is pinned before any position is compared
========================================================
The two machines boot at different text widths (reference 37, zerobas 39), and
SCREEN 0 centres the text area, so every absolute column is offset until
`WIDTH 40` is pinned. Every positional row leads with `WIDTH 40:CLS:`. See
docs/archive/cursor-vg8020-characterization.md §1.1.

LOCATE is measured by grid, not by CSRLIN/POS
=============================================
CSRLIN/POS are the read side of the state LOCATE writes, so a wrong LOCATE and a
wrong CSRLIN could cancel and read as correct. The screen grid is an
independent instrument: LOCATE is measured by where a marker lands, and
CSRLIN/POS appear only in the `xchk` battery as a declared cross-check.

MOTOR -- what this probe can and cannot see
===========================================
The cassette relay is invisible to a SCREEN 0 scrape. The language-surface rows
measure which argument forms the reference accepts, which it rejects, and with
which error; a row reading `Ok` means "accepted", never "worked". The relay
itself is read back through the PPI Port C latch (battery `motorline`).

Clean-room: types lines, reads the screen. The reference ROM is never read as
code. See CONTRIBUTING.md.

USAGE
    python3 probes/basic/basic_probe_missing.py
    ... --gate              # treat the five as implemented -> every row two-sided
    ... --only locate       # cal | locate | locerr | locrow | xchk | swap
    ...                     # | swaperr | trace | motor | motorline | detok
    ... --boot-per-case
"""
from __future__ import annotations

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402

REF_MACHINE = "Philips_VG_8020"
ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")
COLS, ROWS = 40, 24

# A case naming any of these is not calibration until --gate says otherwise.
# Matched against the bare uppercase words of the line; TROFF and TRON are listed
# explicitly.
UNDER_TEST = ("LOCATE", "SWAP", "TRON", "TROFF", "MOTOR")

# --- battery 1: calibration -- the instrument, using no word under test -----
# Pins the grid, so a positional divergence below is LOCATE's and not the width
# difference, and pins the value and error readouts the SWAP battery depends on,
# including the manual three-line exchange SWAP replaces.
CAL = [
    ("cal-home",      'WIDTH 40:CLS:PRINT CHR$(35)',                    "marker"),
    ("cal-lead2",     'WIDTH 40:CLS:PRINT "AB";CHR$(35)',               "marker"),
    ("cal-row1",      'WIDTH 40:CLS:PRINT "A":PRINT CHR$(35)',          "marker"),
    ("cal-row2",      'WIDTH 40:CLS:PRINT:PRINT:PRINT CHR$(35)',        "marker"),
    # the exchange SWAP replaces, done by hand -- the semantic baseline
    ("cal-xchg-num",  'A=1:B=2:C=A:A=B:B=C:PRINT "[";A;B;"]"',          "value"),
    ("cal-xchg-str",  'A$="P":B$="QQ":C$=A$:A$=B$:B$=C$:PRINT "[";A$;B$;"]"',
                                                                        "value"),
    ("cal-xchg-int",  'A%=1:B%=2:C%=A%:A%=B%:B%=C%:PRINT "[";A%;B%;"]"', "value"),
    ("cal-xchg-arr",  'DIM Q(3):Q(0)=7:Q(1)=9:C=Q(0):Q(0)=Q(1):Q(1)=C:PRINT "[";Q(0);Q(1);"]"',
                                                                        "value"),
    # the undefined-variable value SWAP rows will read against
    ("cal-undef",     'PRINT "[";B;"]"',                                "value"),
    ("cal-undef-str", 'PRINT "[";B$;"]"',                               "value"),
    # error-readout calibration: the two wordings SWAP's reject rows will hit,
    # raised by constructs unrelated to this slice
    ("cal-err-type",  'A=1:A$=A',                                       "tail"),
    ("cal-err-syn",   'PRINT 1,,,',                                     "tail"),
    # `Illegal function call` must be shown reachable on both machines before a row
    # is read as "zerobas cannot raise it". ASC("") is the control.
    ("cal-err-fc",    'PRINT ASC("")',                                  "tail"),
    # the trace battery's screen readout, on a program that never traces
    ("cal-trace-null", 'CLS:PRINT "A":PRINT "B"',                       "screen"),

    # --- type-mismatch asymmetry --------------------------------------------
    # `A$=A` (numeric -> string variable) reads `syntax error` on zerobas where the
    # reference says `Type mismatch`; the mirror (`A=A$`) is correct on both. These
    # rows state the rule: which side of the assignment, and whether the offending
    # expression's form (literal / variable / expression / function) matters.
    ("d1-str-num-var", 'A=1:A$=A',                                      "tail"),
    ("d1-str-num-lit", 'A$=1',                                          "tail"),
    ("d1-str-num-exp", 'A$=1+1',                                        "tail"),
    ("d1-str-num-fn",  'A$=LEN("x")',                                   "tail"),
    ("d1-str-let",     'A=1:LET A$=A',                                  "tail"),
    ("d1-str-typed",   'A%=1:A$=A%',                                    "tail"),
    ("d1-num-str-var", 'A$="x":A=A$',                                   "tail"),   # mirror: correct
    ("d1-num-str-lit", 'A="x"',                                         "tail"),
    ("d1-num-str-fn",  'A=CHR$(65)',                                    "tail"),
    ("d1-arr-str-num", 'DIM Q$(3):Q$(0)=1',                             "tail"),
    ("d1-arr-num-str", 'DIM Q(3):Q(0)="x"',                             "tail"),

    # --- CHR$ argument domain -----------------------------------------------
    # `PRINT CHR$(-1)` and `CHR$(256)` raise `Illegal function call` on the
    # reference.
    #
    # LEN(), not PRINT, for the in-domain rows: CHR$(0) and CHR$(255) emit control
    # characters that a name-table scrape renders as blanks, so a value readout
    # would read "" for a correct answer and for a broken one.
    ("d2-chr-0",      'PRINT "[";LEN(CHR$(0));"]"',                     "value"),
    ("d2-chr-65",     'PRINT "[";CHR$(65);"]"',                         "value"),
    ("d2-chr-255",    'PRINT "[";LEN(CHR$(255));"]"',                   "value"),
    ("d2-chr-frac",   'PRINT "[";CHR$(65.7);"]"',                       "value"),
    ("d2-chr-round",  'PRINT "[";CHR$(64.5);"]"',                       "value"),
    # Out-of-domain rows carry no sentinel and no brackets, deliberately: a wider
    # line wraps its echo, which breaks the tail anchor and reads `<no result>` on
    # both machines, so the row agrees while one side errored (see MAX_ECHO).
    #
    # The tail readout needs no sentinel here: a rejected call leaves the error
    # message and an accepted one leaves the number.
    ("d2-chr-256",    'PRINT LEN(CHR$(256))',                           "tail"),
    ("d2-chr-neg",    'PRINT LEN(CHR$(-1))',                            "tail"),
    ("d2-chr-huge",   'PRINT LEN(CHR$(99999))',                         "tail"),
    ("d2-chr-32768",  'PRINT LEN(CHR$(32768))',                         "tail"),
    # the words CHR$ shares its argument coercion with
    ("d2-string-neg", 'PRINT LEN(STRING$(-1,65))',                      "tail"),
    ("d2-string-256", 'PRINT LEN(STRING$(256,65))',                     "tail"),
    ("d2-left-neg",   'PRINT LEN(LEFT$("abc",-1))',                     "tail"),
    ("d2-right-neg",  'PRINT LEN(RIGHT$("abc",-1))',                    "tail"),
    ("d2-mid-neg",    'PRINT LEN(MID$("abc",-1))',                      "tail"),
    ("d2-mid-zero",   'PRINT LEN(MID$("abc",0))',                       "tail"),
    ("d2-space-neg",  'PRINT LEN(SPACE$(-1))',                          "tail"),
]

# Longest direct line for a `tail` row. A line whose echo wraps breaks the
# readout silently: screen_tail anchors strictly on the echo, so both machines
# report `<no result>` and the row agrees while one side errored. 33 leaves
# margin for the reference's own indent. Enforced at startup.
#
# Only `tail` is guarded: `value` rows survive a wrapped echo because result_span
# falls back to the last `[...]` on screen, which is the printed answer.
#
# A `tail` row measures the error message and stays short; a `value` row
# measures the effect on the variables and may be as long as it needs.
MAX_ECHO = 33

# --- battery 2: LOCATE -- position rows (screen-grid readout) ---------------
# Marker is CHR$(35): the literal '#' never appears in the typed line, so the
# grid search cannot find it inside an echoed command and report a wrong column.
# Every row pins both axes: `WIDTH 40` for the column, `KEY OFF` for the row.
# The consoles have different row counts by default: the reference reserves a
# function-key row at `KEY ON`, so its bottom usable row is 22, while zerobas
# bottoms out at 23. Unpinned, every row-clamp case would compare 22 against 23
# for console chrome unrelated to LOCATE -- measured (locrow: the four
# lr-key-off-* rows agree exactly, 22/22 and 23/23). See
# docs/archive/spec-basic-missing-class.md §7.2, which also records why hard-coding 22
# into zerobas would be the wrong way green: it would make zerobas's own last
# row unreachable by LOCATE while PRINT still scrolls onto it.
# The pin is set per row, so no row depends on what ran before it.
LOCATE = [
    ("loc-5-3",       'WIDTH 40:KEY OFF:CLS:LOCATE 5,3:PRINT CHR$(35)'),
    ("loc-0-0",       'WIDTH 40:KEY OFF:CLS:LOCATE 0,0:PRINT CHR$(35)'),
    ("loc-home-after", 'WIDTH 40:KEY OFF:CLS:PRINT "AAA":LOCATE 0,0:PRINT CHR$(35)'),
    # argument omission: each needs the cursor away from home to be visible, so each
    # is preceded by output that moves it
    # all, so each is preceded by output that moves it.
    ("loc-col-only",  'WIDTH 40:KEY OFF:CLS:PRINT "AAA":LOCATE 7:PRINT CHR$(35)'),
    ("loc-row-only",  'WIDTH 40:KEY OFF:CLS:PRINT "AAA";:LOCATE ,4:PRINT CHR$(35)'),
    ("loc-bare-semi", 'WIDTH 40:KEY OFF:CLS:PRINT "AAA";:LOCATE :PRINT CHR$(35)'),
    ("loc-col0-only", 'WIDTH 40:KEY OFF:CLS:PRINT "AAA";:LOCATE 0:PRINT CHR$(35)'),
    # argument coercion
    ("loc-float",     'WIDTH 40:KEY OFF:CLS:LOCATE 5.7,3.2:PRINT CHR$(35)'),
    ("loc-float-up",  'WIDTH 40:KEY OFF:CLS:LOCATE 4.5,2.5:PRINT CHR$(35)'),
    ("loc-expr",      'WIDTH 40:KEY OFF:CLS:LOCATE 2+3,1+2:PRINT CHR$(35)'),
    ("loc-var",       'WIDTH 40:KEY OFF:CLS:X=6:Y=2:LOCATE X,Y:PRINT CHR$(35)'),
    # third argument (cursor visibility): its effect is a blinking cursor, which a
    # name-table scrape cannot see; these rows measure only that the form is
    # accepted and leaves the position alone.
    ("loc-cur-0",     'WIDTH 40:KEY OFF:CLS:LOCATE 5,3,0:PRINT CHR$(35)'),
    ("loc-cur-1",     'WIDTH 40:KEY OFF:CLS:LOCATE 5,3,1:PRINT CHR$(35)'),
    # bounds, at the edge of the pinned 40x24 grid
    ("loc-max-col",   'WIDTH 40:KEY OFF:CLS:LOCATE 39,3:PRINT CHR$(35)'),
    ("loc-max-row",   'WIDTH 40:KEY OFF:CLS:LOCATE 5,22:PRINT CHR$(35)'),
    # width interaction: only a narrower width tells a WIDTH limit from a fixed 40.
    # The VRAM name table keeps its 40-column stride at every WIDTH, so the scrape is
    # unaffected.
    ("loc-w32-31",    'WIDTH 32:KEY OFF:CLS:LOCATE 31,3:PRINT CHR$(35)'),
    ("loc-w32-0",     'WIDTH 32:KEY OFF:CLS:LOCATE 0,3:PRINT CHR$(35)'),
    # sequencing: LOCATE is not one-shot state
    ("loc-twice",     'WIDTH 40:KEY OFF:CLS:LOCATE 20,5:LOCATE 3,1:PRINT CHR$(35)'),
    ("loc-then-print", 'WIDTH 40:KEY OFF:CLS:LOCATE 5,3:PRINT "AB";CHR$(35)'),
    ("loc-wrap",      'WIDTH 40:KEY OFF:CLS:LOCATE 38,3:PRINT "AB";CHR$(35)'),
]

# --- battery 3: LOCATE -- error / scope rows (screen readout) --------------
# Each row leads with CLS, so a rejecting row reads as its message and an
# accepting row reads `<blank>`, wherever the cursor ends up. No echo anchor
# means no MAX_ECHO budget.
#
# The tail readout is unusable here: it anchors on the echo and looks after it,
# but a partially accepted LOCATE moves the cursor first and then raises
# (`LOCATE 1,1,1,1` jumps to (1,1) and prints `Syntax error` there, above the
# echo), so the tail readout reads `<no result>` for a row that errors.
#
# What an accepted row did, as a position, is the LOCACC grid battery below.
LOCERR = [
    ("le-col-w",      'CLS:WIDTH 40:LOCATE 40,0'),
    ("le-col-41",     'CLS:WIDTH 40:LOCATE 41,0'),
    ("le-col-255",    'CLS:LOCATE 255,0'),
    ("le-col-256",    'CLS:LOCATE 256,0'),
    ("le-col-neg",    'CLS:LOCATE -1,0'),
    ("le-row-24",     'CLS:LOCATE 0,24'),
    ("le-row-23",     'CLS:LOCATE 0,23'),
    ("le-row-neg",    'CLS:LOCATE 0,-1'),
    ("le-row-255",    'CLS:LOCATE 0,255'),
    ("le-row-256",    'CLS:LOCATE 0,256'),
    # narrower WIDTH: whether the column limit is WIDTH or the fixed 40
    ("le-w32-32",     'CLS:WIDTH 32:LOCATE 32,0'),
    ("le-w32-39",     'CLS:WIDTH 32:LOCATE 39,0'),
    # syntax shapes
    ("le-bare",       'CLS:LOCATE'),
    ("le-comma",      'CLS:LOCATE ,'),
    ("le-comma3",     'CLS:LOCATE ,,'),
    ("le-three",      'CLS:LOCATE 1,1,1'),
    ("le-four",       'CLS:LOCATE 1,1,1,1'),
    ("le-five",       'CLS:LOCATE 1,1,1,1,1'),
    ("le-cur-2",      'CLS:LOCATE 5,3,2'),
    ("le-cur-255",    'CLS:LOCATE 5,3,255'),
    ("le-cur-256",    'CLS:LOCATE 5,3,256'),
    ("le-cur-neg",    'CLS:LOCATE 5,3,-1'),
    # beyond int16: the domain rule may be one error or two. CHR$'s is two:
    # `Illegal function call` inside the byte range, **Overflow** past int16, raised
    # by the coercion before the domain check runs. `get_byte_arg` in the tree
    # implements that two-stage rule; these rows measure whether LOCATE's rule
    # matches it.
    ("le-col-32768",  'CLS:LOCATE 32768,0'),
    ("le-col-99999",  'CLS:LOCATE 99999,0'),
    ("le-row-32768",  'CLS:LOCATE 0,32768'),
    ("le-cur-32768",  'CLS:LOCATE 5,3,32768'),
    ("le-col-neg32k", 'CLS:LOCATE -32769,0'),
    ("le-str",        'CLS:LOCATE "5",3'),
    ("le-trail",      'CLS:LOCATE 5,3,'),
    # SCREEN dependence: SCREEN 2 has no text cursor; whether the reference rejects
    # or silently accepts is recorded for the spec. SCREEN 0 is restored on the same
    # line, or the scrape reads a graphics screen and every following case in the
    # shared boot reads garbage.
    ("le-scr2",       'SCREEN 2:LOCATE 5,3:SCREEN 0'),
    ("le-scr1",       'SCREEN 1:LOCATE 5,3:SCREEN 0'),
]

# --- battery 3b: LOCATE -- the accept side of the bound rows (grid readout) ---
# What a bound row that is not rejected did. `none` = the marker never appeared
# (rejected, or the cursor went off the 40x24 grid); anything else is where an
# accepted out-of-range LOCATE put it. A reject/accept verdict alone cannot tell
# clamp, wrap and straight-through apart.
LOCACC = [
    ("la-col-40",     'WIDTH 40:KEY OFF:CLS:LOCATE 40,3:PRINT CHR$(35)'),
    ("la-col-41",     'WIDTH 40:KEY OFF:CLS:LOCATE 41,3:PRINT CHR$(35)'),
    ("la-col-255",    'WIDTH 40:KEY OFF:CLS:LOCATE 255,3:PRINT CHR$(35)'),
    ("la-row-23",     'WIDTH 40:KEY OFF:CLS:LOCATE 5,23:PRINT CHR$(35)'),
    ("la-row-24",     'WIDTH 40:KEY OFF:CLS:LOCATE 5,24:PRINT CHR$(35)'),
    ("la-w32-32",     'WIDTH 32:KEY OFF:CLS:LOCATE 32,3:PRINT CHR$(35)'),
    ("la-w32-39",     'WIDTH 32:KEY OFF:CLS:LOCATE 39,3:PRINT CHR$(35)'),
    ("la-cur-2",      'WIDTH 40:KEY OFF:CLS:LOCATE 5,3,2:PRINT CHR$(35)'),
]

# --- battery 3c: where an accepted out-of-range LOCATE lands -----------------
# The grid readout cannot answer this: printing a marker on rows 22/23/24 scrolls
# the screen (the statement's own output, then the `Ok` prompt) before the scrape
# runs, so all three report row 20.
#
# The scroll-free readout captures the cursor into variables on the line that
# moves it and prints them from a separate later line; scrolling after the
# capture cannot change a number already in a variable.
#
# CSRLIN/POS are the read side of the state LOCATE writes. Here they are
# legitimate: this battery is reference-only (it asks what the reference does,
# using its own gated instrument), and every in-range row is corroborated by the
# grid battery (loc-*). The cancellation risk needs two implementations.
#
# `X=POS(0)` is captured on the setup line, before anything prints, so POS is not
# evaluated mid-PRINT (which reads 4 columns right of where LOCATE left it).
#
# KEY ON/OFF is in the rows because it may be the answer. The reference boots
# with function-key labels on the bottom row and MSX reserves that row from the
# text area (CRTCNT). "Clamp to 23" and "clamp to CRTCNT-1" are two
# implementations that agree at KEY ON and disagree at KEY OFF.
LOCROW_PROBE = 'PRINT "[";Y;X;"]"'
# These rows pin `KEY ON` explicitly. The LOCATE/LOCACC batteries pin `KEY OFF`,
# which nothing restores, so whichever battery runs first would decide the
# console for the rest of the run. A row states the state it measures in rather
# than inheriting it; `lr-key-off-*` below say the opposite for the same reason.
LOCROW = [
    # in-range controls: these must reproduce the grid battery's answers, or the
    # instrument is not measuring what it claims to
    ("lr-in-5-3",     'WIDTH 40:KEY ON:CLS:LOCATE 5,3:Y=CSRLIN:X=POS(0)'),
    ("lr-in-21",      'WIDTH 40:KEY ON:CLS:LOCATE 5,21:Y=CSRLIN:X=POS(0)'),
    ("lr-in-22",      'WIDTH 40:KEY ON:CLS:LOCATE 5,22:Y=CSRLIN:X=POS(0)'),
    # accepted but out of range: where it lands
    ("lr-row-23",     'WIDTH 40:KEY ON:CLS:LOCATE 5,23:Y=CSRLIN:X=POS(0)'),
    ("lr-row-24",     'WIDTH 40:KEY ON:CLS:LOCATE 5,24:Y=CSRLIN:X=POS(0)'),
    ("lr-row-25",     'WIDTH 40:KEY ON:CLS:LOCATE 5,25:Y=CSRLIN:X=POS(0)'),
    ("lr-row-255",    'WIDTH 40:KEY ON:CLS:LOCATE 5,255:Y=CSRLIN:X=POS(0)'),
    # the clamp target: the fixed bottom row, or CRTCNT-1
    # These four do not end in `:KEY ON`: that tail would paint the function-key line
    # over their own answer (`LOCATE 5,23` puts the answer on row 23). State
    # restoration belongs in the `reset`, which runs before a case, not in the case's
    # own statements, which run after the measurement and can destroy it. Every other
    # `locrow` case sets `KEY` explicitly.
    ("lr-key-off-22", 'WIDTH 40:CLS:KEY OFF:LOCATE 5,22:Y=CSRLIN:X=POS(0)'),
    ("lr-key-off-23", 'WIDTH 40:CLS:KEY OFF:LOCATE 5,23:Y=CSRLIN:X=POS(0)'),
    ("lr-key-off-24", 'WIDTH 40:CLS:KEY OFF:LOCATE 5,24:Y=CSRLIN:X=POS(0)'),
    ("lr-key-off-255", 'WIDTH 40:CLS:KEY OFF:LOCATE 5,255:Y=CSRLIN:X=POS(0)'),
    # the column axis through the same instrument: the grid already settled it
    # (clamps to WIDTH-1), so agreement here says the instrument is sound before its
    # row answers are believed
    ("lr-col-39",     'WIDTH 40:KEY ON:CLS:LOCATE 39,3:Y=CSRLIN:X=POS(0)'),
    ("lr-col-40",     'WIDTH 40:KEY ON:CLS:LOCATE 40,3:Y=CSRLIN:X=POS(0)'),
    ("lr-col-255",    'WIDTH 40:KEY ON:CLS:LOCATE 255,3:Y=CSRLIN:X=POS(0)'),
    ("lr-w32-31",     'WIDTH 32:KEY ON:CLS:LOCATE 31,3:Y=CSRLIN:X=POS(0):WIDTH 40'),
    ("lr-w32-32",     'WIDTH 32:KEY ON:CLS:LOCATE 32,3:Y=CSRLIN:X=POS(0):WIDTH 40'),
    ("lr-w32-255",    'WIDTH 32:KEY ON:CLS:LOCATE 255,3:Y=CSRLIN:X=POS(0):WIDTH 40'),
    # both axes out of range at once: one clamp or two
    ("lr-both-255",   'WIDTH 40:KEY ON:CLS:LOCATE 255,255:Y=CSRLIN:X=POS(0)'),
]

# --- battery 4: the declared cross-check -- LOCATE read back by CSRLIN/POS ---
# Kept apart from the grid battery: CSRLIN/POS are the read side of the state
# LOCATE writes, so a wrong pair could cancel. These rows are a consistency check
# between two independently measured instruments; the gate's teeth are in the
# grid battery.
XCHK = [
    ("xc-5-3",        'WIDTH 40:KEY ON:CLS:LOCATE 5,3:PRINT "[";CSRLIN;POS(0);"]"'),
    ("xc-0-0",        'WIDTH 40:KEY ON:CLS:LOCATE 0,0:PRINT "[";CSRLIN;POS(0);"]"'),
    ("xc-col-only",   'WIDTH 40:KEY ON:CLS:PRINT "AAA":LOCATE 7:PRINT "[";CSRLIN;POS(0);"]"'),
    ("xc-row-only",   'WIDTH 40:KEY ON:CLS:PRINT "AAA";:LOCATE ,4:PRINT "[";CSRLIN;POS(0);"]"'),
    ("xc-max",        'WIDTH 40:KEY ON:CLS:LOCATE 39,22:PRINT "[";CSRLIN;POS(0);"]"'),
]

# --- battery 5: SWAP -- value rows -----------------------------------------
SWAP = [
    ("sw-num",        'A=1:B=2:SWAP A,B:PRINT "[";A;B;"]"'),
    ("sw-float",      'A=1.5:B=2.25:SWAP A,B:PRINT "[";A;B;"]"'),
    ("sw-str",        'A$="P":B$="QQ":SWAP A$,B$:PRINT "[";A$;B$;"]"'),
    ("sw-str-empty",  'A$="":B$="Q":SWAP A$,B$:PRINT "[";A$;"/";B$;"]"'),
    ("sw-int",        'A%=1:B%=2:SWAP A%,B%:PRINT "[";A%;B%;"]"'),
    ("sw-sng",        'A!=1.5:B!=2.5:SWAP A!,B!:PRINT "[";A!;B!;"]"'),
    ("sw-dbl",        'A#=1.5:B#=2.5:SWAP A#,B#:PRINT "[";A#;B#;"]"'),
    # identity and involution: a swap of a thing with itself, and twice
    ("sw-self",       'A=7:SWAP A,A:PRINT "[";A;"]"'),
    ("sw-twice",      'A=1:B=2:SWAP A,B:SWAP A,B:PRINT "[";A;B;"]"'),
    # one side undefined: whether SWAP creates the variable
    ("sw-undef-r",    'A=1:SWAP A,B:PRINT "[";A;B;"]"'),
    ("sw-undef-l",    'B=1:SWAP A,B:PRINT "[";A;B;"]"'),
    ("sw-undef-both", 'SWAP A,B:PRINT "[";A;B;"]"'),
    ("sw-undef-str",  'A$="P":SWAP A$,B$:PRINT "[";A$;"/";B$;"]"'),
    # array elements: both sides, and mixed with a scalar
    ("sw-arr",        'DIM Q(3):Q(0)=7:Q(1)=9:SWAP Q(0),Q(1):PRINT "[";Q(0);Q(1);"]"'),
    ("sw-arr-scalar", 'DIM Q(3):A=1:Q(0)=5:SWAP A,Q(0):PRINT "[";A;Q(0);"]"'),
    ("sw-arr-str",    'DIM Q$(3):Q$(0)="P":Q$(1)="QQ":SWAP Q$(0),Q$(1):PRINT "[";Q$(0);Q$(1);"]"'),
    ("sw-arr-same",   'DIM Q(3):Q(0)=7:SWAP Q(0),Q(0):PRINT "[";Q(0);"]"'),
    # string identity: whether SWAP moves bodies or descriptors. A long/short pair
    # whose bodies live in different heap places tells a descriptor exchange from a
    # byte copy, and decides whether the implementation may touch the string heap.
    ("sw-str-len",    'A$="XY":B$=STRING$(20,66):SWAP A$,B$:PRINT "[";LEN(A$);LEN(B$);"]"'),
    ("sw-str-alias",  'A$="P":B$=A$:SWAP A$,B$:PRINT "[";A$;B$;"]"'),
    # a swapped string survives a later heap event
    ("sw-str-gc",     'A$="XY":B$=STRING$(20,66):SWAP A$,B$:C$=STRING$(30,67):PRINT "[";LEN(A$);LEN(B$);"]"'),
]

# --- battery 6: SWAP -- reject rows (screen readout) ------------------------
# CLS-led with the `screen` readout, as LOCERR: the message is found wherever it
# lands, `<blank>` means accepted, and no echo anchor means no MAX_ECHO budget.
# `screen` also shows a double error rather than hiding it.
SWAPERR = [
    ("se-mixed",      'CLS:A=1:B$="x":SWAP A,B$'),
    ("se-mixed-rev",  'CLS:A=1:B$="x":SWAP B$,A'),
    # numeric subtypes: the rule is either "numeric vs string" or "exact type". This
    # is the most load-bearing unknown in the SWAP surface: it decides whether the
    # implementation may move 8 bytes blindly or must compare the two variables'
    # types first.
    ("se-int-sng",    'CLS:A%=1:B!=2.5:SWAP A%,B!'),
    ("se-int-dbl",    'CLS:A%=1:B#=2.5:SWAP A%,B#'),
    ("se-sng-dbl",    'CLS:A!=1.5:B#=2.5:SWAP A!,B#'),
    ("se-int-plain",  'CLS:A%=1:B=2.5:SWAP A%,B'),
    # DEFINT changes what a bare name means; the rule may follow
    ("se-defint",     'CLS:DEFINT C:C=1:D=2.5:SWAP C,D'),
    ("se-defint-ok",  'CLS:DEFINT C,D:C=1:D=2:SWAP C,D'),
    # shape rejects
    ("se-one",        'CLS:A=1:SWAP A'),
    ("se-none",       'CLS:SWAP'),
    ("se-three",      'CLS:SWAP A,B,C'),
    ("se-lit-r",      'CLS:A=1:SWAP A,1'),
    ("se-lit-l",      'CLS:A=1:SWAP 1,A'),
    ("se-expr",       'CLS:A=1:B=2:SWAP A,B+0'),
    ("se-fn",         'CLS:A=1:SWAP A,LEN("x")'),
    ("se-paren",      'CLS:A=1:B=2:SWAP (A),B'),
    ("se-trail",      'CLS:A=1:B=2:SWAP A,B,'),
    # an undimensioned array element: auto-DIM, or Subscript out of range
    ("se-arr-auto",   'CLS:A=1:SWAP A,Q(0)'),
    ("se-arr-oob",    'CLS:DIM Q(2):A=1:SWAP A,Q(9)'),
]

# --- battery 6b: the effect of the SWAPERR rows that are not rejected --------
# A reject/accept verdict says nothing about what an accepted cross-type swap
# did. Value rows, so the echo budget does not apply; a rejected statement prints
# nothing and reads `<no result>`.
SWAPEFF = [
    ("sf-int-sng",    'A%=1:B!=2.5:SWAP A%,B!:PRINT "[";A%;B!;"]"'),
    ("sf-int-dbl",    'A%=1:B#=2.5:SWAP A%,B#:PRINT "[";A%;B#;"]"'),
    ("sf-sng-dbl",    'A!=1.5:B#=2.5:SWAP A!,B#:PRINT "[";A!;B#;"]"'),
    ("sf-int-plain",  'A%=1:B=2.5:SWAP A%,B:PRINT "[";A%;B;"]"'),
    ("sf-defint",     'DEFINT C:C=1:D=2.5:SWAP C,D:PRINT "[";C;D;"]"'),
    ("sf-arr-auto",   'A=1:SWAP A,Q(0):PRINT "[";A;Q(0);"]"'),
]

# --- battery 7: TRON / TROFF -- whole-screen readout ------------------------
# Stored mode. Each program CLSes first so the screen holds only its own output
# and the typed echo is gone. These rows must not use the `[...]` value
# convention: the reference's trace decoration is itself bracketed, and
# result_span would return a slice of the trace.
#
# `(label, body-statements)`: run through as_stored, numbered 10/20/... + RUN.
TRACE = [
    ("tr-basic",      ['CLS:TRON', 'PRINT "A"', 'TROFF', 'PRINT "B"']),
    ("tr-all",        ['CLS:TRON', 'PRINT "A"', 'PRINT "B"']),
    # whether the decoration appears for every statement or every line
    ("tr-multi-stmt", ['CLS:TRON', 'PRINT "A":PRINT "B"', 'PRINT "C"']),
    # control flow: whether a jump traces the line it lands on
    ("tr-goto",       ['CLS:TRON', 'GOTO 40', 'PRINT "SKIP"', 'PRINT "D"']),
    ("tr-forloop",    ['CLS:TRON', 'FOR I=1 TO 2', 'NEXT', 'TROFF']),
    ("tr-gosub",      ['CLS:TRON:GOSUB 40', 'TROFF', 'END', 'RETURN']),
    # scope: whether TROFF at the top silences the rest
    ("tr-off-first",  ['CLS:TROFF', 'PRINT "A"']),
    ("tr-off-mid",    ['CLS:TRON', 'PRINT "A"', 'TROFF', 'PRINT "B"', 'TRON',
                       'PRINT "C"']),
    # whether the trace interleaves with PRINT output or owns its own rows
    ("tr-semi",       ['CLS:TRON', 'PRINT "A";', 'PRINT "B";', 'TROFF']),
    # line number width: a 5-digit line number in the decoration
    ("tr-bignum",     ['CLS:TRON', 'PRINT "A"']),
    # Not TRON, but the same whole-screen stored-run shape: a CONT with nothing to
    # continue inside a program is a trappable ERR 17 that stops the run, and a
    # bare USR is Syntax error (evidence/contusr_run.out).
    ("ct-trap",       ['CLS:ON ERROR GOTO 50', 'CONT', 'PRINT "N"', 'END',
                       'PRINT ERR;ERL:END']),
    ("ct-plain",      ['CLS:PRINT "A"', 'CONT', 'PRINT "N"']),
    ("us-trap",       ['CLS:ON ERROR GOTO 40', 'A=USR', 'PRINT "N":END',
                       'PRINT ERR;ERL:END']),
    ("us-plus",       ['CLS:A=USR1+1', 'PRINT "N"']),
    # CLEAR's statement must end before its memory-top value is range-checked or
    # acted on (evidence/clear3_run.out). cl-ok3 is the sharp one: acting first
    # wipes ON ERROR and the junk raises untrapped.
    ("cl-bad3",       ['CLS:ON ERROR GOTO 40', 'CLEAR 1,2,3', 'PRINT "N":END',
                       'PRINT ERR:END']),
    ("cl-ok3",        ['CLS:ON ERROR GOTO 40', 'CLEAR 200,&HF000,3', 'PRINT "N":END',
                       'PRINT ERR:END']),
    ("cl-onejunk",    ['CLS:ON ERROR GOTO 40', 'CLEAR 200 X', 'PRINT "N":END',
                       'PRINT ERR:END']),
    ("cl-colon",      ['CLS:ON ERROR GOTO 40', 'CLEAR 1,2:PRINT 9', 'PRINT "N":END',
                       'PRINT ERR:END']),
    # `ERROR 1,1` is 2 before ERROR raises anything (evidence/errorarg_run.out).
    # Here, not only in kwsweep: kwsweep's ERROR_WORDS cannot name `NEXT without
    # FOR`, so a wrong reading there is EXTRA, which does not redden the sweep
    # (evidence/errorarg_knife.out).
    ("er-extra",      ['CLS:ON ERROR GOTO 40', 'ERROR 1,1', 'PRINT "N":END',
                       'PRINT ERR:END']),
    ("er-zero",       ['CLS:ON ERROR GOTO 40', 'ERROR 0,1', 'PRINT "N":END',
                       'PRINT ERR:END']),
    # the published error hook H.ERRO ($FFB1) is called once per error with E = the
    # code, and the code is re-read from E afterwards (evidence/herro2_run.out).
    # A RAM routine at $D000; each handler puts RET back in the hook before it
    # ends, so no row leaks a hook into the next.
    ("he-count",      ['CLS:POKE-12288,33:POKE-12287,33:POKE-12286,208:POKE-12285,52:POKE-12284,201',
                       'POKE-12255,0:POKE-78,0:POKE-77,208:POKE-79,195:ON ERROR GOTO 50',
                       'ERROR 7', 'END',
                       'POKE-79,201:PRINT PEEK(-12255);ERR:END']),
    # an address past 65535 is Overflow before the store, as on the VG-8020
    # (kwsweep's t7defusr*6 rows read EXTRA, which does not redden that sweep, so
    # the subject is here too).
    ("du-ovf",        ['CLS:ON ERROR GOTO 40', 'DEF USR9=70000', 'PRINT "N":END',
                       'PRINT ERR:END']),
    # the formal list is checked at the DEF -- a formal that is not a name, an empty
    # list, a missing/extra comma, anything but `,` / `)` after a name is 2 -- and
    # nothing after its `)` is (evidence/deffnparam_run.out).
    ("df-formals",    ['CLS:ON ERROR GOTO 100', 'DEF FNA()=1', 'DEF FNA(X,5)=1', 'DEF FNA(,X)=1',
                       'DEF FNA(X,)=1', 'DEF FNA(X+1)=1', 'DEF FNA(X=1',
                       'DEF FNA(X Y)=1:DEF FNA(X))=1:DEF FNA(X)1:PRINT "K"', 'END',
                       'PRINT ERR;:RESUME NEXT']),
    # an empty character string is 5, but a missing `)` still wins as 2
    # (evidence/stringempty_run.out).
    ("se-empty",      ['CLS:ON ERROR GOTO 50', 'PRINT STRING$(2,"")', 'PRINT STRING$(2,""',
                       'PRINT "K":END', 'PRINT ERR;:RESUME NEXT']),
    # a 4th argument to the MID$ function and a MID$ statement target that is not a
    # name are 2, not 13 (evidence/midextra_run.out).
    ("me-extra",      ['CLS:ON ERROR GOTO 50', 'PRINT MID$("AB",1,1,1)', 'MID$(5,1)="X"',
                       'PRINT "K":END', 'PRINT ERR;:RESUME NEXT']),
    # a negative radius drops its sign bit, as on the VG-8020: -32768 is radius 0,
    # one dot; pixel (99,99) is bit 4 of pattern byte 3171
    # (evidence/circneg_run.out@a5bdd1314). The long -1 / -5 draws stay in the probe.
    ("cn-dot",        ['CLS:ON ERROR GOTO 40', 'SCREEN 2:CIRCLE(99,99),-32768:V=VPEEK(3171)',
                       'SCREEN 0:PRINT V:END', 'SCREEN 0:PRINT "E";ERR:END']),
    # a domain fault is raised at once, so a USR call after it in the same
    # expression never runs (counter at $D010 stays 0), as on the VG-8020
    # (evidence/deferr_side_run.out).
    ("dz-side",       ['CLS:POKE-12288,33:POKE-12287,16:POKE-12286,208:POKE-12285,52:POKE-12284,201:POKE-12272,0:DEF USR=&HD000:ON ERROR GOTO 50',
                       'A=1/0+USR(0)', 'A=SQR(-1)+USR(0)', 'PRINT PEEK(-12272):END',
                       'PRINT ERR;:RESUME NEXT']),
    # EXP and VAL overflow are raised at once too, so the USR after them never runs
    # (evidence/deferr2_run.out@a5bdd1314).
    ("ov-side",       ['CLS:POKE-12288,33:POKE-12287,16:POKE-12286,208:POKE-12285,52:POKE-12284,201:POKE-12272,0:DEF USR=&HD000:ON ERROR GOTO 50',
                       'A=EXP(1000)+USR(0)', 'A=VAL("&H1FFFF")+USR(0)', 'PRINT PEEK(-12272):END',
                       'PRINT ERR;:RESUME NEXT']),
    # the shared writers, CINT / AND (fac_to_int_go) and float * / (main's
    # fp_mul_raise / fp_div_raise), raise at once too (evidence/deferr2b_run.out@a5bdd1314).
    ("ov-side2",      ['CLS:POKE-12288,33:POKE-12287,16:POKE-12286,208:POKE-12285,52:POKE-12284,201:POKE-12272,0:DEF USR=&HD000:ON ERROR GOTO 70',
                       'A=CINT(40000)+USR(0)', 'A=(1 AND 40000)+USR(0)', 'A=1E38*1E38+USR(0)',
                       'A=1E38/1E-38+USR(0)', 'PRINT PEEK(-12272):END', 'PRINT ERR;:RESUME NEXT']),
    # a syntax fault inside an expression is raised at once, so the USR after it
    # never runs (evidence/deferr3_run.out@a5bdd1314).
    ("sx-side",       ['CLS:POKE-12288,33:POKE-12287,16:POKE-12286,208:POKE-12285,52:POKE-12284,201:POKE-12272,0:DEF USR=&HD000:ON ERROR GOTO 60',
                       'A=SQR()+USR(0)', 'A=USR+USR(0)', 'A=VAL("&")+USR(0)', 'PRINT PEEK(-12272):END',
                       'PRINT ERR;:RESUME NEXT']),
    # an overflow found inside the math tenant (`^`) is raised at once when the
    # tenant returns (evidence/deferr4_run.out@a5bdd1314).
    ("pw-side",       ['CLS:POKE-12288,33:POKE-12287,16:POKE-12286,208:POKE-12285,52:POKE-12284,201:POKE-12272,0:DEF USR=&HD000:ON ERROR GOTO 50',
                       'A=10^1000+USR(0)', 'A=.5^-2000+USR(0)', 'PRINT PEEK(-12272):END',
                       'PRINT ERR;:RESUME NEXT']),
    # EOF on a non-tape device channel is ERR 5 raised at once (after the seqio
    # tenant), as on the VG-8020 (evidence/deferr5_run.out@a5bdd1314).
    ("ef-side",       ['CLS:POKE-12288,33:POKE-12287,16:POKE-12286,208:POKE-12285,52:POKE-12284,201:POKE-12272,0:DEF USR=&HD000:ON ERROR GOTO 40',
                       'OPEN"CRT:"FOR OUTPUT AS 1:A=EOF(1)+USR(0)', 'CLOSE:PRINT PEEK(-12272):END',
                       'PRINT ERR;:RESUME NEXT']),
    ("he-rewrite",    ['CLS:POKE-12288,30:POKE-12287,5:POKE-12286,201',
                       'POKE-78,0:POKE-77,208:POKE-79,195:ON ERROR GOTO 50',
                       'ERROR 7', 'END',
                       'POKE-79,201:PRINT ERR:END']),
]
# tr-bignum needs line numbers the 10/20/... numbering cannot give it, so it is
# numbered explicitly here.
STORED_EXPLICIT = {
    "tr-bignum": ['1 CLS:TRON', '30000 PRINT "A"', '32767 TROFF'],
}

# TRON's scope across a run boundary, in direct mode: whether TRON typed at the
# prompt traces the prompt's own statements, and whether it survives into a RUN.
TRACE_DIRECT = [
    ("trd-direct",    'CLS:TRON:PRINT "A":TROFF',                       "screen"),
    ("trd-bare",      'CLS:TRON:TROFF',                                     "screen"),
    ("trd-arg",       'CLS:TRON 1',                                         "screen"),
    ("trd-troff-arg", 'CLS:TROFF 1',                                        "screen"),
    # an argument-free statement with junk after it must raise before it acts: the
    # [M] printed first survives on the VG-8020 (evidence/stmteq_run.out).
    ("bx-cls1",       'CLS:PRINT "[M]":CLS 1',                              "screen"),
    ("bx-clseq",      'CLS:PRINT "[M]":CLS=1',                              "screen"),
    ("bx-end1",       'CLS:PRINT "[M]":END 1',                              "screen"),
    ("bx-stop1",      'CLS:PRINT "[M]":STOP 1',                             "screen"),
]

# TRON's scope across the run boundary, which a single line cannot ask.
# Delivered as direct lines: numbered ones are stored by the REPL rather than
# executed, bare ones run at the prompt. So `TRON` is typed at the prompt and RUN
# follows, the only way to ask whether a direct-mode TRON traces a program and
# whether RUN resets it.
TRACE_SPAN = {
    # direct TRON, then RUN: whether the program is traced
    "trs-direct-into-run": ['10 CLS', '20 PRINT "A"', 'TRON', 'RUN'],
    # TRON inside the program, then a second RUN: whether RUN reset it
    "trs-survives-run":    ['10 CLS', '20 TRON', '30 PRINT "A"', 'RUN', 'RUN'],
    # END does not TROFF: whether the trace still decorates a later run
    "trs-after-end":       ['10 CLS:TRON', '20 PRINT "A"', '30 END', 'RUN'],
    # whether NEW clears it (reads as the absence of decoration on the program
    # stored then run)
    "trs-new-clears":      ['10 CLS:TRON', '20 PRINT "A"', 'RUN', 'NEW',
                            '10 CLS', '20 PRINT "B"', 'RUN'],
}

# --- battery 8: MOTOR -- language surface only ------------------------------
# See the module docstring: a screen scrape cannot see the cassette relay. Rows
# lead with CLS and read the screen, so accepted and rejected read differently;
# no row claims the motor turned. `MOTOR ON` with no cassette plugged is harmless
# on both machines (unlike LSTOUT, which hangs when unplugged -- the reason
# LPRINT/LLIST are crunch-only in the sweep).
MOTOR = [
    ("mo-bare",       'CLS:MOTOR'),
    ("mo-on",         'CLS:MOTOR ON'),
    ("mo-off",        'CLS:MOTOR OFF'),
    ("mo-onoff",      'CLS:MOTOR ON:MOTOR OFF'),
    ("mo-twice",      'CLS:MOTOR:MOTOR'),
    # rejects: ON/OFF are the only keywords; whether STOP is taken (as for
    # SPRITE/KEY/INTERVAL) and whether a numeric argument is accepted
    ("mo-stop",       'CLS:MOTOR STOP'),
    ("mo-num",        'CLS:MOTOR 1'),
    ("mo-zero",       'CLS:MOTOR 0'),
    ("mo-str",        'CLS:MOTOR "ON"'),
    ("mo-var",        'CLS:A=1:MOTOR A'),
    ("mo-comma",      'CLS:MOTOR ON,OFF'),
    ("mo-trail",      'CLS:MOTOR ON,'),
]

# --- battery 8b: the relay itself --------------------------------------------
# The MOTOR rows above read <blank> for the accepted forms, and would read
# <blank> if MOTOR were a parse that did nothing (`inc hl / jp exec_stmt` passes
# all five accept rows).
#
# The relay is invisible to a SCREEN 0 scrape but not to BASIC: the motor line is
# i8255 PPI Port C bit 4 (0 = motor ON), and Port C's output latch reads back
# through port $AA, which `INP` reaches on both machines. So this is a real
# two-sided differential, not an "it was accepted" row.
#
# Boot state is part of the measurement: mo-l-bare toggles from whatever the
# machine booted with, so it is only meaningful next to mo-l-boot, which reads
# the line before any MOTOR statement runs.
#
# Port $AA is written decimal (170) and masked `AND16` with no spaces, both to
# fit MAX_ECHO. An echo-anchored row that fails to parse agrees on both machines,
# so the first two rows are controls on the readout itself: they use no port and
# no MOTOR, and fail if `AND16` stops meaning "the AND operator applied to 16".
# The low nibble of Port C is the keyboard row select, so the mask is required:
# the raw byte would compare scan state, not the relay.
MOTORLINE = [
    ("mo-l-ctl-1",    '?255AND16'),
    ("mo-l-ctl-0",    '?239AND16'),
    ("mo-l-boot",     '?INP(170)AND16'),
    ("mo-l-on",       'MOTOR ON:?INP(170)AND16'),
    ("mo-l-off",      'MOTOR OFF:?INP(170)AND16'),
    ("mo-l-bare",     'MOTOR:?INP(170)AND16'),
    # the toggle is a toggle, not a set: twice returns to where it started
    ("mo-l-twice",    'MOTOR:MOTOR:?INP(170)AND16'),
    # ON is idempotent, and OFF after ON actually releases
    ("mo-l-on-on",    'MOTOR ON:MOTOR ON:?INP(170)AND16'),
    ("mo-l-on-off",   'MOTOR ON:MOTOR OFF:?INP(170)AND16'),
    # and the toggle form toggles relative to an explicit ON, not to boot state
    ("mo-l-on-bare",  'MOTOR ON:MOTOR:?INP(170)AND16'),
]


# --- battery 9: LIST round-trip -- the $A2/$A3 dual namespace ---------------
# TRON and TROFF take the byte values $A2/$A3 that STICK/STRIG already use as
# $FF-prefixed function tokens: same byte, different namespace. The crunch
# direction is covered byte-for-byte by basic_probe_crunch.py (which puts both
# senses of $A2 on one line and compares the stored line against the reference).
# This battery covers the detokeniser, which must decide from context whether a
# $A2 is `TRON` or the tail of `STICK`.
#
# Each case stores a program, CLSes away the echoes, and LISTs it. A detokeniser
# that confused the namespaces would print `STICK` where the source said `TRON`,
# or a bare `TRON` inside the expression, and the LIST output would diverge from
# the reference's.
DETOK = {
    "dt-tron-stick":  ['10 TRON:A=STICK(0)', 'CLS', 'LIST'],
    "dt-troff-strig": ['10 TROFF:A=STRIG(0)', 'CLS', 'LIST'],
    "dt-both":        ['10 A=STICK(0)+STRIG(1):TRON:TROFF', 'CLS', 'LIST'],
    "dt-locate":      ['10 LOCATE 5,3', 'CLS', 'LIST'],
    "dt-locate-omit": ['10 LOCATE ,4', 'CLS', 'LIST'],
    "dt-motor":       ['10 MOTOR:MOTOR ON:MOTOR OFF', 'CLS', 'LIST'],
}


# --- readouts ---------------------------------------------------------------

def rows_of(raw: str | None) -> list[str]:
    if raw is None:
        return []
    return [raw[i * COLS:(i + 1) * COLS] for i in range(ROWS)]


def marker(raw: str | None, ch: str = "#") -> str:
    """Where the marker landed, as 'r,c'. Searches the whole screen, not the first
    rows: the LOCATE battery reaches row 22, and a shorter window would report
    `none` for a marker that landed correctly."""
    for r, row in enumerate(rows_of(raw)):
        c = row.find(ch)
        if c >= 0:
            return f"{r},{c}"
    return "none"


def value(raw: str | None, line: str) -> str:
    """The bracketed answer, or `<aborted>` if the statement never printed one.

    The `result_span` fallback is needed: several rows are 51-63 chars, so their
    echo wraps and `result_span_after_echo` cannot anchor. `result_span` takes the
    last `[` on screen, which is the printed answer whenever one was printed.

    It cannot notice when nothing was printed: every value row's own echo contains
    `[` and `]`, so on an aborted statement the fallback returns a slice of the
    typed command (readings like `";A%;B!;"`). So its output is classified:
    printed output here is numbers and short literals and never contains `"` or
    `;`, while an echo slice always contains both. A span carrying either is the
    echo, and the reading is `<aborted>`."""
    if raw is None:
        return "<no capture>"
    span = omsx_repl.result_span_after_echo(raw, line)
    if span is None:
        span = omsx_repl.result_span(raw)
        if span is not None and ('"' in span or ';' in span):
            span = None                 # that is the ECHO, not an answer
    if span is not None:
        return " ".join(span.split())
    tail = omsx_repl.screen_tail(raw, line)
    if tail:
        tail = " ".join(tail.split())
        if tail:
            return f"ERR:{tail}"
    return "<aborted>"


# The reference paints function-key labels on the bottom screen row and CLS does
# not wipe them; C-BIOS paints nothing there. A whole-screen readout would
# compare `A/B` against `A/B/color auto goto list run`, so the row is dropped
# (cal-trace-null catches it).
#
# Dropped rather than suppressed with `KEY OFF`: the labels are console chrome, a
# known divergence, and `KEY OFF` would make the readout depend on `KEY`
# behaving identically on both sides. Every trace program CLSes first and prints
# well under 20 rows, so nothing measured can reach the last row.
FKEY_ROW = ROWS - 1


PROMPTS = ("Ok", "ZB")


def screen(raw: str | None) -> str:
    """The screen, collapsed: every non-blank row joined by '/' with runs of
    spaces squeezed. For the trace battery, whose programs CLS first so this
    holds their output and nothing else. The trailing prompt and the function-key
    row are dropped (console chrome).

    The prompt is stripped at the end of a row, not only on a row of its own: the
    reference emits a newline before its prompt when the cursor is not at column
    0, while zerobas prints its prompt where the cursor stands. After output that
    ends mid-row the reference puts `Ok` on the next row (dropped by the
    whole-row test) while zerobas appends its prompt to the output row. TRON
    makes that common because its decoration emits no newline of its own. It is
    not a TRON divergence: `CLS:PRINT "A";` alone reproduces it (reference `A` /
    `Ok` on two rows, zerobas `Azb>` on one).

    Safe for these batteries: their output is `[nnn]` decorations and the short
    literals A/B/C/D/SKIP, none of which can end in `Ok` or `zb>`."""
    if raw is None:
        return "<no capture>"
    out = []
    for r, row in enumerate(rows_of(raw)):
        if r == FKEY_ROW:
            continue
        t = " ".join(row.split())
        for p in PROMPTS:
            if t.startswith(p):        # prompt + the echo of what was typed
                t = t[len(p):].lstrip()
                break
        for p in PROMPTS:
            if t.endswith(p):
                t = t[:-len(p)].rstrip()
                break
        if not t:
            continue
        out.append(t)
    return "/".join(out) if out else "<blank>"


# --- expected divergences ---------------------------------------------------
# A gate that cannot reach green degrades into "read the output and use your
# judgement". Dropping a divergent row loses the measurement, and hard-coding
# zerobas to match would fix the instrument instead of the tree.
#
# So each row is recorded as known-divergent with a reason, and the check is
# bidirectional: a marked row that still disagrees is green, and a marked row
# that starts agreeing is red, because the marker is then a lie about the tree
# and must be deleted.
#
# Nothing in the MISSING class itself is marked. An entry is either a
# deliberately deferred slice or a console-chrome difference that no
# implementation of these five words could remove.
XDIVERGENT = {
    # The d2-* rows are all gated. STRING$ and SPACE$ always had their domain
    # check (get_byte_arg); what diverged was the abort shape
    # (docs/archive/spec-basic-abort-depth.md). CHR$ and LEFT$/RIGHT$/MID$ had none and are
    # covered end-to-end by `make str-domain-acceptance`
    # (docs/archive/spec-basic-str-domain.md).

    # -- console chrome: the two machines have different row counts ----------
    # The reference reserves a function-key row at KEY ON (bottom usable row 22);
    # zerobas paints none (23). Rows that are deliberately unpinned measure that
    # the clamp moves with KEY, and their `lr-key-off-*` twins pin it and agree
    # exactly (22/22 at KEY OFF 22, 23/23 at 23/24/255); pinning the unpinned
    # ones would delete the measurement. Hard-coding 22 into zerobas would be the
    # wrong way green: it would make zerobas's own last row unreachable by LOCATE
    # while PRINT still scrolls onto it. See docs/archive/spec-basic-missing-class.md §7.2.
    # The four `lr-row-*` pins and `lr-both-255` are retired because zerobas now
    # paints the function-key line (`keystr_tenant`'s FNK ops) and `key_on`
    # reserves the row by decrementing `CRTCNT`, measured as the console scroll
    # bound on both machines, so LOCATE and PRINT stop at 22 together. A fix
    # must move both: one that moved LOCATE alone left the rows stale while PRINT
    # still scrolled onto the row.
    # Measured after the fix, zerobas == VG-8020 on every cell: LOCATE 0,22/23/24
    # -> 22/22/22 (KEY ON), 22/23/23 (KEY OFF); the column survives a clamped
    # row; thirty PRINTs settle at 22 (ON) and 23 (OFF).

    # -- bottom-row marker rows ----------------------------------------------
    # These read where a character ends up after printing and scrolling, so they
    # fold in prompt and scroll behaviour rather than where LOCATE put the
    # cursor. The scroll-free CSRLIN/POS instrument measures the clamp directly.
    # xc-max reads CSRLIN after a PRINT at the last column of the bottom row, so
    # it captures where the wrap went; it converged because the bound it depends
    # on (`key_on` reserving the row through `CRTCNT`) became right.
    # loc-max-row / la-row-23 / la-row-24 folded in the prompt: zerobas's `ZB`
    # once shared the typed line's row and scrolled one row less per command than
    # the reference's `Ok`. With the prompt on its own row the marker lands at 21,5
    # on both.
}


def agree(a: str, b: str) -> bool:
    """zerobas's lowercase error wording is a documented divergence, so anything
    that looks like an error message compares case-insensitively."""
    return a.lower() == b.lower() or a == b


class Case:
    def __init__(self, battery, label, line, readout, mode="direct",
                 lines=None, display=None):
        self.battery = battery
        self.label = label
        self.line = line                # echo anchor
        # what the report shows. Normally the anchor is the case, but a multi-line
        # case's anchor is only its readout line, which would show
        # `PRINT "[";Y;X;"]"` for every LOCROW row and hide the LOCATE under test.
        self.display = display if display is not None else line
        self.readout = readout          # value | marker | tail | screen
        self.mode = mode
        self.lines = lines if lines is not None else [line]
        # classify from all the case's lines, not just the echo anchor: a
        # multi-line case's anchor is its last line, while LOCROW puts the word
        # under test on the first, so reading only the anchor would run it
        # two-sided against a zerobas without that word.
        words = set(re.findall(r"[A-Z]+", " ".join(self.lines)))
        self.calib = not (words & (set(UNDER_TEST) - set(IMPLEMENTED)))
        self.ref = None
        self.zb = None

    def spec(self):
        return (self.mode, self.lines)

    def read(self, raw):
        if self.readout == "marker":
            return marker(raw)
        if self.readout == "screen":
            return screen(raw)
        if self.readout == "tail":
            # an error row must not go through the bracket readout: the echo
            # itself contains '[' and ']', so a span search returns a slice of the
            # typed command.
            t = omsx_repl.screen_tail(raw, self.line)
            return " ".join(t.split()) if t else "<no result>"
        return value(raw, self.line)


IMPLEMENTED: set[str] = set()


def build() -> dict[str, list[Case]]:
    bat: dict[str, list[Case]] = {}
    bat["cal"] = [Case("cal", lb, ln, ro) for lb, ln, ro in CAL]
    bat["locate"] = [Case("locate", lb, ln, "marker") for lb, ln in LOCATE]
    bat["locerr"] = ([Case("locerr", lb, ln, "screen") for lb, ln in LOCERR]
                     + [Case("locerr", lb, ln, "marker") for lb, ln in LOCACC])
    bat["locrow"] = [Case("locrow", lb, LOCROW_PROBE, "value", mode="direct",
                          lines=[ln, LOCROW_PROBE], display=ln)
                     for lb, ln in LOCROW]
    bat["xchk"] = [Case("xchk", lb, ln, "value") for lb, ln in XCHK]
    bat["swap"] = [Case("swap", lb, ln, "value") for lb, ln in SWAP]
    bat["swaperr"] = ([Case("swaperr", lb, ln, "screen") for lb, ln in SWAPERR]
                      + [Case("swaperr", lb, ln, "value") for lb, ln in SWAPEFF])

    trace = []
    for lb, body in TRACE:
        if lb in STORED_EXPLICIT:
            continue
        trace.append(Case("trace", lb, " : ".join(body), "screen",
                          mode="stored", lines=body))
    for lb, numbered in STORED_EXPLICIT.items():
        # explicit line numbers: deliver as direct lines (each is a numbered
        # program line, which the REPL stores), then RUN.
        trace.append(Case("trace", lb, " : ".join(numbered), "screen",
                          mode="direct", lines=numbered + ["RUN"]))
    trace += [Case("trace", lb, ln, ro) for lb, ln, ro in TRACE_DIRECT]
    for lb, lines in TRACE_SPAN.items():
        trace.append(Case("trace", lb, " : ".join(lines), "screen",
                          mode="direct", lines=lines))
    bat["trace"] = trace

    bat["motor"] = [Case("motor", lb, ln, "screen") for lb, ln in MOTOR]
    bat["detok"] = [Case("detok", lb, " : ".join(lines), "screen",
                         mode="direct", lines=lines)
                    for lb, lines in DETOK.items()]
    # the relay itself, read back through the PPI Port C output latch. "tail"
    # readout: these print a number, the span after the echoed command line.
    bat["motorline"] = [Case("motorline", lb, ln, "tail", mode="direct")
                        for lb, ln in MOTORLINE]
    return bat


def check_echo_widths(bat: dict[str, list[Case]]) -> list[str]:
    """Every echo-anchored row must fit one screen row, or its readout dies
    silently and the row agrees while measuring nothing (see MAX_ECHO). Returns
    the offenders; the probe refuses to run rather than report dead rows."""
    bad = []
    for cases in bat.values():
        for c in cases:
            if c.readout != "tail" or c.mode != "direct":
                continue
            if len(c.line) > MAX_ECHO:
                bad.append(f"{c.battery}/{c.label}: {len(c.line)} chars "
                           f"(max {MAX_ECHO}) -- {c.line}")
    return bad


def main() -> int:
    global IMPLEMENTED
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", default=REF_MACHINE)
    ap.add_argument("--zb-machine", dest="zb_machine", default=ZB_MACHINE)
    ap.add_argument("--only", help="cal | locate | locerr | locrow | xchk | "
                                   "swap | swaperr | trace | motor | motorline | detok")
    ap.add_argument("--gate", action="store_true",
                    help="treat LOCATE/SWAP/TRON/TROFF/MOTOR as implemented -> "
                         "every row becomes a two-sided differential")
    ap.add_argument("--boot-per-case", dest="boot_per_case",
                    action="store_true")
    args = ap.parse_args()
    if args.gate:
        # the whole MISSING class is under test, with no exclusion
        IMPLEMENTED = set(UNDER_TEST)

    bat = build()
    if args.only:
        if args.only not in bat:
            print(f"unknown battery {args.only!r}; pick one of {list(bat)}")
            return 2
        bat = {args.only: bat[args.only]}
    wide = check_echo_widths(bat)
    if wide:
        print("REFUSING TO RUN -- these echo-anchored rows wrap, so their "
              "readout would die silently and the row would AGREE while "
              "measuring nothing:")
        for w in wide:
            print(f"  {w}")
        return 2

    cases = [c for b in bat.values() for c in b]
    batch = not args.boot_per_case

    both = [c for c in cases if c.calib]
    refonly = [c for c in cases if not c.calib]

    if both:
        print(f"# {len(both)} two-sided -> {args.machine} + {args.zb_machine}")
        _, rr, zz = omsx_repl.run_differential(
            args.machine, args.zb_machine, [c.spec() for c in both],
            lambda i, r, z: agree(both[i].read(r), both[i].read(z)),
            # The reset restores every global the cases can move, or a batched
            # row measures its predecessors. CSRSW ($FCA9): `LOCATE`'s third
            # argument is live, so a case running `LOCATE ,,1` enables the cursor
            # for every later case in the batch. All three machines boot
            # CSRSW = 0 (measured, evidence/csrsw_probe.py@3934b4f4d).
            batch=batch, reset=("NEW", "CLS", "POKE&HFCA9,0"))
        for c, r, z in zip(both, rr, zz):
            c.ref, c.zb = c.read(r), c.read(z)
    if refonly:
        print(f"# {len(refonly)} reference-only -> {args.machine}")
        raws = omsx_repl.run_cases(args.machine, [c.spec() for c in refonly],
                                   batch=batch,
                                   reset=("NEW", "CLS", "POKE&HFCA9,0"))
        for c, raw in zip(refonly, raws):
            c.ref = c.read(raw)

    ok = True
    if both:
        bad = 0
        print("\n=== CALIBRATION / GATE (must AGREE) ===")
        stale = 0
        for c in both:
            agreed = agree(c.ref, c.zb)
            why = XDIVERGENT.get(c.label)
            if why is None:
                good, tag = agreed, ("PASS" if agreed else "FAIL")
            else:
                # bidirectional: a marked row must still disagree; one that now
                # agrees means the marker is stale -- delete it.
                good = not agreed
                tag = "XDIV" if good else "STALE"
                stale += not good
            bad += not good
            ok = ok and good
            print(f"{tag:5} {c.battery:8} {c.label:14} "
                  f"{c.display[:34]:34} ref={c.ref[:22]:>22}  zb={c.zb[:22]:>22}")
        nx = sum(1 for c in both if c.label in XDIVERGENT)
        print(f"--- {len(both) - bad}/{len(both)} as recorded"
              f"   ({nx} expected-divergent, see XDIVERGENT)"
              + ("" if not bad else "   <-- red"))
        if stale:
            print(f"!!! {stale} STALE marker(s): a row recorded as divergent now "
                  f"AGREES. That is good news about the tree and bad news about "
                  f"this file -- remove it from XDIVERGENT.")
        for lb in sorted(set(XDIVERGENT) - {c.label for c in both}):
            print(f"!!! XDIVERGENT names {lb!r}, which no row in this run "
                  f"produced -- a renamed or deleted case leaves a marker that "
                  f"can never fire.")
            ok = False

    titles = {
        "cal": "CALIBRATION (shown above)",
        "locate": "LOCATE -- POSITIONS (row,col of the marker)",
        "locerr": "LOCATE -- ERRORS / BOUNDS",
        "locrow": "LOCATE -- O-1: WHERE an out-of-range arg LANDS (scroll-free)",
        "xchk": "LOCATE read back by CSRLIN/POS (declared cross-check)",
        "swap": "SWAP -- VALUES",
        "swaperr": "SWAP -- REJECTS / TYPE RULE",
        "trace": "TRON / TROFF -- SCREEN",
        "motor": "MOTOR -- LANGUAGE SURFACE ONLY (never 'the relay closed')",
        "motorline": "MOTOR -- THE RELAY ITSELF (PPI port C bit 4; 0 = motor ON)",
        "detok": "LIST ROUND-TRIP -- the $A2/$A3 dual namespace",
    }
    for name in ("locate", "locerr", "locrow", "xchk", "swap", "swaperr",
                 "trace", "motor"):
        if name not in bat:
            continue
        print(f"\n=== {titles[name]} — the ROM dictates ===")
        for c in bat[name]:
            twin = f"\n      {'':14} zb={c.zb}" if c.zb is not None else ""
            print(f"  {c.label:14} {c.display[:44]:44} -> {c.ref}{twin}")

    print("\n" + ("OK" if ok else "ATTENTION: see FAIL rows above"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
