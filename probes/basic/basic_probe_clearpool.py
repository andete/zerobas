#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The `CLEAR` string-pool partition, characterised against the VG-8020.

Why this exists
===============
zerobas has one free gap where the reference has two pools. Strings allocate
down from a ceiling into `[FRETOP, C)` and variables/arrays grow up to `ARYEND`;
`heap_alloc` fails only when the two meet (overflow/strheap.asm `ha_ok`). So the
string area and the variable area are the same memory, and `CLEAR`'s
`<string-space>` argument is evaluated and **discarded**
([`basic/clear.asm ex_clear`](../basic/clear.asm)).

The reference partitions them: `CLEAR n` sizes a string pool, measured exactly
(docs/archive/binfre-vg8020-characterization.md §1) --

    CLEAR 500 : PRINT FRE("")                        -> 500
    CLEAR 100 : PRINT FRE("")                        -> 100
    CLEAR 500 : A$=STRING$(100,"A") : PRINT FRE("")  -> 400

-- leaving six rows recorded but not gated, because no partition exists on this
side to pin them against. This probe measures the contract so it can be
implemented.

Design rules
------------
- `FRE("")` is the one machine-independent memory readout. `FRE(0)` answers
  with free variable space, a property of each machine's memory map, so it can
  only be gated as a relation. Once `CLEAR n` sizes the pool, `FRE("")` answers
  with a number the user chose, so the machines must agree exactly. Absolute
  rows are legitimate here and nowhere else.
- Every `FRE(0)` pair is read at equal depth, via pre-created variables.
  `FRE(0)` counts down to SP at ~6 bytes per nesting level, so
  `X=FRE(0): <allocate> :PRINT X-FRE(0)` straddles two evaluation depths and
  folds the evaluator's own frame size into the answer (measured: mixed
  828/108/23/18 vs equal-depth 816/96/11/6). The equal-depth form cancels the
  frame term. `FRE("")` is depth-immune on the reference, which is evidence
  for the two-pool model.
- `CLEAR` resets all variables, so in every case the `CLEAR` comes first and
  the subject's variables are created after it.
- No row may depend on the absolute value of `FRE(0)`: the two machines have
  different memory maps by construction (C-BIOS vs a stock VG-8020). Every
  numeric-pool row is a relation or an equal-depth delta.
- Error rows are read untrapped, through the echo-anchored screen tail, because
  `Out of string space` and `Out of memory` are different errors and the
  message is what a user sees; the tail also shows an abort's trailing junk.
