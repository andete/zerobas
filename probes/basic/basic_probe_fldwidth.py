#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""What a `FIELD` width may be, and what `FIELD` does when it is not.

`ex_field` (basic/field.asm@4c2831f:282) `eval`s its field width and never
checks the result, so a string is accepted as a width. The residual filed in
`TODO.md` has a row that shows it, with no space in it:

  z.fldstr   FIELD#1,B$ AS A$(1)   CF-3300: Type mismatch   zerobas: OK

Two rows are not a denominator, and "the width" is four questions. `ex_field`
also runs a `call eval` for the channel, a `var_str_type` check on the target,
and the whole `AS` item parse in a loop, so this battery asks:

  1. What types may a width be? Eight numeric spellings that must keep working
     (`%`/`!`/`#` scalars, a parenthesised unsuffixed name, `+`/`*`
     expressions, a numeric array element, `LEN()`, `VAL()`) against four ways
     to reach a string (variable, literal, array element, function). A fix that
     refuses strings by refusing everything it cannot recognise would pass one
     row of the residual and break eight.
     The numeric spellings share the `AS` problem: `AS` is not a token
     (basic/kwtable.inc has no entry), so a width is followed by two bare
     letters, and an unsuffixed name scan crosses a space. `FIELD#1,N AS A$`
     therefore parses as the single name `NA$`. That is why `N%`, `(N)` and
     `N(1)` are in this battery and a bare `N` is only in `s.join`: the
     suffix, `)` or `(` terminates the scan before ` AS`.
  2. What domain? 0, negative, past the byte (256/257: `ex_field` keeps E and
     throws D away), past int16 (70000), a non-integer (10.7: truncate or
     round), and a running total past the record length (200+100 over a
     256-byte record). Every value is checked against the bound it is supposed
     to leave.
  3. Is it the width only, or the whole statement? The channel is a second
     `call eval` with no type check (`ch.str`), the target's type test answers
     ERR 2 where its `LSET` twin answers ERR 13 (`t.num` vs the shipped
     `t.numctl`), and the item parse is a loop, so the second item is where a
     per-item check and a once-at-entry one differ (`m.str2`, `m.trap`).
  4. Which error, in what order? `Type mismatch` vs `Illegal function call` vs
     `FIELD overflow` vs `Syntax error`: the name is the reading, and the
     reference is not assumed to map them the way this tree does. `o.wt` and
     `o.chan` make two checks compete in one statement so the order is measured
     rather than inferred from a source read.

The reading is `LEN(A$)`, the field's own width, not `OK`: `[OK]` cannot tell
"accepted as 10" from "accepted as 0". Every accepting row reads the width back
out of the field table and every refusing row reads the error name.

Every row has one reference. `FIELD`/`LSET` are Disk BASIC and a diskless
Philips VG-8020 answers `Syntax error` to the word, so recording that would
manufacture an agreement out of an absent disk controller. Every `dsk` row
rests on the National CF-3300 alone (the disposition basic_probe_fldary.py and
basic_probe_lvsites.py carry). `s.joinctl` needs no disk and is measured on
whatever reference sides are requested.

Every group carries its own positive control on the same fixture: the working
`FIELD#1,10 AS A$` form (`c.lit`), the two-item form (`c.two`), the LSET
read-back (`c.lset`), the in-domain running total (`d.sumok`), the expression
channel (`ch.expr`), `LSET`'s shipped ERR 13 (`t.numctl`) and the join with
FIELD taken out (`s.joinctl`). Without them a red row has two causes. A control
failing on a reference means the fixture is broken: exit 2, score nothing. A
control failing on zerobas is an ordinary divergence, scored, and it scopes its
own group.

Each row gets a fresh copy of the test image: these rows open a random-access
file and some write it, so a shared image would let one row's record buffer
decide another's reading.

The error-name match is case-insensitive on purpose. zerobas prints `File not
OPEN` where the reference prints `File not open`; message wording is a separate
surface, and a case-sensitive match would score that known divergence inside
every row that raises ERR 59. The canonical name is what is compared.

Clean-room: observed screen output only; the reference ROM is a black box.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import omsx_repl                                                 # noqa: E402
import probe_report                                              # noqa: E402
import probe_tmp                                                 # noqa: E402

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE",
                            "C-BIOS_MSX1_EU_REPACK_DISK")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
TEST_DSK = os.path.join(REPO, "disk", "test720.dsk")

SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW",), diska=False),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "SCREEN 0", "NEW"), diska=True),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5,
                   reset=("NEW",), diska=True),
}

OPEN = 'OPEN"TS.DAT"AS #1'

# (label, kind, [lines])   kind "dsk" needs a disk drive, "run" does not.
CASES = [
    # 0. Positive controls: the working forms on the same fixtures. The reading is
    # the width read back out of the field table; `[OK]` cannot tell "accepted as
    # 10" from "accepted as 0".
    ("c.lit",     "dsk", [OPEN, 'FIELD#1,10 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("c.two",     "dsk", [OPEN, 'FIELD#1,5 AS A$,7 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    ("c.lset",    "dsk", [OPEN, 'FIELD#1,5 AS A$', 'LSET A$="AB"',
                          'PRINT"[";A$;"]"']),
    # Must-not-disturb pair. A leading space before the width is skipped by
    # `exf_item`'s own `call skip_spaces`, which is dead code: `eval` reaches
    # `ev_f`, whose first instruction is `call ev_sp` (basic/expr.asm `ev_f`).
    # Deleting it pays for half the fix, so these rows go red if that reading is
    # wrong: one at the first item (fallthrough into exf_item) and one at the
    # second (the `jr` from exf_comma, past the comma).
    ("c.wsp",     "dsk", [OPEN, 'FIELD#1, 10 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("c.wsp2",    "dsk", [OPEN, 'FIELD#1,5 AS A$, 7 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),

    # 1. What types may a width be: the numeric family. Every one must keep
    # working; a "refuse what I do not recognise" fix passes s.* and breaks this
    # whole group.
    ("n.pct",     "dsk", ['N%=10', OPEN, 'FIELD#1,N% AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    ("n.bang",    "dsk", ['N!=10', OPEN, 'FIELD#1,N! AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    ("n.hash",    "dsk", ['N#=10', OPEN, 'FIELD#1,N# AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # The unsuffixed name, parenthesised. `FIELD#1,N AS A$` is s.join (the name
    # scan crosses the space and forms `NA$`); the `)` terminates the scan, so
    # this is the same value reaching the width by a spelling the scan cannot
    # swallow. Without it "a double variable width" has no green row.
    ("n.paren",   "dsk", ['N=10', OPEN, 'FIELD#1,(N) AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    ("n.expr",    "dsk", [OPEN, 'FIELD#1,4+6 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("n.mul",     "dsk", [OPEN, 'FIELD#1,2*5 AS A$', 'PRINT"[";LEN(A$);"]"']),
    # a numeric array element: the `(` terminates the name scan too.
    ("n.ary",     "dsk", ['DIM N(3)', 'N(1)=10', OPEN, 'FIELD#1,N(1) AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # function results: a numeric function of a string, and of a string literal.
    # Both are numeric at the point the width is read.
    ("n.fn",      "dsk", ['B$="ABCDEFGHIJ"', OPEN, 'FIELD#1,LEN(B$) AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    ("n.val",     "dsk", [OPEN, 'FIELD#1,VAL("10") AS A$',
                          'PRINT"[";LEN(A$);"]"']),

    # 2. The string family, the subject: four ways to put a string where a width
    # belongs. `s.var` is the residual's own `z.fldstr` in a cleaner spelling,
    # with no space in it.
    ("s.var",     "dsk", ['N$="X"', OPEN, 'FIELD#1,N$ AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    ("s.lit",     "dsk", [OPEN, 'FIELD#1,"X" AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("s.ary",     "dsk", ['DIM N$(3)', 'N$(1)="X"', OPEN,
                          'FIELD#1,N$(1) AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("s.fn",      "dsk", [OPEN, 'FIELD#1,STR$(10) AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # The residual's other row, verbatim (`z.fldvar`). An unsuffixed name: the
    # scan crosses the space, `N AS A$(1)` is the string array element `NA$(1)`,
    # and the width is therefore a string by a second road.
    ("s.join",    "dsk", ['DIM A$(3)', 'N=10', OPEN, 'FIELD#1,N AS A$(1)',
                          'PRINT"[";LEN(A$(1));"]"']),
    # ...and the control that says the join itself is exact, with FIELD taken out
    # of the picture. Needs no disk (`z.join`).
    ("s.joinctl", "run", ['DIM A$(3)', 'N=10', 'X=N AS A$(1)', 'PRINT"[OK]"']),

    # 3. The domain. Every value leaves the bound it is supposed to leave:
    #   0/-1  leave 1..255      256/257 leave the byte `ex_field` keeps in E
    #   70000 leaves int16      200+100 leaves the 256-byte random record
    ("d.zero",    "dsk", [OPEN, 'FIELD#1,0 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("d.neg",     "dsk", [OPEN, 'FIELD#1,-1 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("d.256",     "dsk", [OPEN, 'FIELD#1,256 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("d.257",     "dsk", [OPEN, 'FIELD#1,257 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("d.big",     "dsk", [OPEN, 'FIELD#1,70000 AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # truncate or round? The reading separates them: 10 vs 11.
    ("d.frac",    "dsk", [OPEN, 'FIELD#1,10.7 AS A$', 'PRINT"[";LEN(A$);"]"']),
    ("d.sum",     "dsk", [OPEN, 'FIELD#1,200 AS A$,100 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    # ...and the boundary, one byte either side of the 256-byte record: `d.sumok`
    # is the largest legal total and `d.sum1` the smallest illegal one. Both
    # per-item widths are inside 0..255, so no per-item domain rule can reach
    # them; that makes the record-length check a separate question.
    ("d.sum1",    "dsk", [OPEN, 'FIELD#1,200 AS A$,57 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    # the control for d.sum/d.sum1: the same two-item shape, total exactly 256.
    ("d.sumok",   "dsk", [OPEN, 'FIELD#1,200 AS A$,56 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    # Record length. Every `d.sum*` row above uses the default 256-byte record, so
    # none separates "checked against the record length" from "checked against a
    # constant 256": both rules predict the same readings. These rows open a
    # non-default record and put the boundary where the two rules disagree
    # (docs/spec-basic-fldwidth.md §6.5). Under the record-length rule:
    #   r.openctl  ` OK ` on both        -- `LEN=` parses at all
    #   r.ok       ` 64 ` on both        -- total == record, legal either way
    #   r.over     CF-3300 FIELD overflow / zerobas ` 65 `
    #   r.mid      CF-3300 FIELD overflow / zerobas ` 200 `
    #   r.sum      CF-3300 FIELD overflow / zerobas ` 60  50 `
    # Under a constant-256 rule r.over/r.mid/r.sum would read ` 65 ` / ` 200 ` /
    # ` 60  50 ` on the CF-3300 too.
    #
    # r.openctl is load-bearing: if `LEN=` is a syntax error on zerobas, every
    # row below reads "error" on that side for a reason unrelated to ERR 50, and
    # the battery would look like a record-length finding while measuring an
    # OPEN parse gap.
    ("r.openctl", "dsk", ['OPEN"TS.DAT"AS #1 LEN=64', 'PRINT"[";"OK";"]"']),
    ("r.ok",      "dsk", ['OPEN"TS.DAT"AS #1 LEN=64', 'FIELD#1,64 AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    ("r.over",    "dsk", ['OPEN"TS.DAT"AS #1 LEN=64', 'FIELD#1,65 AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # the same question with a wide margin, still under the default 256, so a
    # constant-256 implementation cannot agree by accident.
    ("r.mid",     "dsk", ['OPEN"TS.DAT"AS #1 LEN=64', 'FIELD#1,200 AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # and on the running total rather than one item, the shape d.sum tests
    # against the default record.
    ("r.sum",     "dsk", ['OPEN"TS.DAT"AS #1 LEN=100',
                          'FIELD#1,60 AS A$,50 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    # r.sum ran two questions together (a non-tiling `LEN=100` and the running
    # total), so these two separate them:
    #   r.len100  the `LEN=` parse alone, no FIELD at all: ` OK ` expected
    #   r.sum128  the running total against a power-of-two record: FIELD overflow
    #             expected on the CF-3300
    # r.len100 is the first reading of a non-tiling `LEN=` against the reference.
    # docs/archive/disk/diskbasic-option-surface.md claimed the behaviour was
    # byte-identical to the CF-3300, but the probe it cites
    # (probes/disk/disk_probe_openlen.py) drives only LEN=128, a power of two: a
    # claim is only as wide as the corpus behind it.
    ("r.len100",  "dsk", ['OPEN"TS.DAT"AS #1 LEN=100', 'PRINT"[";"OK";"]"']),
    ("r.sum128",  "dsk", ['OPEN"TS.DAT"AS #1 LEN=128',
                          'FIELD#1,100 AS A$,50 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    # The row that decides which post-eval check. A deferred FPERR (division by
    # zero) rides the same statement-boundary mechanism as TMISMATCH, and
    # `check_expr_errors` tests both in one 3-byte call while an inline
    # TMISMATCH-only test costs 7. Whether that is the right answer is a reading,
    # not a byte count.
    ("d.div",     "dsk", [OPEN, 'FIELD#1,1/0 AS A$', 'PRINT"[";LEN(A$);"]"']),

    # 4. Is it the width only? The channel is a second unchecked eval.
    ("ch.str",    "dsk", ['N$="1"', OPEN, 'FIELD#N$,10 AS A$',
                          'PRINT"[";LEN(A$);"]"']),
    # the control: a numeric expression channel is legal and works.
    ("ch.expr",   "dsk", [OPEN, 'FIELD#0+1,10 AS A$', 'PRINT"[";LEN(A$);"]"']),

    # 5. The second item: where a per-item check and a once-at-entry one differ.
    ("m.str2",    "dsk", ['N$="X"', OPEN, 'FIELD#1,5 AS A$,N$ AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),
    # ...and whether the first item survived the second one's refusal. The
    # handler reads ERR and the first field's width in one row.
    ("m.trap",    "dsk", ['ON ERROR GOTO 60', 'N$="X"', OPEN,
                          'FIELD#1,5 AS A$,N$ AS B$', 'END',
                          'PRINT"[";ERR;LEN(A$);"]"']),
    ("m.neg2",    "dsk", [OPEN, 'FIELD#1,5 AS A$,-1 AS B$',
                          'PRINT"[";LEN(A$);LEN(B$);"]"']),

    # 6. The target's type: the twin of the `LSET` target check, one statement
    # over. `ex_field` answers its `var_str_type` miss with `exf_syn` (ERR 2)
    # where `lrset_common`, the same test in the same file, answers ERR 13 (as
    # measured on the CF-3300). Whether the reference splits them is a reading,
    # not a deduction.
    ("t.num",     "dsk", [OPEN, 'FIELD#1,10 AS A', 'PRINT"[OK]"']),
    # `LSET`'s shipped row, unchanged, as this group's control.
    ("t.numctl",  "dsk", [OPEN, 'A=1', 'LSET A=2', 'PRINT"[OK]"']),
    # Negative control: no `AS` at all must stay refused, so a width fix that
    # accepted anything has a row in its way.
    ("t.noas",    "dsk", [OPEN, 'FIELD#1,10 A$', 'PRINT"[OK]"']),
    # ...and the second negative control, which bounds the ERR-13 change.
    # `ex_field` answers four different faults with the same `exf_syn`; only one
    # of them (the target resolved to a non-string) should become ERR 13. A
    # target that is not a name at all must stay ERR 2, or the fix has widened
    # from "wrong type" to "anything I dislike".
    ("t.nonm",    "dsk", [OPEN, 'FIELD#1,10 AS 5', 'PRINT"[OK]"']),

    # 7. Order: two checks competing inside one statement. A string width and a
    # numeric target: whichever error appears is the one the reference reaches
    # first.
    ("o.wt",      "dsk", ['N$="X"', OPEN, 'FIELD#1,N$ AS A', 'PRINT"[OK]"']),
    # `o.wt` cannot order the two checks: both faults raise ERR 13, so it agrees
    # whichever fires. `o.dt` can: a domain-bad width (ERR 5) against a numeric
    # target (ERR 13), two different codes.
    ("o.dt",      "dsk", [OPEN, 'FIELD#1,-1 AS A', 'PRINT"[OK]"']),
    # a channel that is not open (MAXFILES defaults to 1) and a string width.
    ("o.chan",    "dsk", ['N$="X"', OPEN, 'FIELD#2,N$ AS A$', 'PRINT"[OK]"']),
]

NO_DISK_SIDES = ("vg8020",)

CONTROLS = ("c.lit", "c.two", "c.lset", "d.sumok", "ch.expr", "t.numctl",
            "s.joinctl")
CONTROL_WANT = {"c.lit": " 10 ", "c.two": " 5  7 ", "c.lset": "AB   ",
                "d.sumok": " 200  56 ", "ch.expr": " 10 ",
                "t.numctl": "<Type mismatch>", "s.joinctl": "<Type mismatch>"}
NEGATIVE = ("t.noas", "t.nonm")
LABEL_W = 10

# Each row is evidence about its own question only while its group's control
# is green on zerobas.
SITE_CONTROL = {
    "n.pct": "c.lit", "n.bang": "c.lit", "n.hash": "c.lit",
    "n.paren": "c.lit", "n.expr": "c.lit", "n.mul": "c.lit",
    "n.ary": "c.lit", "n.fn": "c.lit", "n.val": "c.lit",
    "s.var": "c.lit", "s.lit": "c.lit", "s.ary": "c.lit", "s.fn": "c.lit",
    "s.join": "c.lit",
    "d.zero": "c.lit", "d.neg": "c.lit", "d.256": "c.lit", "d.257": "c.lit",
    "d.big": "c.lit", "d.frac": "c.lit", "d.div": "c.lit",
    "d.sum": "d.sumok", "d.sum1": "d.sumok",
    "m.str2": "c.two", "m.trap": "c.two", "m.neg2": "c.two",
    "ch.str": "ch.expr",
    "t.num": "t.numctl", "t.noas": "c.lit", "t.nonm": "c.lit",
    "o.wt": "t.numctl", "o.dt": "t.numctl", "o.chan": "c.lit",
    "c.wsp": "c.lit", "c.wsp2": "c.two",
}

# Deferred rows are measured and printed but never scored. A deferred row that
# starts agreeing is itself a finding, so each is pinned to its reading. The
# record-length rule is documented in docs/spec-basic-fldwidth.md §6.5.
DEFERRED: dict[str, str] = {
    # Empty: the record-length rows (`r.*`, `d.sum`, `d.sum1`) are all scored. A
    # deferred row cannot fail, so promoting one is the stricter move.
}


SENTINELS = ("<NO CAPTURE>", "<NO OUTPUT>", "<RUN SCROLLED OFF>",
             "<NO DISK ON THIS SIDE>")

# Canonical name -> the spellings any side may print for it. The match is
# case-insensitive on purpose: `File not OPEN` (zerobas) vs `File not open`
# (reference) is a separate message-wording surface, and scoring it here would
# put that divergence inside every ERR 59 row.
_ERRORS = ("Type mismatch", "Syntax error", "Illegal function call",
           "Overflow", "Division by zero", "FIELD overflow", "Internal error",
           "Bad file number", "File already open", "File not open",
           "Bad file mode", "Sequential I/O only", "Subscript out of range",
           "Redimensioned array", "Out of memory", "Out of string space",
           "String too long", "Missing operand", "Device I/O error",
           "NEXT without FOR", "Undefined line number", "Unprintable error",
           # Message strings from sub/errmsg.asm and basic/. `Input past end` has
           # to be spelled: a `GET` past EOF on a freshly created empty file
           # raises it, and an unreadable answer on the reference side reads as
           # "the reference is broken".
           # not found the same way. Re-derived, not hand-listed.
           "Input past end", "File not found", "File still open",
           "Bad file name", "Bad drive name", "Bad sector number", "Bad FAT",
           "Illegal direct", "Direct statement in file", "Can't CONTINUE",
           "No RESUME", "RESUME without error", "RETURN without GOSUB",
           "Out of DATA", "Undefined user function", "Line buffer overflow",
           "String formula too complex")
# Longest needle first: `Overflow` is a substring of `FIELD overflow`, so
# listing it earlier would score `FIELD overflow in 30` as `<Overflow>` and hide
# the error name this battery looks for.
ERRORS = tuple(sorted(_ERRORS, key=len, reverse=True))


def bracket(raw: str | None) -> str:
    """The `[...]` span the RUN printed, or a canonical error name.

    The tail after `RUN` is read, not the whole screen: the program text is on
    the screen too, and every fixture here contains the word `FIELD`."""
    if raw is None:
        return "<NO CAPTURE>"
    tail = omsx_repl.screen_tail(raw, "RUN")
    if tail is None:
        # not "no output": `RUN` off the top of a SCREEN 0 page means the
        # program printed more than a screenful, i.e. a runaway
        # (docs/spec-basic-namspc.md §10.5(c)).
        return ("<RUN SCROLLED OFF>" if str(raw).strip() else "<NO CAPTURE>")
    txt = " ".join(str(tail).split("\n"))
    i = txt.find("[")
    j = txt.find("]", i + 1)
    if i >= 0 and j > i:
        return txt[i + 1:j]
    low = txt.lower()
    for e in ERRORS:
        if e.lower() in low:
            return f"<{e}>"
    # The screen had text and the alphabet could not name it. That is a fault in
    # this probe, not a missing reading, and `<NO OUTPUT>` would hide it (a blank
    # on the CF-3300 side reads as "the reference is broken"). Carry the text.
    if low.replace("ok", "").strip():
        return f"<UNREADABLE: {txt.strip()[:48]}>"
    return "<NO OUTPUT>"


def run_side(side: str, only: list[str]) -> dict:
    cfg = SIDES[side]
    out = {}
    for label, kind, lines in CASES:
        if only and label not in only:
            continue
        if kind == "dsk" and side in NO_DISK_SIDES:
            # not a reading: a diskless machine cannot express the question, and
            # its `Syntax error` would manufacture an agreement with zerobas.
            out[label] = "<NO DISK ON THIS SIDE>"
            continue
        kw = {}
        if cfg["diska"]:
            # a fresh image per row: these rows OPEN (and some write) a
            # random-access file.
            dsk = probe_tmp.tmp(f"zb_fldwidth_{side}_{label}.dsk")
            shutil.copy(TEST_DSK, dsk)
            kw["diska"] = dsk
        body = [f"{10 * (k + 1)} {ln}" for k, ln in enumerate(lines)]
        caps = omsx_repl.run_cases(
            cfg["machine"], [("direct", list(cfg["reset"]) + body + ["RUN"])],
            batch=False, reset=(), boot=cfg["boot"], step=cfg["step"], **kw)
        out[label] = bracket(caps[0])
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description="D-FLDWIDTH: what a FIELD width may BE, and what FIELD "
                    "does when it isn't")
    ap.add_argument("--sides", default="cf3300,zb")
    ap.add_argument("--only", default="")
    ap.add_argument("--gate", action="store_true",
                    help="exit 1 unless every scored row matches its reference")
    a = ap.parse_args()

    sides = [s for s in a.sides.split(",") if s]
    only = [o for o in a.only.split(",") if o]
    for s in sides:
        if s not in SIDES:
            sys.stderr.write(f"unknown side {s!r}\n")
            return 2

    results = {s: run_side(s, only) for s in sides}
    present = [lab for lab, _, _ in CASES
               if any(lab in results[s] for s in sides)]

    print("D-FLDWIDTH — what a FIELD width may BE, and what FIELD does when "
          f"it isn't   sides: {', '.join(sides)}")
    print("=" * 78)

    # Only a reference can say the apparatus is broken. A control that fails on
    # `zb` is a finding and is scored below like any other row.
    bad = []
    for ctl in CONTROLS:
        if ctl not in present:
            continue
        for s in sides:
            if s == "zb":
                continue                # a zerobas miss is a result, not a break
            got = results[s].get(ctl)
            if got in (None, "<NO DISK ON THIS SIDE>"):
                continue                # not a reading, not a failure
            if got != CONTROL_WANT[ctl]:
                bad.append((ctl, s, got, CONTROL_WANT[ctl]))
    if bad:
        for lab, s, got, exp in bad:
            print(probe_report.row("FAIL", lab, LABEL_W, {s: got},
                                   "   [POSITIVE CONTROL]"))
            print(f"        wanted {exp!r}")
        print("\n*** A POSITIVE CONTROL FAILED ON A REFERENCE, so nothing was "
              "measured.\n"
              "    Each control is the WORKING form of its own group's fixture "
              "-- the same\n"
              "    program with the offending width/target/channel put right. "
              "A REFERENCE\n"
              "    failing it means the fixture is broken (a disk that did not "
              "mount, a\n"
              "    channel that never opened), not that the rule is wrong. (A "
              "control failing\n"
              "    on `zb` is NOT this: that is an ordinary divergence and IS "
              "scored, because\n"
              "    only a reference is supposed to be right.) Check "
              "build/*.rom, `make\n"
              "    repack-machine` and `make latch-check`, THEN re-read the "
              "rows. Exit 2 (not\n"
              "    1) = the instrument was broken, NOT a regression.")
        for lab in present:
            vals = {s: results[s][lab] for s in sides if lab in results[s]}
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   "   (not scored)"))
        print(probe_report.footer(len(bad) + len(present), 0,
                                  "NOT MEASURED (a positive control failed)"))
        return 2

    def ctl_red_on_zb(ctl: str) -> bool:
        got = results.get("zb", {}).get(ctl)
        if got in (None, "<NO DISK ON THIS SIDE>"):
            return False
        return got != CONTROL_WANT[ctl]

    if len(sides) < 2:
        n = 0
        for lab in present:
            for s in sides:
                if lab in results[s]:
                    print(probe_report.row("--", lab, LABEL_W,
                                           {s: results[s][lab]}))
                    n += 1
        print(probe_report.footer(n, 0, "CHARACTERIZATION (one side)"))
        print("=" * 78)
        print(f"{n} row(s) on {sides[0]} — no agreement verdict from one side")
        return 0

    agree = dis = noref = onlyone = refsplit = deferred = 0
    rotted: list[tuple[str, str]] = []
    for lab in present:
        vals = {s: results[s][lab] for s in sides if lab in results[s]}
        refs = {s: v for s, v in vals.items()
                if s in ("vg8020", "cf3300") and v not in SENTINELS}
        if lab in DEFERRED:
            deferred += 1
            moved = DEFERRED[lab].drift(vals)
            if moved:
                rotted.append((lab, moved))
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   f"   [{DEFERRED[lab]}]"
                                   + (f"   🔴 FACE ROTTED: {moved}" if moved else "")))
            continue
        note = "   [POSITIVE CONTROL]" if lab in CONTROLS else ""
        if lab in NEGATIVE:
            note = "   [NEGATIVE CONTROL — the reference REFUSES this]"
        own = SITE_CONTROL.get(lab)
        if own and own in present and ctl_red_on_zb(own):
            note += ("   [ITS OWN GROUP CONTROL IS RED ON zb — this row is NOT "
                     "evidence about the WIDTH]")
        if not refs:
            noref += 1
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   "   [NO REFERENCE ON ANY REQUESTED SIDE]"))
            continue
        if len(set(refs.values())) > 1:
            refsplit += 1
            dis += 1
            print(probe_report.row("DIFF", lab, LABEL_W, vals,
                                   note + "   [REFERENCES DISAGREE — no oracle "
                                          "for this row]"))
            continue
        if len(refs) == 1:
            onlyone += 1
            note += f"   [ONE REFERENCE ONLY ({list(refs)[0]}) — Disk BASIC]"
        oracle = list(refs.values())[0]
        zb = vals.get("zb")
        ok = zb == oracle and zb not in SENTINELS
        agree += ok
        dis += not ok
        print(probe_report.row("ok" if ok else "DIFF", lab, LABEL_W, vals, note))

    print(probe_report.footer(len(present), len(present) - noref - deferred,
                              f"{agree} agree, {dis} diverge, "
                              f"{noref} without a reference, "
                              f"{deferred} deferred (not scored)"))
    print("=" * 78)
    print(f"{agree}/{agree + dis} readings match their reference "
          f"({len(CASES)} cases, {len(CONTROLS)} positive controls, "
          f"{len(NEGATIVE)} negative controls, "
          f"{onlyone} row(s) with ONE reference only, "
          f"{noref} row(s) without a reference, "
          f"{refsplit} row(s) where the references disagree, "
          f"{len(DEFERRED)} DEFERRED row(s) measured but not scored)")
    print("🔴 ORACLE STRENGTH IS NOT UNIFORM: every `FIELD`/`LSET` row is Disk "
          "BASIC, which a diskless VG-8020 cannot express — they rest on the "
          "CF-3300 ALONE. Only `s.joinctl` can have two references.")
    print("DENOMINATOR: (WHAT TYPE the width expression has: an integer "
          "literal, a `%`/`!`/`#` scalar, a parenthesised unsuffixed name, a "
          "numeric array element, a `+`/`*` expression, a numeric FUNCTION of a "
          "string (LEN) and of a literal (VAL) -- against a string VARIABLE, a "
          "string LITERAL, a string ARRAY ELEMENT, a string FUNCTION, and the "
          "unsuffixed name that D-NAMSPC's name scan JOINS with the following "
          "`AS` into a string reference) x (WHAT DOMAIN: 0, negative, past the "
          "BYTE ex_field keeps (256/257), past int16 (70000), a non-integer "
          "(10.7 -- truncate or round), and a RUNNING TOTAL past the 256-byte "
          "record) x (WHICH SURFACE: the width, the CHANNEL's own unchecked "
          "eval, the TARGET's type test, and the SECOND item of a multi-item "
          "list, which is where a per-item check and a once-at-entry one "
          "differ) x (WHICH ERROR and IN WHAT ORDER: two competing faults in "
          "one statement, width-vs-target and channel-vs-width). Every group "
          "carries the WORKING form of its own fixture as its positive "
          "control, and every accepting row reads the WIDTH BACK rather than "
          "printing OK. NOT COVERED: `GET`/`PUT` record I-O through a bad "
          "field; a `LEN=` record length other than the 256-byte default; "
          "`FIELD` on a CAS: channel; and message WORDING (D-MSGEXACT's "
          "surface -- the error-name match here is case-insensitive).")
    if rotted:
        print("🔴 DEFERRED FACE(S) ROTTED — a deferral is a PIN, not a "
              "note (D-DEFERPIN). The row still may not be scored; what moved "
              "is the reading the deferral's REASON is written about:")
        for _lab, _why in rotted:
            print(f"    {_lab}  {_why}")
    if a.gate and (dis or rotted):
        sys.stderr.write(f"fldwidth: {dis} reading(s) diverge [+{len(rotted)} rotted deferred face(s)]\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