- Every line stays under 37 characters (see ECHO_MAX), and the readout anchors
  on a short one. The echo of a line longer than the screen's `LINLEN` wraps
  onto a second row, after which `_echo_idx` can never match it, because it
  compares whole rows. Such rows read `<none>` on the reference and scored PASS
  when zerobas answered `<none>` too; agreeing on nothing is the failure this
  file exists to avoid. So each case is a list of short lines with the `PRINT`
  last (`basic_probe_str_domain.py`'s docstring warns about the same thing).

Message case is folded before comparison (the documented two-spelling split,
basic/arrays.asm@b4d0c6f:44).
"""
from __future__ import annotations
import argparse, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import omsx_repl  # noqa: E402

REF_MACHINE = "Philips_VG_8020"
ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")

# Guard limit. A line wraps at `LINLEN`, not at the screen width
# `omsx_repl.COLS` (40), and the machines do not boot at the same one: the
# reference at 37, zerobas at 39 (docs/archive/width-vg8020-characterization.md). A
# 39-character row reads `<no echo>` on both machines and scores PASS, the same
# agreeing-on-nothing this guard exists to prevent.
ECHO_MAX = 37

# Batteries reported but never gated. A never-gated bucket that outlives its
# reason is a gate that has quietly stopped measuring what it claims to.
UNGATED = ("rep", "share")

# the tslice subject: a 20 B variable whose self-concatenation is sliced.
# 40 B of result over 20+20 of transient, which is the whole finding.
BIG = 'X$="ABCDEFGHIJ"+"KLMNOPQRST"'

# (label, battery, [lines]). The last line carries the readout and is always
# short enough not to wrap (see the docstring). Batteries:
#   ctl   -- the apparatus. Read first; nothing else is readable if one fails.
#   repro -- the oracle's own recorded answers, checked against the reference
#            column alone (REPRO_EXPECT). Not a statement about zerobas.
#   size  -- does `CLEAR n` size the pool to exactly n?
#   hold  -- does allocating charge the pool, and does freeing give it back?
#   indep -- are the two pools independent? the core architectural claim.
#   oos   -- `Out of string space`, and is it distinct from `Out of memory`?
#   dflt  -- the boot default, and what a bare `CLEAR` does to the size.
#   dom   -- `CLEAR n`'s own argument domain.
#   hmem  -- the `,himem` argument's interaction with the pool.
#   share -- reported, never gated: the body-ownership divergence. zerobas owns
#            a body per variable; the reference decides ownership per source,
#            which shows up in both directions (an alias charges twice there, a
#            stored literal charges nothing). Reconciling them changes who owns
#            a body, not how big the pool is, so no pool arithmetic can make
#            them agree.
#   rep   -- reported, never gated: rows whose answer is a property of each
#            machine's memory map, so they can never be made to agree.
#   arychg-- the pool arithmetic of a string array-element store. Gated: all
#            four rows agree to the byte. They size the `oos` array-store error
#            rows, so gating them keeps the sizing honest.
#   tslice-- the transient peak of slicing a temp (see below).
CASES = [
    # --- controls: two-sided apparatus rows ---
    # A control must be a row both machines are expected to pass. The obvious
    # candidates -- `CLEAR 500:PRINT FRE("")` -> 500 -- are what zerobas is expected
    # to fail, so they are `repro` rows instead.
    ("ctl-strlen",   "ctl",  ['PRINT "[";LEN(STRING$(100,"A"));"]"']),
    ("ctl-strval",   "ctl",  ['A$="ABC"', 'PRINT "[";A$;"]"']),
    ("ctl-fre0",     "ctl",  ['PRINT "[";FRE(0)>1000;"]"']),
    ("ctl-frestr",   "ctl",  ['PRINT "[";FRE("")>0;"]"']),
    ("ctl-abort",    "ctl",  ['PRINT "[";ASC("");"]"']),
    # the anti-<none> control: a multi-line case whose subject allocates, so the
    # readout shape used by most rows below is proven to report a value rather
    # than <none>.
    ("ctl-multi",    "ctl",  ['A$=STRING$(100,"A")', 'PRINT "[";LEN(A$);"]"']),

    # --- reproduction: the oracle must still answer what it answered before ---
    ("repro-500",    "repro", ['CLEAR 500', 'PRINT "[";FRE("");"]"']),
    ("repro-200",    "repro", ['CLEAR 200', 'PRINT "[";FRE("");"]"']),
    ("repro-100",    "repro", ['CLEAR 100', 'PRINT "[";FRE("");"]"']),
    ("repro-hold",   "repro", ['CLEAR 500', 'A$=STRING$(100,"A")',
                               'PRINT "[";FRE("");"]"']),

    # --- does CLEAR n size the pool to exactly n? -----------------------------
    ("size-0",       "size", ['CLEAR 0', 'PRINT "[";FRE("");"]"']),
    ("size-1",       "size", ['CLEAR 1', 'PRINT "[";FRE("");"]"']),
    ("size-2",       "size", ['CLEAR 2', 'PRINT "[";FRE("");"]"']),
    ("size-50",      "size", ['CLEAR 50', 'PRINT "[";FRE("");"]"']),
    ("size-255",     "size", ['CLEAR 255', 'PRINT "[";FRE("");"]"']),
    ("size-256",     "size", ['CLEAR 256', 'PRINT "[";FRE("");"]"']),
    ("size-1000",    "size", ['CLEAR 1000', 'PRINT "[";FRE("");"]"']),
    ("size-4000",    "size", ['CLEAR 4000', 'PRINT "[";FRE("");"]"']),
    ("size-frac",    "size", ['CLEAR 100.7', 'PRINT "[";FRE("");"]"']),

    # --- does allocating charge the pool, and does freeing give it back? ------
    ("hold-1",       "hold", ['CLEAR 500', 'A$="A"', 'PRINT "[";FRE("");"]"']),
    ("hold-100-50",  "hold", ['CLEAR 500', 'A$=STRING$(100,"A")',
                              'B$=STRING$(50,"B")', 'PRINT "[";FRE("");"]"']),
    # reassignment: the old body becomes garbage. Does FRE("") reclaim it (a
    # collection) or does it stay charged? This decides whether the pool needs
    # its own GC or shares strheap_gc.
    ("hold-reassign","hold", ['CLEAR 500', 'A$=STRING$(100,"A")', 'A$="B"',
                              'PRINT "[";FRE("");"]"']),
    # a literal from the token stream -- is it copied into the pool at all?
    ("hold-literal", "hold", ['CLEAR 500', 'A$="ABCDE"',
                              'PRINT "[";FRE("");"]"']),
    # a string array element: same pool as a scalar's body?
    ("hold-array",   "hold", ['CLEAR 500', 'DIM A$(2)', 'A$(1)=STRING$(100,"A")',
                              'PRINT "[";FRE("");"]"']),
    # ...and at the same cost. hold-array is a resting reading in a pool with 400
    # bytes of slack, so it agrees whether the element store peaks at 100 or 200
    # (`FRE` GCs first, so the transient is gone before the readout). This row
    # removes the slack: an exact-fit pool is satisfied only by a store that peaks
    # at 100. It is the array-element counterpart of oos-exact.
    ("hold-arr-fit", "hold", ['CLEAR 100', 'DIM A$(2)', 'A$(1)=STRING$(100,"A")',
                              'PRINT "[";FRE("");"]"']),
    # a temp that is never stored: does an expression temp come out of the pool
    # and go straight back?
    ("hold-temp",    "hold", ['CLEAR 500', 'X=LEN(STRING$(100,"A"))',
                              'PRINT "[";FRE("");"]"']),

    # --- are the two pools independent? the core architectural claim ---
    # If they are, a string body is charged to the string pool and only the
    # variable entry to the numeric pool, so this delta is the entry size, not
    # entry+100. Equal depth via pre-created variables (see the docstring).
    ("ind-body",     "indep", ['CLEAR 500', 'X=0:Y=0', 'X=FRE(0)',
                               'A$=STRING$(100,"A")', 'Y=FRE(0)',
                               'PRINT "[";X-Y;"]"']),
    ("ind-body200",  "indep", ['CLEAR 500', 'X=0:Y=0', 'X=FRE(0)',
                               'A$=STRING$(200,"A")', 'Y=FRE(0)',
                               'PRINT "[";X-Y;"]"']),
    # ... and the converse: a numeric variable must not touch the string pool.
    ("ind-numvar",   "indep", ['CLEAR 500', 'Q=1', 'PRINT "[";FRE("");"]"']),
    ("ind-numarray", "indep", ['CLEAR 500', 'DIM Q(50)',
                               'PRINT "[";FRE("");"]"']),

    # --- `Out of string space` -- a distinct error from `Out of memory`? ---
    ("oos-over",     "oos", ['CLEAR 100', 'A$=STRING$(200,"A")']),
    ("oos-exact",    "oos", ['CLEAR 100', 'A$=STRING$(100,"A")',
                             'PRINT "[";FRE("");"]"']),
    ("oos-one-over", "oos", ['CLEAR 100', 'A$=STRING$(101,"A")']),
    ("oos-zero",     "oos", ['CLEAR 0', 'A$="X"']),
    ("oos-cumul",    "oos", ['CLEAR 100', 'A$=STRING$(60,"A")',
                             'B$=STRING$(60,"B")']),
    # Distinct from `Out of memory`? An over-large DIM must give the other error,
    # the numeric pool's exhaustion. `DIM Q(5000)` asks for 5001*8 = 40008 bytes,
    # which overruns the free variable space on both machines (the reference had
    # 28815 at CLEAR 200, zerobas 15667), so both must answer `Out of memory` and
    # neither `Out of string space`.
    ("oos-vs-oom",   "oos", ['CLEAR 100', 'DIM Q(5000)']),
    # An over-large alloc followed by a read of the pool: the reference aborts so
    # the PRINT never runs and the span reads <none>; a machine that does not
    # raise prints a number instead.
    ("oos-noread",   "oos", ['CLEAR 100', 'A$=STRING$(200,"A")',
                             'PRINT "[";FRE("");"]"']),

    # --- the string array-element store's own pool exhaustion ---
    # `ex_let_arr_str` raises `Out of string space` when the pool is exhausted, as
    # the scalar store does. The scalar row sits
    # beside the array one and both are gated, so a regression in either store
    # shows here.
    #
    # The discriminator is the message, never "did it error". Raising the error
    # through `ARY_ERR=4` would give FPERR=6 -> ERR 7 `Out of memory`, where the
    # reference says `Out of string space` (ERR 14); the store uses its own
    # `ARY_ERR=5`. Every row below is read as text through the echo-anchored tail
    # (or the bracket span), so the two are told apart; a row scored
    # error-vs-no-error would go green on the wrong error.
    #
    # Reference answers: ` 25 ` for oos-arystore-ctl; `Out of string space` for
    # oos-arystore, oos-autostore and oos-scalarstore; <none> (aborted) for
    # oos-arycont; `Out of memory` for oos-strdim-oom.
    #
    # Pool arithmetic these rows are sized against (the `arychg` battery measures
    # it): the sizes make the last line a store that cannot fit on either machine,
    # which is the only thing an echo-anchored tail can read in direct mode, since
    # an earlier line's abort is invisible to the tail of a later one.
    ("oos-arystore-ctl", "oos", ['CLEAR 200', 'DIM A$(5)',
                                 'B$=STRING$(25,"A")', 'A$(1)=B$',
                                 'PRINT "[";LEN(A$(1));"]"']),
    ("oos-arystore",  "oos", ['CLEAR 60', 'DIM A$(5)', 'B$=STRING$(25,"A")',
                              'A$(1)=B$', 'A$(2)=B$']),
    # the same store reached through auto-DIM rather than an explicit DIM: the
    # element is created by the resolve, and the copy is the same op=3.
    ("oos-autostore", "oos", ['CLEAR 60', 'B$=STRING$(25,"A")',
                              'A$(1)=B$', 'A$(2)=B$']),
    # The program runs on. Direct mode cannot see an earlier line's abort, so the
    # continuation claim is expressed within one line: the failing store and the
    # PRINT are `:`-joined, and a machine that aborts never reaches the bracket.
    # ref <none> / zb "OK" is the whole finding in one row.
    ("oos-arycont",   "oos", ['CLEAR 60:DIM A$(5)', 'B$=STRING$(25,"A")',
                              'A$(1)=B$:A$(2)=B$:PRINT"[OK]"']),
    # Makes it specific to the array-element store: same pool, same sizes, same
    # source variable; only the destination differs.
    ("oos-scalarstore","oos", ['CLEAR 60', 'B$=STRING$(25,"A")', 'C$=B$',
                               'D$=B$']),
    # The denominator row for the split; it rules out the cheap reading of it.
    # `ARY_ERR=4` serves two failures: the array's own allocation (variable space)
    # and `aeng_copy_str`'s heap_alloc (the string pool). A split keyed on the
    # array's type would send this row -- a string array whose slots will not fit
    # -- to `Out of string space`, and it is `Out of memory` on both machines. So
    # the split must be by site. 3 * 20001 = 60003 bytes: under $FFFF, so the
    # array size rule (`Subscript out of range`) does not fire, and over the free
    # variable space of both machines (28815 ref / 15667 zb), so both must
    # allocate-and-fail. The numeric twin is `oos-vs-oom` above.
    ("oos-strdim-oom","oos", ['CLEAR 100', 'DIM A$(20000)']),

    # --- the boot default, and what a BARE `CLEAR` does -----------------------
    ("dflt-boot",    "dflt", ['PRINT "[";FRE("");"]"']),
    # A bare CLEAR: does it reset the size to the default, or keep the current
    # one? Two defensible designs; dflt-keep is the discriminator.
    ("dflt-bare",    "dflt", ['CLEAR', 'PRINT "[";FRE("");"]"']),
    ("dflt-keep",    "dflt", ['CLEAR 500', 'CLEAR', 'PRINT "[";FRE("");"]"']),
    # `CLEAR ,himem` is a Syntax error on the reference, so a row that put the
    # CLEAR before a FRE readout would agree on both machines vacuously: the
    # statement never ran. The CLEAR is therefore the last line, so read() anchors
    # on its error tail and both machines must print the same refusal
    # (docs/archive/clearpool-vg8020-characterization.md §2.4).
    ("dflt-comma",   "dflt", ['CLEAR 500', 'CLEAR ,&HD000']),
    # RUN and NEW also reset variables -- do they resize the pool?
    ("dflt-new",     "dflt", ['CLEAR 500', 'NEW', 'PRINT "[";FRE("");"]"']),
    ("dflt-run",     "dflt", ['CLEAR 500', 'RUN', 'PRINT "[";FRE("");"]"']),

    # --- CLEAR n's own argument domain ---------------------------------------
    ("dom-neg",      "dom", ['CLEAR -1']),
    ("dom-huge",     "dom", ['CLEAR 60000']),
    ("dom-32768",    "dom", ['CLEAR 32768']),
    ("dom-99999",    "dom", ['CLEAR 99999']),
    ("dom-str",      "dom", ['CLEAR "200"']),

    # --- the `,himem` argument's interaction with the pool --------------------
    ("hmem-both",    "hmem", ['CLEAR 500,&HD000', 'PRINT "[";FRE("");"]"']),
    ("hmem-tight",   "hmem", ['CLEAR 500,&H9000', 'PRINT "[";FRE("");"]"']),
    # Vacuous for the same reason as dflt-comma: the boot default survives a
    # statement that did not execute (docs/archive/clearpool-vg8020-characterization.md
    # §2.8). Anchored on the refusal itself.
    ("hmem-only",    "hmem", ['CLEAR ,&HD000']),

    # --- oos-dim-huge: the array size rule ---
    # The reference answers `Subscript out of range` because it bounds the array
    # size before allocating (docs/archive/spec-basic-arrdim.md): the rule is
    # `elsize * PI(bound_k+1) > $FFFF`. This row is kept apart from oos-vs-oom,
    # which claims only that the two errors are distinct; combining them would
    # measure two things at once. It is gated: a never-gated row whose reason has
    # expired is how a gate quietly stops measuring what it says it measures.
    ("oos-dim-huge", "oos", ['CLEAR 100', 'DIM Q(20000)']),

    # --- body sharing: reported, never gated ---
    # zerobas owns a body per variable (sh_var_store heap-copies whatever the
    # rvalue descriptor points at); the reference decides ownership per source.
    # That single difference shows up in both directions, which is why these three
    # sit together and why no pool arithmetic reconciles them: making them agree
    # means changing who owns a string body, not how big the pool is. Out of scope
    # for the pool slice.
    ("hold-alias",   "share", ['CLEAR 500', 'A$=STRING$(100,"A")', 'B$=A$',
                               'PRINT "[";FRE("");"]"']),
    # Measured on the reference:
    #   direct  `A$="ABCDE"`            -> 495  (hold-literal, above: charges 5)
    #   stored  `10 A$="ABCDE" : RUN`   -> 500  (charges nothing)
    #   stored  a 25-char literal       -> 500  (still nothing -- so it is not
    #                                            5-bytes-of-noise, it is zero)
    # The reference points a stored literal's descriptor straight at the program
    # text, whose bytes are permanent; a direct line's buffer is transient, so
    # there it is forced to copy. The 25-char row is the discriminator: 5 vs 0 is
    # arguable as slack, 25 vs 0 is not.
    # This does not change heap_alloc. Charging zero requires storing by
    # reference, i.e. the body-sharing machinery hold-alias is about, so it is
    # reported here rather than gated. Hazard to know before implementing it: a
    # variable pointing into program text means `MID$(A$,1,1)="X"` writes into the
    # program.
    # RUN keeps POOLSIZE (dflt-run pins that separately), so `CLEAR 500` still
    # holds when the readout is taken.
    ("hold-lit-prog","share", ['CLEAR 500', '10 A$="ABCDE"', 'RUN',
                               'PRINT "[";FRE("");"]"']),
    ("hold-lit-p25", "share", ['CLEAR 500', '10 A$="AAAAAAAAAAAAAAAAAAAAAAAAA"',
                               'RUN', 'PRINT "[";FRE("");"]"']),

    # --- reported, never gated ---
    # Does the pool come out of the variable space? If it does, FRE(0) after
    # CLEAR 4000 is ~3800 less than after CLEAR 200. FRE(0) is a property of each
    # machine's memory map and can never be made to agree across two different
    # machines, so these are read as a pair on the reference column and their
    # difference is the finding. (The one-line form
    # `CLEAR 200:X=FRE(0):CLEAR 1000:PRINT X>FRE(0)` measures nothing: the second
    # CLEAR wipes X.)
    # --- string array-element pool arithmetic ---
    # What a string array-element store charges the pool, step by step. These rows
    # size the `oos` error rows above (an error row is only readable if the last
    # line is the one that cannot fit) and pin `arychg-dimonly`: a `DIM A$(n)`
    # charges the pool nothing, because the 3-byte [len][ptr] slots come out of
    # variable space. That is why the ARY_ERR split is by site (`oos-strdim-oom`).
    # Measured, ref / zb:
    #   arychg-dimonly  200 / 200
    #   arychg-scalar   175 / 175   (the reference charges 25, not 50)
    #   arychg-store1   150 / 150
    #   arychg-store2   125 / 125
    # "An alias charges twice" (the `share` battery) is about `B$=A$` and does not
    # generalise to a store out of a temp: the reference adopts a temp's body
    # exactly as zerobas does. All four agree to the byte, so all four are gated.
    ("arychg-dimonly","arychg", ['CLEAR 200', 'DIM A$(5)',
                                 'PRINT "[";FRE("");"]"']),
    ("arychg-scalar", "arychg", ['CLEAR 200', 'B$=STRING$(25,"A")',
                                 'PRINT "[";FRE("");"]"']),
    ("arychg-store1", "arychg", ['CLEAR 200', 'DIM A$(5)',
                                 'B$=STRING$(25,"A")', 'A$(1)=B$',
                                 'PRINT "[";FRE("");"]"']),
    ("arychg-store2", "arychg", ['CLEAR 200', 'DIM A$(5)',
                                 'B$=STRING$(25,"A")', 'A$(1)=B$', 'A$(2)=B$',
                                 'PRINT "[";FRE("");"]"']),

    ("rep-fre0-200", "rep", ['CLEAR 200', 'PRINT "[";FRE(0);"]"']),
    ("rep-fre0-4000","rep", ['CLEAR 4000', 'PRINT "[";FRE(0);"]"']),

    # The transient peak of `LEFT$(X$+X$,0)`, which a before/after FRE("") cannot
    # see. Routing LEFT$/RIGHT$/MID$ through str_snapshot_keep moved the
    # threshold 120 -> 100; 100 and 120 are gated here so that ground cannot
    # regress silently.
    ("tslice-100",  "tslice", ['CLEAR 100', BIG,
                               'PRINT "[";LEN(LEFT$(X$+X$,0));"]"']),
    ("tslice-120",  "tslice", ['CLEAR 120', BIG,
                               'PRINT "[";LEN(LEFT$(X$+X$,0));"]"']),
    # Separates the mechanism: slicing a variable is green at CLEAR 70 on every
    # side. Only slicing a temp diverges, so a tslice-70 failure that took this
    # row with it would be a different defect.
    ("tslice-var70","tslice", ['CLEAR 70', BIG,
                               'PRINT "[";LEN(LEFT$(X$,0));"]"']),

    # --- tslice rows near the peak ---
    # sh_append grows the accumulator in place when it is the top heap body, so
    # the transient peak is 3L+4 instead of 4L+4. Both references answer 0 at
    # CLEAR 70/80; these rows stop zerobas raising `Out of string space` there.
    ("tslice-70",   "tslice", ['CLEAR 70', BIG,
                               'PRINT "[";LEN(LEFT$(X$+X$,0));"]"']),
    ("tslice-80",   "tslice", ['CLEAR 80', BIG,
                               'PRINT "[";LEN(LEFT$(X$+X$,0));"]"']),
    # The pair that pins the peak to a single byte. These rows hold only X$ (20
    # B) -- there is no A$ here -- so the model is peak = 3L = 60, measured on all
    # three sides, not computed: 59 is `Out of string space` everywhere, 60
    # answers 0 everywhere. zerobas's peak equals the references' peak exactly.
    # tslice-59 is the load-bearing half. A row that merely passes says the pool
    # was big enough; a row that fails one byte lower says the peak is what the
    # mechanism claims. Without it, a change that stopped enforcing the pool at
    # all would leave every other tslice row green.
    # (The 3L+4 = 64 figure applies to fixtures that also hold a 4-byte A$, not
    # these.)
    ("tslice-59",   "tslice", ['CLEAR 59', BIG,
                               'PRINT "[";LEN(LEFT$(X$+X$,0));"]"']),
    ("tslice-60",   "tslice", ['CLEAR 60', BIG,
                               'PRINT "[";LEN(LEFT$(X$+X$,0));"]"']),
]


# The `repro` battery's expected reference answers, from
# docs/archive/binfre-vg8020-characterization.md §1. Checked against the oracle column
# alone: if the VG-8020 stops answering these, the oracle or the harness moved
# and no other row in the run means anything, whether or not zerobas agrees
# with it.
REPRO_EXPECT = {
    "repro-500":  "500",
    "repro-200":  "200",
    "repro-100":  "100",
    "repro-hold": "400",
}


def norm(s):
    """Fold message case (the documented two-spelling divergence). Runs of
    spaces are collapsed but never dropped, so whitespace-only junk still
    differs from no junk at all."""
    if s is None:
        return None
    return " ".join(s.casefold().replace("|", " | ").split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default=REF_MACHINE)
    ap.add_argument("--zb-machine", dest="zb_machine", default=ZB_MACHINE)
    ap.add_argument("--only")
    ap.add_argument("--batch", action="store_true",
                    help="share one boot across the matrix. NOT the default: a "
                         "case's CLEAR resizes the pool PERSISTENTLY, so it "
                         "leaks into every follower, and the reset that would "
                         "undo it is the very thing under measurement.")
    ap.add_argument("--gate", action="store_true",
                    help="fail on any divergence; without it every row is "
                         "reported as a straight differential")
    args = ap.parse_args()

    sel = [c for c in CASES if not args.only or args.only in c[0]]
    if not sel:
        print("APPARATUS FAILURE: no rows selected")
        return 1
    # Apparatus guard. The readouts are echo-anchored and an echo longer than
    # LINLEN wraps, after which it can never be matched. A row that cannot be read
    # is a silent hole, so this is an error, not a warning, and it fires before a
    # single emulator is booted.
    toolong = [(lbl, ln) for lbl, _b, lines in sel for ln in lines
               if len(ln) >= ECHO_MAX]
    if toolong:
        print(f"APPARATUS FAILURE: these lines are >= the reference's boot LINLEN "
              f"({ECHO_MAX}), so their echo wraps and the readout cannot anchor "
              f"on it:")
        for lbl, ln in toolong:
            print(f"     {lbl}: {len(ln)} chars {ln!r}")
        return 1

    specs = [("direct", ["CLS"] + lines) for _, _, lines in sel]

    def read(i, raw):
        """A value row reads the bracket span; an error row reads the
        echo-anchored tail. Both anchor on the case's last line. A value row
        that aborted has no ']' and reads <none>, which is distinguishable from
        a wrong value."""
        if raw is None:
            return None
        last = sel[i][2][-1]
        if "[" in last:
            v = omsx_repl.result_span_after_echo(raw, last)
            return v if v is not None else "<none>"
        t = omsx_repl.screen_tail(raw, last)
        return t if t is not None else "<no echo>"

    def compare(i, rr, zz):
        a, b = read(i, rr), read(i, zz)
        return a is not None and b is not None and norm(a) == norm(b)

    verdicts, ref_raws, zb_raws = omsx_repl.run_differential(
        args.machine, args.zb_machine, specs, compare,
        batch=args.batch, reset=("NEW", "CLS"))

    npass = 0
    for i, (label, battery, lines) in enumerate(sel):
        rt, zt = read(i, ref_raws[i]), read(i, zb_raws[i])
        ok = verdicts[i]
        gated = battery not in UNGATED
        npass += 1 if (ok and gated) else 0
        mark = "----" if not gated else ("PASS" if ok else "FAIL")
        print(f"{mark:5} {battery:5} {label:14} {':'.join(lines)[:44]:44}")
        print(f"        ref: {rt!r}")
        if not ok:
            print(f"        zb : {zt!r}")
        sys.stdout.flush()

    ntot = sum(1 for c in sel if c[1] not in UNGATED)
    nrep = len(sel) - ntot
    print(f"\n{npass}/{ntot} gated rows agree with the reference"
          + (f"  ({nrep} reported, never gated)" if nrep else ""))

    # --- the oracle check, before any verdict is read as a finding ---
    bad_repro = []
    for i, (label, _b, _l) in enumerate(sel):
        want = REPRO_EXPECT.get(label)
        if want is None:
            continue
        got = read(i, ref_raws[i])
        if norm(got) != norm(want):
            bad_repro.append(f"{label}: want {want!r}, oracle said {got!r}")
    if bad_repro:
        print("⚠️ THE ORACLE DID NOT REPRODUCE ITS OWN RECORDED ANSWERS:")
        for b in bad_repro:
            print(f"     {b}")
        print("   No row in this run is readable — the reference or the harness "
              "moved since docs/archive/binfre-vg8020-characterization.md §1.")
        return 1

    bad_ctl = [sel[i][0] for i in range(len(sel))
               if sel[i][1] == "ctl" and not verdicts[i]]
    if bad_ctl:
        print(f"⚠️ CONTROL ROWS DIVERGED ({', '.join(bad_ctl)}) — no other row in "
              f"this run is readable as a D-CLP finding")
        return 1
    if args.gate and npass != ntot:
        print("SOME FAILED")
        return 1
    print("ALL PASS" if npass == ntot else "REPORTED (not gated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
