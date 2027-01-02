#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Line-number blank/charset probe: what a blank inside a line number does.

Spec: docs/archive/spec-basic-lnblank.md.  Measurement:
docs/archive/lnblank-msx1-characterization.md.

Despite the name this is the crunch's whole blank/charset surface: `num`,
`lit`/`dec`, `exp`, `nam` and `dot`/`dotd` (docs/archive/spec-basic-namedot.md; a '.'
inside an identifier, whose decisive row `20 A=B.5` contains no blank). The
batteries share one probe because the earlier cells are the later batteries'
must-not-move controls, and ONLY= selects them together.

Why it exists
=============
The `tok` battery of probes/basic/basic_probe_linemax.py had a failing
two-sided control unrelated to line length
(probes/basic/basic_probe_linemax.py@5eaf1d7:139):

    typed:      20 0#0#0#0#0#
    VG-8020 ->  line 200, body = 0x23 ('#') + four double literals
    zerobas ->  line 20,  body = five double literals

The reference's line-number scan crossed the blank and kept accumulating (`20`
+ ` ` + `0` = 200); zerobas stopped at it. Same source text, different line
number and different body. There the row was a confound and the battery
avoided it by putting `A=` in the payload; here it is the subject.

Two named rules, and every row separates them
=============================================
  rule T (terminate) -- the scan ends at the first non-digit.  zerobas today.
  rule S (skip)      -- blanks are transparent; the scan ends at the first
                        non-digit, non-blank.

A row where T and S predict the same bytes is a control and is labelled one.
It is pinned because it agrees: such a cell caught a regression in an earlier
signed-off design. Every other row is chosen so the two rules predict
different bytes, since a cell that agrees can agree for the wrong reason.

Two oracles, not one
====================
Every row is asked of the VG-8020 and the CF-3300. A rule both show is a
property of MSX-BASIC, which zerobas implements faithfully; a rule only one
shows is a property of that ROM, and copying it would be a mistake a single
oracle cannot detect. This is affordable because the readout is memory, not
screen: the CF-3300 boots Disk BASIC in SCREEN 1, which would otherwise need
the geometry handling diskbasic_probe_chancost.py carries.

The instrument
==============
`("stored_line", TXTTAB)`: omsx_repl's __hex_line dereferences TXTTAB ($F676)
and returns the exact bytes of the first stored line, using the link word for
the extent so an embedded $00 in a value byte never truncates it. It is the
only readout that tells "different line number" from "different body".

The link word is never compared. It is an absolute address, and the CF-3300's
Disk BASIC text base is not the VG-8020's $8001, so comparing raw captures
would report every row as divergent. `decode()` reads the line number and body
and drops the link."""
from __future__ import annotations
import argparse, os, shutil, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import omsx_repl  # noqa: E402

TXTTAB = 0xF676          # sysvar: pointer to the BASIC text base (all machines)
SRC_DSK = os.path.join(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))), "disk", "test720.dsk")

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")

# side -> how to drive it. `reset` is emitted before every case.
#
# The CF-3300's leading "" answers the boot date prompt: an empty line injects
# a bare CR, which accepts the default date, and at the BASIC prompt every
# later one is a no-op. Emitting it per case costs a step and needs no library
# change. The 4.5 s cadence is measured: the CF-3300 eats keystrokes at
# shorter ones (diskbasic_probe_chancost.py `build_tcl`).
#
# `diska` is a /tmp copy, never the committed image: nothing here writes to a
# disk, but handing openMSX the repo's own .dsk risks mutating a committed
# artifact.
SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW",), diska=None),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "NEW"), diska=SRC_DSK),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5,
                   reset=("NEW",), diska=None),
}
REF_SIDES = ("vg8020", "cf3300")

TAB = "\t"

# --- the `num` battery: the leading line number (program.asm parse_lineno)
# ---
# Payloads end in `REMX` because REM keeps the rest of its line verbatim on
# every MSX (basic/tokenise.inc `tk_notkw`), so the body reads back as $8F +
# 'X' with no token decoding.
NUM = [
    # label          typed lines                       role
    ("num-plain",    ["20 REMX"]),        # control: T and S both -> line 20
    ("num-nospace",  ["20REMX"]),         # control: no blank at all
    ("num-stop",     ["2 X=1"]),          # control: a letter stops the scan on
                                          # both (linemax:145 already asserts it)
    ("num-lead",     [" 20 REMX"]),       # control: dispatch_line skip_spaces
    ("num-blank1",   ["2 0 REMX"]),       # T -> line 2;  S -> line 20
    ("num-blank2",   ["2  0 REMX"]),      # is any run of blanks transparent?
    ("num-blank3",   ["2 0 0 REMX"]),     # T -> line 2;  S -> line 200
    ("num-filed",    ["20 0#0#0#0#0#"]),  # the filed row, reproduced verbatim
    ("num-mid",      ["20 0REMX"]),       # T -> line 20 + '0'; S -> line 200
    ("num-body1",    ["20  REMX"]),       # body-offset axis: is a blank kept?
    ("num-body2",    ["20   REMX"]),      # three blanks
    ("num-zero",     ["0 REMX"]),         # control: line 0
    ("num-max",      ["6 5 5 2 9 REMX"]), # S -> 65529, the documented ceiling
    ("num-over",     ["6 5 5 3 0 REMX"]), # S -> 65530: accepted, or refused?
    ("num-huge",     ["9 9 9 9 9 REMX"]), # S -> 99999: wraps, or refused?
    # The three rows above cannot answer the range question on a machine that
    # stops at the blank: zerobas reads `6 5 5 3 0 REMX` as line 6, so they
    # diverge for the blank reason and say nothing about 65530. These three
    # ask the range question with no blank in the way, separating "the scan
    # stops early" from "the ceiling is unguarded". Fixing the blank rule
    # makes the big values reachable; without a range check `9 9 9 9 9` would
    # become a silently wrapped line number.
    ("num-max0",     ["65529 REMX"]),     # control: the ceiling, no blanks
    ("num-over0",    ["65530 REMX"]),     # one past it, no blanks
    ("num-huge0",    ["99999 REMX"]),     # past 65535: wraps, or refused?
    # Informational, non-gating: the line editor may expand TAB in the input
    # buffer, in which case this row measures the editor, not the scan.
    ("num-tab",      ["2" + TAB + "0 REMX"]),
    # The crispest separator: store line 20, then type `2 0` with no body.
    # Under S that deletes line 20 (program empty); under T it deletes line 2,
    # which does not exist, so line 20 survives. The rules differ in the
    # number of stored lines, which no adjacent behaviour can produce by
    # accident, so this is also the falsification witness (spec §6).
    ("num-only",     ["20 REMY", "2 0"]),
]

# --- the `lit` battery: the line-number scan, or the number scanner? ---
# If these read S-shaped the defect is not in the line-number scan and the
# spec is wrong about its subject; better to know before a fix.
LIT = [
    ("lit-ctl",      ["20 A=10"]),        # control
    ("lit-assign",   ["20 A=1 0"]),
    ("lit-print",    ["20 PRINT 1 0"]),
    # `20 A=1 0` crunches to the single literal 10 ($0F,$0A) on both
    # references, byte-identical to `20 A=10`. So blank transparency belongs
    # to the number scanner, not to the line-number scan. These rows measure
    # how far it reaches, since a fix aimed at one scanner and a fix aimed at
    # all of them are different slices.
    ("lit-add",      ["20 A=1 0+2 0"]),   # two literals in one expression
    ("lit-hex",      ["20 A=&H1 F"]),     # does a HEX literal skip blanks too?
    ("lit-float",    ["20 A=1 . 5"]),     # the decimal point
    ("lit-exp",      ["20 A=1E 2"]),      # the exponent
    # Gating controls: the two places a blank must survive. A fix that makes
    # blanks transparent must not reach inside a string literal or a REM tail.
    ("lit-str",      ['20 A$="1 0"']),
    ("lit-rem",      ["20 REM1 0"]),
    # Informational: MS-BASIC's blank handling may be a property of the
    # character fetch rather than of any one scanner, in which case `A B` is
    # the variable `AB`. If that reads S-shaped the mechanism is one thing,
    # not three; out of scope to act on here (spec §7).
    ("lit-varname",  ["20 A B=1"]),
]

# --- the `dec` battery: the denominator of the decimal-literal scanner ---
# docs/archive/spec-basic-decblank.md. The `lit` rows are a sample: they show the
# decimal scanner is blank-transparent between digits, dot and exponent, and
# that hex is not. They do not show where transparency stops on the other
# side, which decides the shape of the fix.
#
# Two rules:
#   rule L (lookahead) -- a blank run is transparent only when what follows it
#                         continues the number; a trailing run is not the number's
#                         and its blanks survive in the crunched bytes. This is the
#                         shape parse_lineno / bl_acc already have (look past the
#                         run, commit only when it ends in a digit).
#   rule G (greedy)    -- the scan fetches through blanks unconditionally (the
#                         MS-BASIC CHRGET shape), so a trailing run is consumed and
#                         disappears from the stored line.
#
# `dec-trail` / `dec-trail2` decide it, and no `lit` row can (each puts the
# blank between two things that belong to the number). The rest is
# denominator: every internal seam of a decimal literal (dot, exponent marker,
# exponent sign, type suffix), the radices `lit-hex` left unmeasured, and the
# classification boundary.
DEC = [
    ("dec-ctl",      ["20 A=1+2"]),        # control: no blank anywhere
    ("dec-hexctl",   ["20 A=&H12"]),       # control: pins the hex encoding, so
                                           # lit-hex's reading is attributable
    # The pair that sizes the fix: a blank run that does not end in a digit.
    ("dec-trail",    ["20 A=1 +2"]),       # L -> `<12> <F1><13>`; G -> `<12><F1><13>`
    ("dec-trail2",   ["20 A=1  +2"]),      # two of them: L keeps both, G eats both
    ("dec-run2",     ["20 A=1  0"]),       # is any run transparent between digits?
    # Internal seams. `lit-float` put blanks on both sides of the dot and
    # `lit-exp` one after the marker; neither says whether the seam is
    # crossable from the left, which is a different fetch in every candidate
    # implementation.
    ("dec-dotpre",   ["20 A=1 .5"]),       # blank before the '.'
    ("dec-dotpost",  ["20 A=1. 5"]),       # blank after the '.'
    ("dec-exppre",   ["20 A=1 E2"]),       # blank before the exponent marker
    ("dec-expsgn",   ["20 A=1E- 2"]),      # blank between the sign and the digits
    ("dec-expsgn2",  ["20 A=1E -2"]),      # blank between the marker and the sign
    ("dec-sfxh",     ["20 A=1 #"]),        # blank before a '#' type suffix
    ("dec-sfxp",     ["20 A=1 %"]),        # blank before a '%' type suffix
    # Classification boundary, reached through blanks: the joined value must
    # still decide int vs single. 32767 and 32768 differ by one and land on
    # different token types, so the pair reads the classification directly.
    ("dec-int5",     ["20 A=3 2 7 6 7"]),  # joined = 32767 -> integer token
    ("dec-int6",     ["20 A=3 2 7 6 8"]),  # joined = 32768 -> single, not integer
    ("dec-mix",      ["20 A=1 0E 2"]),     # both axes at once: 10E2 = 1000
    ("dec-neg",      ["20 A=- 1"]),        # the blank is after the unary minus,
                                           # i.e. before the scanner is entered
    # Other radices: `lit-hex` says &H does not skip; a rule stated from one
    # radix is a sample of three.
    ("dec-oct",      ["20 A=&O1 7"]),      # octal (zerobas has &O: tokenise.inc `tk_hex`)
    # Informational: zerobas' tk_hex knows &H and &O only. If the references
    # accept &B this row measures a missing radix, a neighbouring gap that
    # earns its own item.
    ("dec-bin",      ["20 A=&B1 1"]),
    # A DATA body is stored verbatim to the ':' on zerobas (tokenise.inc
    # tk_data_rest). If the reference crunches numbers inside DATA the blank
    # rule reaches there too; if not, this is a bounding control like
    # `lit-rem`.
    ("dec-data",     ["20 DATA 1 0"]),
    # --- false starts behind a blank ---
    # Rule L widened what counts as a continuation past a digit: the dot, the
    # exponent marker, its sign and a type suffix are all reachable across a
    # blank run. That is a one-character lookahead, and `E` is the one
    # continuation that can turn out not to be one: a malformed exponent (`1E`
    # with no digits) must roll back. The lookahead and the rollback are one
    # decision, and rolling the marker back without rolling the blanks back is
    # a byte-level divergence no earlier row can see. These rows put a false
    # start behind every seam.
    ("dec-expbad",   ["20 A=1 EX"]),      # 'E' reached across a blank, then no digit
    ("dec-expbadsg", ["20 A=1 E+X"]),     # marker AND sign, still no digit
    ("dec-expboth",  ["20 A=1 E 2"]),     # blanks on both sides of the marker
    ("dec-expblk",   ["20 A=1E 2 3"]),    # a blank inside the exponent's digits
    ("dec-dotx",     ["20 A=1 .X"]),      # dot across a blank, no fraction digit
    ("dec-sfxb",     ["20 A=1 !"]),       # the third type suffix
    # Informational: a trailing blank at end of line. The line editor may
    # strip it in the input buffer, in which case the row measures the editor,
    # not the scan (the same caveat as `num-tab`); `dec-eolctl` is the pair.
    ("dec-eol",      ["20 A=1 "]),
    # --- the same false starts with no blank in the way ---
    # `1 EX` stores a single 1 followed by `X`, with the blank and the marker
    # both gone. That is two claims, and only one is about blanks. zerobas'
    # tkf_try_exponent rolls a malformed exponent back and leaves the `E` for
    # the ordinary tokeniser (overflow/tkfloat.asm:~215; its header says this is
    # own design, not oracle-pinned). If the reference eats the marker with no
    # blank present too, that is a separate divergence under this one, and
    # attributing it to the blank rule would close an item on a measurement
    # that belongs to another defect.
    ("dec-expbad0",  ["20 A=1EX"]),       # control for dec-expbad: no blank
    ("dec-expbadsg0",["20 A=1E+X"]),      # control for dec-expbadsg: no blank
    ("dec-dotx0",    ["20 A=1.X"]),       # control for dec-dotx: no blank
    # `dec-eol` cannot be read without this row. A trailing blank is the one
    # payload the echo guard is blind to (echo_missing rstrips every screen
    # row), so "the blank is gone" could be the crunch, the line editor or the
    # injector. REM keeps its tail verbatim on both references, so a trailing
    # blank there must survive the crunch; if it does not, the blank never
    # reached the crunch and `dec-eol` measures the editor.
    #
    # Both trailing-blank rows are informational by construction: a payload
    # whose delivery cannot be verified may not gate, so it is reported and
    # earns its reading only as a pair.
    ("dec-eolctl",   ["20 REMX "]),
    # --- the entry to the literal scan, which is in the other ROM ---
    # Every row above enters `tk_float` on a digit. A literal may also begin
    # with the dot (`.5`), and that decision is taken in tk_loop's dispatch
    # (basic/tokenise.inc `tk_nondigit`), which looks exactly one character
    # past the '.' and demands a digit. A blank there is a cell no `tk_float`
    # fix can reach, so a slice that measured only the scanner would ship a
    # hole its own rule predicts.
    ("dec-dotlead0", ["20 A=.5"]),        # control: the '.'-led literal, no blank
    ("dec-dotlead",  ["20 A=. 5"]),       # a blank between the '.' and its digit
]

# --- the `exp` battery: a malformed exponent marker ---
# docs/archive/spec-basic-expbad.md. The `dec` denominator turned up rows whose
# divergence has nothing to do with blanks (`20 A=1EX` reads the same with or
# without one); this is their denominator.
#
# Two rules:
#   rule R (rollback) -- zerobas today. A marker not followed by digits is put back;
#                        `1EX` is the integer 1 followed by `EX`.
#   rule C (consume)  -- both references. The marker (and its sign) is eaten and its
#                        presence forces the literal off the integer path: `1EX` is
#                        a single 1.0 followed by `X`.
#
# The filed rows pin R vs C for `E` only, with a letter behind it. They cannot
# say:
#   * whether a malformed `D` forces double or collapses to single
#     (`dec-dmark`, `dec-dbad`);
#   * whether a malformed marker sets has_exp, which makes tk_float skip the
#     type-suffix scan (an oracle-pinned quirk: `1e10#` leaves the `#`,
#     overflow/tkfloat.asm header), so `1E#` would leave its `#`;
#   * the token type when the literal is int-eligible: every filed row has
#     D=1, where int vs single is decided by the marker alone, while `12345EX`
#     (D=5, <=32767) differs in type.
EXP = [
    ("dec-eok",      ["20 A=1E1X"]),      # control: a well-formed exponent, then a
                                           # letter.  R and C agree -> 10, then `X`
    ("dec-emark",    ["20 A=1E"]),        # the marker with nothing after it
    ("dec-esign",    ["20 A=1E+"]),       # marker AND sign, nothing after
    ("dec-ebadneg",  ["20 A=1E-X"]),      # the '-' sign arm (only '+' was filed)
    # The pair that decides whether precision survives a failed exponent
    ("dec-dmark",    ["20 A=1D"]),        # D at EOL: double, or single?
    ("dec-dbad",     ["20 A=1DX"]),       # D then a letter
    # The suffix consequence
    ("dec-ebadsfx",  ["20 A=1E#"]),       # '#' immediately behind the marker
    ("dec-ebadsfx2", ["20 A=1EX#"]),      # '#' behind the letter
    # The classification consequence, at a digit count where it is visible
    ("dec-ebig",     ["20 A=12345EX"]),   # D=5 and <=32767: R -> a two-byte int,
                                           # C -> a single.  Different token, not
                                           # just different trailing bytes
    ("dec-elow",     ["20 A=1ex"]),       # a LOWERCASE marker: is it a marker?
    # The other two scanners, as denominator: a rule stated from `A=` alone is
    # a sample of the sites that crunch a number.
    ("dec-eref",     ["20 GOTO 1EX"]),    # a line-number reference (branch_lineno,
                                           # a different accumulator entirely)
    ("dec-edata",    ["20 DATA 1EX"]),    # control: a DATA body is verbatim
    # --- where this rule meets the blank rule ---
    # These cells are created by the exponent fix itself. A literal scan's
    # cursor is one past the last character it consumed, so a blank run is
    # kept unless what follows it is consumed. Making the marker consumable
    # moves that boundary: in `1E X` the marker is consumed and the blank
    # behind it is not. Get the bookkeeping wrong and the blank disappears (or
    # the marker survives) with every filed row still green.
    ("dec-emarkblk", ["20 A=1E X"]),      # marker consumed, blank behind it kept?
    ("dec-emarkbl2", ["20 A=1E -X"]),     # blank, then a sign that is consumed
    ("dec-esignblk", ["20 A=1E- X"]),     # sign consumed, blank behind it kept?
    ("dec-dmarkblk", ["20 A=1D X"]),      # the same seam on the double marker
    ("dec-edot",     ["20 A=1.EX"]),      # has_dot AND a failed marker together
    ("dec-ebadpct",  ["20 A=1E%"]),       # '%' normally forces INT -- skipped?
]

# --- the `expk` battery: does a reserved word at the marker survive? ---
# The cell the `exp` battery could not see: every `exp` row put a non-reserved
# tail behind the marker, so "there is no failure case" was generalised over a
# sample with no counter-example. `EQV` and `ELSE` both begin with `E`:
#
#     PRINT 0 EQV 0     zerobas -> `0E` + variable `QV` + `0`   (three PRINT items)
#     IF 0 THEN A=1.5 ELSE PRINT 9    zerobas -> no $A1 at all, so neither arm runs
#
# Two rules:
#   rule B (blank) -- the blank run before the marker protects the word, so `1EQV`
#                     would lose its `E` on the references too.
#   rule W (word)  -- a reserved word starting at the marker wins over the
#                     exponent, blank or not. `1EQV` keeps `EQV`.
#
# The `0` rows (no blank) are the whole separation: B and W agree on every
# blank-bearing row. `expk-nonkw`/`expk-nonkwq` are the green controls: a
# non-reserved tail behind a blank must still have its marker eaten, or the
# rule is "a blank protects everything" and `dec-expboth` (`1 E 2` -> 100) is
# refuted.
EXPK = [
    # The pair that separates B from W, on the operator that broke logicops
    ("expk-eqv",     ["20 A=1 EQV 2"]),   # blank + reserved word
    ("expk-eqv0",    ["20 A=1EQV 2"]),    # no blank -- B says eaten, W says kept
    # The same seam on the word that broke float-acceptance. The clause is
    # `B=2`, not a bare `2`: a bare trailing number is stored by the
    # references as a line-number reference (`<0E><02><00>`, implicit GOTO)
    # and by zerobas as the integer constant `<13>` (the separately filed
    # `ref-else` divergence), so the row would diverge for two reasons at
    # once. An assignment clause reaches the same $A1 and carries no
    # line-number reference.
    ("expk-else",    ["20 A=1 ELSE B=2"]),  # ELSE crunches to COLON,$A1
    ("expk-else0",   ["20 A=1ELSE B=2"]),
    # The float-acceptance row's own bytes. If the $A1 is absent here,
    # `reg.C.if_skip_over_float` is not a tok_skip stride bug and its filed
    # name is the wrong subject.
    ("expk-ifelse",  ["20 IF 0 THEN A=1.5 ELSE B=2"]),
    # The same line with an integer literal. `1` reaches tkf_try_exponent
    # exactly as `1.5` does (the mechanism of `dec-ebig`), so this line loses
    # its $A1 too: the defect is not about floats, and the fix must make both
    # lines green.
    ("expk-ifelsei", ["20 IF 0 THEN A=1 ELSE B=2"]),
    # A third E-word, and a function token rather than a statement one
    ("expk-erl",     ["20 A=1 ERL"]),
    # Green controls: a non-reserved tail must still lose its marker (rule C
    # of the `exp` battery), blank or not. Without these, "a blank protects
    # the marker" would explain every red row above and be wrong.
    ("expk-nonkw",   ["20 A=1 EX"]),      # blank + non-reserved -> marker eaten
    # `EQ` is no keyword, yet both references keep its marker, which retired
    # the keyword-match reading and led to the `expw` alphabet walk. The row
    # now bounds the rule: the test is the letter, not the word.
    ("expk-nonkwq",  ["20 A=1 EQ"]),
    # The D marker has its own reserved words, and D carries precision
    # (dec-dmark)
    ("expk-dim",     ["20 A=1 DIM B"]),
    ("expk-dim0",    ["20 A=1DIM B"]),
    ("expk-nonkwd",  ["20 A=1 DX"]),      # control: D + non-reserved -> eaten,
                                          # and still a double
    # Lowercase: match_kw upcases, so W predicts the word is still seen
    ("expk-low",     ["20 A=1 eqv 2"]),
    # Control: a well-formed exponent with the word behind it. The word is not
    # at the marker, so B and W agree and it must survive under either rule.
    ("expk-okdig",   ["20 A=1E2 EQV 3"]),
]

# --- the `expw` battery: the whole second-letter alphabet ---
# Sampling gave two different wrong rules. `EQV`/`ELSE` keep their marker
# while `ERL`/`EX` lose it, so it is not "a reserved word wins"; `EQ` keeps it
# too and is no word at all, so it is not that either. Neither candidate rule
# survives all the rows.
#
# This battery walks the contiguous second-letter space (`20 A=1 E<c>` and `20
# A=1 D<c>` for all 26) so the boundary is read off a complete space.
#
# The readout is the literal's own token:
#   <12>              the marker was not consumed: still the integer 1
#   <1D>A<10><00><00> consumed as an E marker: forced to single
#   <1F>A<10>x6       consumed as a D marker: forced to double (precision kept)
EXPW = ([(f"expw-e{c.lower()}", [f"20 A=1 E{c}"]) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
        + [(f"expw-d{c.lower()}", [f"20 A=1 D{c}"]) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"])

# --- the `expb` battery: where the two-letter lookahead's boundaries are ---
# The walk answered the rule: the `E` marker survives iff the next character
# is `L` or `Q`, and the `D` marker never survives (26/26 eaten). `ELSE` and
# `EQV` are the only reserved words starting with `E` that can legally follow
# a numeric constant, and no `D` word can. But it is measurably a letter test,
# not a keyword match: `1 EQ` and `1 EL` keep the marker and are no words,
# while `1 ERL`, which is one, loses it.
#
# The fix has to put the test somewhere, and the blank run decides where.
# `tkf_fetch` walks blanks transparently, and committing at the wrong point
# silently eats a blank while every filed row stays green. Nothing yet says
# whether the `L`/`Q` is reachable across a blank or only immediately behind
# the marker; these rows are the difference between two implementations that
# pass every row above.
EXPB = [
    ("expb-elblk",   ["20 A=1 E L"]),     # blank between marker and the letter
    ("expb-eqblk",   ["20 A=1 E Q"]),     # the same on the other protected letter
    ("expb-elsign",  ["20 A=1 E+L"]),     # a sign is consumed -- does L still protect
                                          # behind it, or is the test only at the
                                          # character right after the marker?
    ("expb-elnoblk", ["20 A=1EL"]),       # no blank anywhere: protected (expk-eqv0's
                                          # shape, on the other letter)
    ("expb-ellow",   ["20 A=1 el"]),      # lowercase second letter, no keyword behind
    ("expb-elq3",    ["20 A=1 ELQ"]),     # an arbitrary third letter: the rule is the
                                          # two-letter prefix, so this must be kept
    ("expb-eldig",   ["20 A=1E2L"]),      # control: a well-formed exponent eats E2,
                                          # so the L is not at a marker at all
    ("expb-eldot",   ["20 A=.5EL"]),      # a dot-leading literal reaches the same scan
    ("expb-elpct",   ["20 A=1EL%"]),      # marker not consumed -> has_exp clear -> the
                                          # suffix scan is not skipped (dec-ebadsfx's
                                          # quirk inverted).  The `%` must apply.
    ("expb-dlblk",   ["20 A=1 D L"]),     # control: D has no protected letter, so the
                                          # blank seam cannot change its answer
]

# --- the `nam` battery: does a blank break a variable name? ---
# Filed as "`&B` is not a radix on MSX1 and zerobas half-crunches it anyway"
# (`dec-bin`, §1 of the characterization):
#
#     20 A=&B1 1   ref -> A<EF>&B1 1     verbatim
#                  zb  -> A<EF>&B1 <12>  the trailing 1 crunched
#
# The `&` is almost certainly not the subject. zerobas and both references
# agree about `&`: tk_hex (basic/tokenise.inc `tk_print_q`) knows `&H`/`&O`,
# and for `&B` or a bare `&` it does `dec hl` / `jp tk_copy` and copies the
# `&` verbatim (an oracle-pinned own-design descope; `a=&b1010` -> `&B1010`
# ASCII on the VG-8020). The divergence is one byte right, in `B1 1`, where
# `B1` is an ordinary variable name.
#
# Two rules:
#   rule K (kill)    -- zerobas today. tk_loop reloads TKNAME into B and zeroes it at
#                       the top of every character; a blank reaches tk_copy, which
#                       never sets it again, so the in-a-name flag dies at every
#                       space and the next digit starts a numeric constant.
#   rule P (persist) -- a blank is copied but changes no state, so the digit behind
#                       it still continues the name: `B1 1` is the identifier `B11`
#                       stored verbatim.
#
# `dec-oct` already argues for P: `20 A=&O1 7` reads `A<EF><0B><01><00> <18>`
# on both references; the octal token is not a name, so the 7 is crunched as
# zerobas does. Same shape as `dec-bin`, opposite reading; the only difference
# is whether a name preceded the blank. So the battery first asks the filed
# shape with no `&` (`nam-digblk`); if that diverges the `&` is a red herring
# and the item is a general tokeniser rule. The `&` axis stays as denominator.
#
# The must-not-move cells are in the `lit`/`dec` batteries, so a knife or gate
# on this battery must carry them: `lit-assign` (`20 A=1 0` is the single
# literal 10) and `lit-varname` (`20 A B=1` keeps its blank and still crunches
# the 1). Scope with ONLY=nam,lit.
NAM = [
    ("nam-ctl",      ["20 A=B11"]),        # control: a name with digits, no blank
    ("nam-eqnum",    ["20 A= 1"]),         # control: a blank alone makes no name
                                           # state -- the digit still crunches
    # The row that decides whose defect this is: the filed shape, no '&'.
    ("nam-digblk",   ["20 A=B1 1"]),       # K -> `B1 <12>`; P -> `B1 1` verbatim
    # And the row that says what sets the state. If only nam-digblk diverges,
    # a digit in a name sets the flag; if this one diverges too, a letter sets
    # it and the rule is the whole identifier scan.
    ("nam-letblk",   ["20 A=B 1"]),
    ("nam-two",      ["20 A=AB 1"]),       # a two-letter name, not a one-char one
    ("nam-run",      ["20 A=B1  1"]),      # is any run of blanks transparent?
    ("nam-more",     ["20 A=B 1 0"]),      # two digits across two blanks: does the
                                           # whole run continue the name, or does
                                           # the flag survive exactly one hop?
    ("nam-op",       ["20 A=B 1+2"]),      # an operator must still break the name:
                                           # the 2 crunches under both rules
    # `$` is a type suffix, and whether it belongs to the name decides whether
    # this row follows nam-digblk or nam-eqnum. It separates "the in-a-name
    # flag persists" from the cruder "everything after a letter is verbatim".
    ("nam-sfx",      ["20 A=B$ 1"]),
    ("nam-lval",     ["20 B1 1=5"]),       # the same shape in an LVALUE position
    ("nam-print",    ["20 PRINT B1 1"]),   # after a KEYWORD token, not after '='
    ("nam-dot",      ["20 A=B .5"]),       # the '.'-led literal (tokenise.inc `tk_loop`,
                                           # a one-char lookahead in the other
                                           # file) reached across a name's blank
    # --- the `&` axis: the denominator of the filed row ---
    ("nam-amp0",     ["20 A=&B11"]),       # control: the filed shape with no blank
    # If `&` sets state of its own, this row says so: a digit directly behind
    # the '&', with no name in between. P -> crunched (the '&' is inert);
    # anything else means a second rule is hiding under the filed one.
    ("nam-amp1",     ["20 A=&1"]),
    ("nam-ampe",     ["20 A=&"]),          # a bare '&' at end of line
    ("nam-ampz",     ["20 A=&Z1 1"]),      # an unknown radix letter: `Z1` is a name
    ("nam-ampl",     ["20 A=&b1 1"]),      # lowercase, the case the filed oracle
                                           # `a=&b1010` was actually typed in
    # --- which defect each row belongs to ---
    # Every row but two came back P, and both make a claim about something
    # other than blanks:
    #
    #   nam-dot  `20 A=B .5`   -> `B .5`     the `.5` is not a float
    #   nam-sfx  `20 A=B$ 1`   -> `B$ <12>`  the digit is crunched
    #
    # Read through the blank rule alone, the first says "a blank stops a
    # literal from starting" and the second "a blank breaks a name after all".
    # Both readings are available only because nothing pins what those rows do
    # with no blank. MS-BASIC allows `.` inside an identifier (`MY.VAR`), in
    # which case `B .5` is the variable `B.5` and the row is about the
    # identifier charset; and `$` is a type suffix, which ends an identifier
    # wherever it appears. Attributing either to this defect without its
    # control would close an item on a measurement that belongs to another.
    ("nam-dot0",     ["20 A=B.5"]),        # control for nam-dot: no blank. If this
                                           # reads `B.5` verbatim then '.' is an
                                           # identifier character and nam-dot is a
                                           # separate defect to be filed, not fixed
    ("nam-sfx0",     ["20 A=B$1"]),        # control for nam-sfx: no blank
    ("nam-sfxp",     ["20 A=B% 1"]),       # a rule stated from `$` is a sample of
                                           # four suffixes; `%` is the second
    # A keyword match runs at every position (tokenise.inc `tk_nondigit`) and
    # leaves the in-a-name flag clear, so under P the flag survives the blank
    # and is then killed by the keyword. Nothing says the reference agrees,
    # and a fix that makes blanks transparent inherits whatever this row says.
    ("nam-kw",       ["20 A=B AND 1"]),
    # A cell the fix itself creates. Under P the in-a-name flag is live when
    # the character behind the blank arrives, and three constructs are entered
    # without consulting it: a keyword (nam-kw), a '.'-led literal (nam-dot)
    # and the `&H` radix scan. This is the third, and says the flag did not
    # leak into tk_hex.
    ("nam-amph",     ["20 A=B &H1"]),
    # --- plain punctuation ---
    # Every row above reaches tk_copy through a blank, an operator or a type
    # suffix; none puts ordinary punctuation between a name and a digit, and
    # tk_copy is the fallthrough target of the `is_letter` test, the busiest
    # exit in the loop. A knife found the hole: parking tk_blank immediately
    # before tk_copy put every punctuation character through a store of a
    # register `match_kw` had clobbered, and all 31 rows stayed green on
    # whatever value it left (spec §5, K2). These rows say so directly.
    ("nam-paren",    ["20 A=B(1)"]),       # a subscript: '(' must break the name
    ("nam-parenblk", ["20 A=B( 1)"]),      # '(' THEN a blank: the '(' clears, the
                                           # blank preserves the CLEARED state
]

# --- the `dot` battery: is '.' an identifier character? ---
# The denominator of the defect the `nam` battery filed. `nam-dot0` (`20
# A=B.5`, no blank) diverges on both references, so the claim is not about
# blanks, and `nam-dot`/`nam-dot0` alone are a sample of two.
#
# Two rules:
#   rule F (float lead) -- a '.' is examined for a following digit at every position,
#                          and a digit makes it lead a numeric constant. zerobas
#                          today (basic/tokenise.inc `tk_nondigit`).
#   rule N (name char)  -- a '.' behind a live name state continues the identifier;
#                          with no live name state it leads a literal as today
#                          (`MY.VAR` is one name; `.5` at expression start is 0.5).
#
# The bounding rows are the point. A fix reading "'.' is an identifier
# character" without consulting the name state is a different rule from N and
# moves `dot-sfx`, `dot-paren` and `dot-kw`, three cells that agree on all
# sides today.
#
# ONLY=dot also selects `nam-dot`/`nam-dot0` and the `dec-dot*` cohort
# (`dec-dotlead0`, `dec-dotlead`, `dec-dotpre`, `dec-dotpost`, `dec-dotx`,
# `dec-dotx0`): the must-not-move cells of a '.'-led literal, wanted in the
# same run by a knife on this rule.
DOT = [
    # --- the rows where F and N predict different bytes ---------------------
    ("dot-two",      ["20 A=B..5"]),       # F -> `B.` + a float; N -> `B..5`
    ("dot-dig",      ["20 A=B1.5"]),       # the name state set by a digit carries
                                           # the dot too, or only a letter's does
    ("dot-many",     ["20 A=B.C.D"]),      # more than one dot in one identifier
    ("dot-blk2",     ["20 A=B . 5"]),      # a blank on both sides of the dot: is
                                           # it the same rule across a transparent blank?
    ("dot-lval",     ["20 B.5=7"]),        # LVALUE position, not just after '='
    ("dot-print",    ["20 PRINT B.5"]),    # after a KEYWORD token
    ("dot-op",       ["20 A=B.5+1"]),      # an operator must still break the name
    # --- bounding: where the name state is dead and the dot must still lead
    # ---
    # These agree on all three sides today. They separate rule N from "a '.'
    # is an identifier char wherever it appears", and a fix that moves any of
    # them implements the wrong rule. Same shape as
    # `nam-paren`/`nam-parenblk`, which a knife had to find.
    ("dot-sfx",      ["20 A=B$.5"]),       # a type suffix ENDS the identifier
    ("dot-paren",    ["20 A=B(.5)"]),      # '(' clears the state
    ("dot-kw",       ["20 A=B AND .5"]),   # a keyword clears the state
    ("dot-goto",     ["20 GOTO 1.5"]),     # a line-number reference: branch_lineno
                                           # is different code 
    # --- controls: F and N predict the same bytes ---
    ("dot-ctl",      ["20 A=B."]),         # control: a dot with no digit behind it
    ("dot-let",      ["20 A=B.C"]),        # control: a dot then a letter
    ("dot-start",    ["20 A=.B"]),         # control: dot at expression start, no
                                           # digit -- the `.5` cells' own control
    ("dot-str",      ['20 A$="B.5"']),     # control: inside a string literal
    ("dot-rem",      ["20 REM B.5"]),      # control: a REM tail is verbatim
    ("dot-data",     ["20 DATA B.5"]),     # control: a DATA body is verbatim
    # The stored bytes cannot answer this one. Under F and N alike the '.' is
    # copied and the `A` starts a name, so both predict `.A<EF><12>`. Whether
    # a name may begin with a '.' is a question only the `dotd-lead` say row
    # can reach.
    ("dot-lead",     ["20 .A=1"]),
    # --- cells the dot fix makes reachable ---
    # Once a '.' no longer needs a digit behind it (spec R-D2), the literal
    # scanner is entered on shapes nothing has asked about: a '.' with nothing
    # after it, and a '.' followed by an exponent marker. The earlier rows
    # measured a '.' followed by a letter and by an assignment, a sample of
    # the entry and not its surface. A rule may not be shipped one row wider
    # than its denominator.
    ("dot-eol",      ["20 A=."]),          # a bare '.' with nothing behind it
    ("dot-exp",      ["20 A=.E5"]),        # '.' straight into an exponent marker
]

# --- the `dir` battery: direct mode, which has no stored line to read ---
# Say-mode only. Direct mode is an execution mode this project has repeatedly
# found uncovered while the verbs above it read as fully covered
# (docs/spec-basic-direct-mode-control-flow.md). A line typed with no line
# number is crunched by the same tokeniser and executed immediately, so it has
# no entry in TXTTAB and the memory readout cannot see it.
#
# Under rule T `PRINT 1 0` prints two numbers; under S it prints one.
# MSX-BASIC pads a non-negative number with a leading and a trailing blank, so
# the two readings are ` 1  0` and ` 10`: different lengths, not just
# different spacing.
DIRB = [
    # The brackets are load-bearing. Every SAY_ONLY row is read by
    # `result_span_after_echo`, which returns the text between the last '['
    # and its ']' (omsx_repl.py `result_span`), so a payload that prints no
    # brackets reads `<none>` on every side, compares equal and reports
    # `agrees`. A sentinel that also means "no reading" is not a measurement.
    # `PRINT 1 0` still asks the original question (under K two numbers, ` 1
    # 0`; under S one, ` 10`), now readably.
    ("dir-print",    ['PRINT"[";1 0;"]"']),
    # The stored bytes do not say what the line means, and the `nam` battery's
    # claim is that `B1 1` is the identifier `B11`. This asks the machine:
    # assign through the blank, read back through the joined name. Under P the
    # two are the same variable and this reads 7; under K the assignment is a
    # syntax error and `B11` reads back 0.
    ("dir-name",     ["B1 1=7", 'PRINT"[";B11;"]"']),
]

# --- the `dotd` battery: what a dotted name means, not what it stores ---
# Say-mode only. `dot-lval` shows only that `B.5` was stored as name bytes;
# whether the executor resolves them to one variable decides whether the
# run-time name scan (basic/vars.asm is_ident_cont / var_name_key) has to
# change.
#
# The answer inverts the byte battery's reading. `B.5=7` then
# `PRINT"[";B.5;"]"` reads `<none>` on both references, which compares equal.
# The screen shows why:
#
#     B.5=7               ->  Syntax error
#     PRINT"[";B.5;"]"    ->  `[ 0` then Syntax error   (no ']', hence no span)
#
# The reference crunches `B.5` as verbatim name bytes and refuses it at
# execute time: the run-time scanner stops at the '.', PRINT emits B's value
# (0) and chokes on the leftover `.5`. '.' is an identifier character to the
# tokeniser and not to the executor, an MSX1 asymmetry and the reason
# `basic/vars.asm` must not be touched (spec §4). Whether `B.9` is the same
# variable as `B.5` has no referent, since neither resolves; `dotd-ctl` takes
# that slot because ERR=2 means nothing without a row saying what ERR reads
# when the same shape carries no dot.
#
# Every payload prints brackets and asks ERR on the next line: a payload whose
# statement aborts never reaches its own ']', so `<none>` on every side would
# compare equal (docs/archive/nameblank-msx1-characterization.md §4.1).
DOTD = [
    ("dotd-var",     ["B.5=7", 'PRINT"[";ERR;"]"']),   # LVALUE: does it abort?
    ("dotd-ctl",     ["B5=7", 'PRINT"[";ERR;"]"']),    # control: same shape, no
                                                       # dot -- ERR must read 0
    ("dotd-rd",      ["A=B.5", 'PRINT"[";ERR;"]"']),   # RVALUE, not just lvalue
    ("dotd-b5",      ["B.5=7", 'PRINT"[";B5;"]"']),    # nothing was assigned to B5
    ("dotd-lead",    [".A=1", 'PRINT"[";.A;"]"']),     # may a name begin with '.'?
                                                       # (`.` is the number 0, so
                                                       # this prints two items)
]

# --- the `body` battery: where the body starts ---
# The body offset is part of the stored bytes a faithful implementation has to
# reproduce, and the first run gave three readings no single rule fits:
#
#     `20 REMX`  -> body `<8F>X`     -- the blank is gone
#     `0 REMX`   -> body ` <8F>X`    -- the blank survives
#     `2 X=1`    -> body `X<EF><12>` -- gone again, with one digit
#
# Neither "digit count" nor "one blank is eaten" explains it alone. This
# battery separates the candidate variables (digits, blanks, and whether the
# value 0 or the REM body is special) by moving exactly one at a time.
BODY = [
    ("body-d1",      ["1 REMX"]),         # 1 digit, 1 blank, non-zero
    ("body-d1b2",    ["1  REMX"]),        # 1 digit, 2 blanks
    ("body-d2",      ["12 REMX"]),        # 2 digits
    ("body-d3",      ["123 REMX"]),       # 3 digits
    ("body-d4",      ["1234 REMX"]),      # 4 digits
    ("body-z1",      ["0 REMX"]),         # the anomalous row, repeated here
    ("body-z2",      ["0  REMX"]),        # value 0, 2 blanks
    ("body-z0",      ["00 REMX"]),        # value 0 written with 2 digits
    ("body-zl",      ["01 REMX"]),        # a leading zero: value 1, 2 digits
    # `00 REMX` vs `01 REMX` says the discriminator is the value, not the
    # leading digit, but both reach it with the digits adjacent. This row
    # reaches value 0 through a blank, the one way left for the rule to be
    # about the digit run rather than the value.
    ("body-z00",     ["0 0 REMX"]),       # value 0, two digits, split by a blank
    ("body-x1",      ["1 X=1"]),          # 1 digit, non-REM body
    ("body-x2",      ["12 X=1"]),         # 2 digits, non-REM body
    ("body-x3",      ["123 X=1"]),        # 3 digits, non-REM body
    ("body-zx",      ["0 X=1"]),          # value 0, non-REM body
]

# --- the `ref` battery: a line-number reference inside a statement ---
# tokenise.inc `branch_lineno` is different code from parse_lineno, so its
# blank behaviour is measured, not assumed.
#
# The readout shows both halves at once: the crunched value appears as
# $0E,<lo>,<hi> and a blank that was copied rather than skipped appears as a
# $20 byte. bl_yes copies blanks before the number verbatim, so `ref-sp` pins
# that separately from the blank inside the number.
REF = [
    ("ref-ctl",      ["20 GOTO 10"]),         # control: $0E,0A,00
    ("ref-sp",       ["20 GOTO   10"]),       # control: leading blanks verbatim
    ("ref-goto",     ["20 GOTO 1 0"]),
    ("ref-gosub",    ["20 GOSUB 1 0"]),
    ("ref-then",     ["20 IF A THEN 1 0"]),
    ("ref-restore",  ["20 RESTORE 1 0"]),
    ("ref-run",      ["20 RUN 1 0"]),
    ("ref-resume",   ["20 RESUME 1 0"]),
    ("ref-onlist",   ["20 ON A GOTO 1 0,2 0"]),
    ("ref-oncomma",  ["20 ON A GOTO 1 0 , 2 0"]),
    # Measured, not fixed (spec §7). zerobas emits $0E only for
    # GOTO/GOSUB/THEN/RESTORE/RUN/RESUME; LIST/DELETE/AUTO/RENUM are not in
    # bl_yes, so their arguments crunch as ordinary numeric literals. A
    # divergence here is a missing feature next to this defect and earns its
    # own item with these bytes attached. They are measured anyway: leaving
    # them out would sample the reference path rather than cover it.
    ("ref-list",     ["20 LIST 1 0"]),
    ("ref-delete",   ["20 DELETE 1 0"]),
    ("ref-auto",     ["20 AUTO 1 0"]),
    ("ref-renum",    ["20 RENUM 1 0"]),
    # ELSE <line> is a known, documented gap (tokenise.inc `mk_none`).
    # Informational.
    ("ref-else",     ["20 IF A THEN 1 0 ELSE 2 0"]),
]

# --- the `lnl` battery: how far does a line-number list run? ---
# The denominator of the defect the `dot` battery filed. `dot-goto` (`20 GOTO
# 1.5`) is one row, a sample:
#
#     20 GOTO 1.5   ref -> <89> <0E><01><00>.<0E><05><00>
#                   zb  -> <89> <0E><01><00><1D>@P<00><00>
#
# The reference crunches `1` to $0E,0001, copies the '.' verbatim and crunches
# `5` as a second $0E. Three rules:
#   rule E (end)  -- the list ends at the first character that is not a digit and
#                    not a ','. zerobas today (tokenise.inc bl_num).
#   rule D (dot)  -- '.' joins ',' as a separator that does not end the list.
#   rule A (any)  -- after a branch keyword the crunch stays in line-number mode:
#                    every digit run becomes $0E,<v> and every other character is
#                    copied verbatim until some terminator (EOL? ':'? a quote? a
#                    keyword? unmeasured, so the rows ask).
#
# D and A predict the same bytes for `dot-goto`, so the filed row cannot tell
# them apart. The `lnl-plus`/`lnl-semi`/`lnl-alpha` group can, and the
# `lnl-colon` group says where the mode stops. ONLY=lnl also selects the
# `lnld` say rows (what the bytes mean); use ONLY=lnl,ref,dot to pull in the
# must-not-move cells of both neighbours.
LNL = [
    # --- is it the '.', or any non-digit? ---
    # Under D exactly one of these (the dot, measured as `dot-goto`) grows a
    # second $0E and all of these stay single; under A every one of them does.
    ("lnl-plus",     ["20 GOTO 1+5"]),      # an arithmetic operator
    ("lnl-minus",    ["20 GOTO 1-5"]),      # ...and the other sign
    ("lnl-star",     ["20 GOTO 1*5"]),
    ("lnl-semi",     ["20 GOTO 1;5"]),      # pure punctuation, no operator meaning
    ("lnl-hash",     ["20 GOTO 1#5"]),      # a type suffix character
    ("lnl-alpha",    ["20 GOTO 1X5"]),      # a letter: starts a name in tk_loop
    ("lnl-paren",    ["20 GOTO 1(5)"]),
    ("lnl-quote",    ['20 GOTO 1"5"']),     # a string literal: tk_string is
                                            # tk_loop's, not branch_lineno's
    # --- how far does the mode run, and what ends it? ---
    ("lnl-three",    ["20 GOTO 1.5.7"]),    # three $0E's, or does it stop at two?
    ("lnl-colon",    ["20 GOTO 1.5:A=7"]),  # does the mode survive a statement
                                            # separator -- is the 7 crunched too?
    ("lnl-colctl",   ["20 GOTO 1:A=7"]),    # control for it: same shape, no dot,
                                            # so the mode was never extended
    # --- blanks around the separator ---
    # bl_yes copies blanks verbatim before a slot, and a blank inside the
    # number is transparent. Whether the copied '.' sits inside that machinery
    # or beside it is a different question from whether it separates.
    ("lnl-blkl",     ["20 GOTO 1 .5"]),     # blank before the dot
    ("lnl-blkr",     ["20 GOTO 1. 5"]),     # blank after the dot
    ("lnl-blk2",     ["20 GOTO 1 . 5"]),    # both
    # --- the dot with no number in front of it ---
    ("lnl-lead",     ["20 GOTO .5"]),       # is there a first $0E at all?
    ("lnl-bare",     ["20 GOTO ."]),        # a dot and nothing else
    # --- does it reach the other branch keywords, or only GOTO? ---
    # The `ref` battery has a `1 0` row for each of the six; these mirror them
    # with a '.'. A rule that holds for GOTO alone is a different rule.
    ("lnl-gosub",    ["20 GOSUB 1.5"]),
    ("lnl-then",     ["20 IF A THEN 1.5"]),
    ("lnl-restore",  ["20 RESTORE 1.5"]),
    ("lnl-run",      ["20 RUN 1.5"]),
    ("lnl-resume",   ["20 RESUME 1.5"]),
    # --- interaction with the real comma list ---
    ("lnl-on1",      ["20 ON A GOTO 1.5,2"]),   # dot in the first slot
    ("lnl-on2",      ["20 ON A GOTO 1,2.5"]),   # dot in a later slot
    # --- what else clears the mode? ---
    # Rule D is refuted outright. `1+5` crunches to $0E,1 <F1> $0E,5 and `1;5`
    # to $0E,1 ; $0E,5, so the '.' is not special: rule A holds and the mode
    # runs to the end of the statement (`lnl-colon`: after the ':' the 7 is an
    # ordinary $18). That makes "what turns it off" the remaining question,
    # and only ':' has been answered.
    #
    # `lnl-thenpr` is the row that matters most in this probe. If a statement
    # keyword does not clear the mode, `IF A THEN PRINT 5` crunches its 5 as a
    # line number and every such program breaks. zerobas cannot regress there
    # today because it has no mode at all; an implementation of rule A can,
    # and this cell would say so.
    ("lnl-thenpr",   ["20 IF A THEN PRINT 5"]),  # a statement keyword
    ("lnl-kw",       ["20 GOTO 1 AND 5"]),       # an operator keyword
    ("lnl-fnkw",     ["20 GOTO 1+ABS(5)"]),      # a function keyword
    ("lnl-name",     ["20 GOTO X,5"]),           # a NAME -- `lnl-alpha` showed a
                                                 # name eats a following digit, so
                                                 # the ',' is what makes this ask
                                                 # whether the mode itself survived
    ("lnl-qtail",    ['20 GOTO 1"A"5']),         # a STRING literal
    ("lnl-hex",      ["20 GOTO &H10"]),          # a radix prefix, not a digit run
    # --- where is the boundary? ---
    # The tokens split, and `lnl-colon` is confounded. `+` `-` `*` do not
    # clear the mode but `AND`, `ABS` and `PRINT` do, so it is not "a token
    # clears it" and not a value threshold either ($F1..$F3 keep it, $F6 AND
    # drops it, and $91 PRINT is below all of them and drops it). And
    # `lnl-colon` cannot say whether ':' clears the mode, because the
    # statement after it begins `A=7` and `lnl-name` shows a name clears it on
    # its own. A payload with two candidate causes measures neither.
    ("lnl-colsep",   ["20 GOTO 1:5"]),      # ':' then a digit -- no name in the way
    ("lnl-namemid",  ["20 GOTO 1,X,5"]),    # a name MID-LIST, not at the start
    # The symbol/word split, pinned across the operator range rather than
    # sampled: $EE..$FC are contiguous tokens and the earlier rows read only
    # $F1/$F2/$F3 (keep) and $F6 (drop).
    ("lnl-slash",    ["20 GOTO 1/5"]),      # $F4
    ("lnl-pow",      ["20 GOTO 1^5"]),      # $F5
    ("lnl-or",       ["20 GOTO 1 OR 5"]),   # $F7 -- a word, like AND
    ("lnl-mod",      ["20 GOTO 1 MOD 5"]),  # $FB -- a word, above the symbols
    ("lnl-idiv",     ["20 GOTO 1\\5"]),     # $FC -- a symbol, above the words
    ("lnl-eq",       ["20 GOTO 1=5"]),      # $EF
    ("lnl-lt",       ["20 GOTO 1<5"]),      # $F0
    ("lnl-gt",       ["20 GOTO 1>5"]),      # $EE
    # --- the abbreviations, which do not go through the word path ---
    # The earlier rows say the discriminator is alphabetic vs symbolic, and
    # zerobas' tokeniser splits exactly there: word keywords go through
    # match_kw, symbolic operators through the tk_op_* arms. `?` and `_` break
    # that alignment: they are symbols that expand to word tokens ($91 PRINT,
    # and CALL) without entering match_kw. If the reference clears on them, an
    # implementation hung off match_kw is wrong on a shape as ordinary as `IF
    # A THEN ?5`.
    ("lnl-quest",    ["20 IF A THEN ?5"]),        # '?' -> PRINT ($91)
    ("lnl-under",    ["20 IF A THEN _X 5"]),      # '_' -> CALL
    ("lnl-call",     ["20 IF A THEN CALL X 5"]),  # ...and the spelled-out CALL,
                                                  # which BYPASSES branch_lineno
                                                  # (tokenise.inc tk_call_name)
    # `lnl-under` and `lnl-call` are both confounded and are kept anyway. Both
    # read `_X 5` / <CA> X 5: the trailing 5 is stored as verbatim ASCII,
    # because the CALL device-name scan reached across the blank and took it
    # before any numeric path could see it. They measure the name scan, not
    # the mode. That verbatim `5` is itself a reading, and the zb column
    # decides whether it is a new item. `+` is the way past: a symbolic
    # operator leaves the mode armed, so a $0E here means CALL did not clear
    # it and a <16> means it did.
    ("lnl-callp",    ["20 IF A THEN CALL X+5"]),
    # `lnl-callp` was eaten too: the reference stores `<CA> X5`, dropping the
    # '+' entirely and keeping the 5 as verbatim ASCII, so the device-name
    # scan reached the digit first again. The way past is a different
    # terminator: '(' ends an extended statement's name (`_NAME(args)`), and a
    # '(' on its own leaves the mode armed (`lnl-paren`). So a $0E here means
    # CALL did not clear the mode and a <16> means it did, with no name scan
    # in the way.
    ("lnl-callpar",  ["20 IF A THEN CALL X(5)"]),
    ("lnl-underpar", ["20 IF A THEN _X(5)"]),
    ("lnl-apos",     ["20 GOTO 1'5"]),            # "'" -> REM: swallows the rest
    # The trap-parser shapes. `ON KEY GOSUB` and `ON STRIG GOSUB` walk the
    # crunched list looking for $0E, and bl_num's own comment records that
    # when this path emitted the wrong number of them the parsers ran off the
    # end of their list and the executor landed on a bare literal (`syntax
    # error in 10`). Any change to how many $0E bytes a list carries must
    # answer to these two rows.
    ("lnl-empty",    ["20 ON KEY GOSUB 100,,600"]),
    ("lnl-empty2",   ["20 ON STRIG GOSUB ,300"]),
    # --- controls: E, D and A predict the same bytes ---
    ("lnl-ctl",      ["20 GOTO 15"]),       # control: the same digits, no dot
    ("lnl-nokw",     ["20 A=1.5"]),         # control: no branch keyword, so `1.5`
                                            # is an ordinary single-precision
                                            # literal. must not move: it is the
                                            # cell that says the rule is scoped to
                                            # branch_lineno and not to the number
                                            # scanner every other battery pins.
]

# --- the `cnm` battery: how far does the `CALL` device-name scan reach? ---
# The denominator of the defect the `lnl` battery filed. Three `lnl` rows
# found it by being eaten:
#
#     20 IF A THEN _X 5      ref -> _X 5      zb -> _X <16>
#     20 IF A THEN CALL X 5  ref -> <CA> X 5  zb -> <CA> X <16>
#     20 IF A THEN CALL X+5  ref -> <CA> X5   zb -> <CA> X<F1><16>
#
# Three rows are a sample, not the surface. These rows drop the `IF A THEN`:
# that carried a line-number-mode question (answered by lnl-callpar /
# lnl-underpar), and keeping it would put a second candidate cause in every
# payload. At statement level the discriminator is crisp: a `5` the scan ate
# reads as ASCII `5`, a `5` it let go reads as the integer <16>. `cnm-thenctl`
# says the two contexts are the same scan.
#
# Four named rules:
#   rule N (name)      -- copy identifier chars (letter/digit, upcased), stop at the
#                         first other character, which is tokenised normally.
#                         zerobas today (tk_call_name/tcn_name; is_ident_cont is
#                         letter-or-digit, so not even '.' continues).
#   rule S (skip)      -- copy identifier chars and blanks, drop every other
#                         character, run on to a terminator. Fits both filed rows.
#   rule P (plus-only) -- rule N, except '+' is swallowed. Also fits both filed
#                         rows; predicts `CALL X-5` -> `<CA> X<F2><16>` where S
#                         predicts `<CA> X5`.
#   rule V (verbatim)  -- copy everything to a terminator. Refuted by `lnl-callp`
#                         (the '+' is not in the stored line at all).
#
# S and P predict the same bytes for every row that found the defect, which is
# why there is a walk (docs/archive/lnlist-msx1-characterization.md §1).
#
# Must-not-move: `cnm-format` is shipped. `call format` -> `CA 20 46 4F 52 4D
# 41 54`: the extended name is not keyword-crunched, so FORMAT does not become
# FOR+MAT. Any widening of this scan has to answer to that cell and to
# `diskbasic-acceptance`, which runs it.
CNM = [
    # --- controls: N, S and P predict the same bytes ---
    ("cnm-ctl",      ["20 CALL X"]),        # name runs to EOL
    ("cnm-par",      ["20 CALL X(5)"]),     # '(' ends an extended name on every
                                            # rule (this is `lnl-callpar` with
                                            # the line-number mode taken out)
    ("cnm-thenctl",  ["20 IF A THEN CALL X"]),  # same scan after THEN?
    ("cnm-noblk",    ["20 CALLX5"]),        # no blank at all: match_kw still
                                            # takes CALL, then the name is `X5`
    ("cnm-format",   ["20 CALL FORMAT"]),   # the shipped oracle. must not move.
    # --- the walk: `20 CALL X<c>5`, one character at a time ---
    # Under N every one of these stores `<CA> X` + the ordinary tokenisation
    # of `<c>5`; under S every one stores `<CA> X5` with <c> gone; under P
    # only the '+' row does. The operator range is walked contiguously rather
    # than sampled, because that is where the `lnl` battery found the classes
    # interleaved ($FC keeps, $FB clears, no threshold between).
    ("cnm-plus",     ["20 CALL X+5"]),      # $F1 -- the filed row, at statement
                                            # level and with no mode in the way
    ("cnm-minus",    ["20 CALL X-5"]),      # $F2 -- S says `X5`, P says `X<F2><16>`
    ("cnm-star",     ["20 CALL X*5"]),      # $F3
    ("cnm-slash",    ["20 CALL X/5"]),      # $F4
    ("cnm-pow",      ["20 CALL X^5"]),      # $F5
    ("cnm-idiv",     ["20 CALL X\\5"]),     # $FC -- a symbol above the words
    ("cnm-eq",       ["20 CALL X=5"]),      # $EF
    ("cnm-lt",       ["20 CALL X<5"]),      # $F0
    ("cnm-gt",       ["20 CALL X>5"]),      # $EE
    ("cnm-semi",     ["20 CALL X;5"]),      # pure punctuation, no operator meaning
    ("cnm-comma",    ["20 CALL X,5"]),      # the argument separator of an
                                            # extended statement
    ("cnm-colon",    ["20 CALL X:5"]),      # the statement separator: if this is
                                            # not a terminator, `CALL X:PRINT`
                                            # cannot work at all
    ("cnm-dot",      ["20 CALL X.5"]),      # the dot battery made '.' an identifier char
                                            # to the tokeniser -- but not to
                                            # is_ident_cont, which this scan uses
    ("cnm-hash",     ["20 CALL X#5"]),      # type-suffix characters: a name may
    ("cnm-dollar",   ["20 CALL X$5"]),      #  legitimately end at one of these
    ("cnm-pct",      ["20 CALL X%5"]),
    ("cnm-excl",     ["20 CALL X!5"]),
    ("cnm-amp",      ["20 CALL X&5"]),      # a radix prefix with no radix letter
    ("cnm-at",       ["20 CALL X@5"]),
    ("cnm-quest",    ["20 CALL X?5"]),      # a symbol that expands to a word
                                            # token ($91 PRINT) -- dropped, or
                                            # does it terminate and expand?
    ("cnm-apos",     ["20 CALL X'5"]),      # ...and the other one ("'" -> REM,
                                            # which swallows the rest of the line)
    ("cnm-rpar",     ["20 CALL X)5"]),      # the CLOSING paren, unmatched
    ("cnm-quote",    ['20 CALL X"5"']),     # a string literal
    ("cnm-blk",      ["20 CALL X 5"]),      # the filed blank row, at statement level
    # --- blanks: the scan copies leading blanks today; what about past the
    # name? ---
    ("cnm-blk2",     ["20 CALL X  5"]),     # a RUN of blanks mid-name
    ("cnm-blkpre",   ["20 CALL  X 5"]),     # two blanks before the name
    ("cnm-twoword",  ["20 CALL X Y"]),      # blank between two name-ish words:
                                            # one name, or a name and a variable?
    ("cnm-digit1",   ["20 CALL 5X"]),       # a digit as the first name character
    # --- upcasing ---
    # `cnm-lower` mangles intermittently in a batch: re-run it alone before
    # reading a failure as a divergence. It has come back `REFUSED (empty
    # program)` from zerobas three times and read `<CA> ABC` every time it was
    # re-run alone on the same installed build. The flake is intermittent
    # between runs and deterministic within one (openMSX is deterministic), so
    # both boots of a `--repeat 2` batch reproduce it identically and no
    # UNSTABLE is reported: `--repeat` cannot catch this class
    # (docs/archive/cname-msx1-characterization.md §3).
    ("cnm-lower",    ["20 CALL abc"]),      # does the reference upcase at all?
    ("cnm-lowmix",   ["20 CALL aB3d"]),     # ...through a digit, mid-name
    ("cnm-lowplus",  ["20 CALL x+y"]),      # lower case across a dropped char:
                                            # if S holds, is the `y` upcased too?
    # --- is a reserved word crunched inside the name? ---
    ("cnm-kw",       ["20 CALL PRINT"]),    # the whole name is a keyword
    ("cnm-kwmid",    ["20 CALL XFORY"]),    # ...and one buried inside it
    # --- is the name bounded? ---
    # The length is a constraint of the apparatus: the echo guard matches
    # whole screen rows (echo_missing), so a payload longer than the display
    # width wraps and can never match. A 43-character row read `MANGLED`
    # identically on both references, the signature of a geometry limit and
    # not a machine transform. 26 name characters is still far past MSX's
    # 16-byte PROCNM device-name buffer, so the question survives the
    # shortening.
    ("cnm-long",     ["20 CALL ABCDEFGHIJKLMNOPQRSTUVWXYZ"]),
    # --- ':' with a real statement behind it ---
    # The most consequential row in the battery. If ':' does not terminate the
    # scan, `CALL X:PRINT 5` stores one long name and the second statement
    # never exists. `cnm-colon` asks the same with a bare digit; this one asks
    # where the answer decides whether ordinary programs still run.
    ("cnm-colstmt",  ["20 CALL X:PRINT 5"]),
    # --- the keep side, walked instead of sampled ---
    # The punctuation splits, with operators on both sides: `+ - * /` are
    # dropped and `^ \ = < >` are kept, so "it is an operator" explains
    # nothing. What separates them is the numeric range, `< '0'`. All fifteen
    # characters of $21..$2F were walked, so the drop side is a denominator.
    # The keep side was not: the earlier rows read $3B..$40 plus $5C and $5E,
    # eight of the ~20 non-identifier characters at or above $3B, and the
    # classes turned out interleaved with no threshold between them. These
    # rows read every remaining printable one.
    ("cnm-lbrk",     ["20 CALL X[5"]),      # $5B -- between '@'..'Z' and '\'
    ("cnm-rbrk",     ["20 CALL X]5"]),      # $5D
    ("cnm-under",    ["20 CALL X_5"]),      # $5F -- '_' is itself the CALL
                                            # abbreviation. Kept, dropped, or a
                                            # terminator like ':' and '('?
    ("cnm-bq",       ["20 CALL X`5"]),      # $60 -- the last one below 'a'
    ("cnm-tilde",    ["20 CALL X~5"]),      # $7E
    # `{` ($7B), `|` ($7C) and `}` ($7D) are not deliverable through this
    # harness, and the echo guard is the only reason that is known. Rows for
    # all three were run and deleted: `{` and `|` produced <NO CAPTURE> on
    # both references, and `}` produced an ordinary reading that agreed on
    # both machines and was stable across two boots:
    #
    #     cnm-rbrc   typed `20 CALL X}5`   both refs -> line 20 | <CA> X{5}
    #
    # That is a stored line containing a '{' and a '}' from a payload that had
    # neither. Without the guard it would have been written up as a finding
    # about '}' in a name scan the machine never saw one in. They are recorded
    # in docs/archive/cname-msx1-characterization.md §7 as not measured.
    #
    # --- the rules composed, not asked one at a time ---
    # Each row above isolates one character. A rule that holds for each
    # separately can still be wrong when a drop, a kept blank and a terminator
    # meet in one name, which is the shape a real extended statement has.
    ("cnm-plpar",    ["20 CALL X+(5)"]),    # a DROPPED char immediately before
                                            # the '(' terminator
    ("cnm-mix",      ["20 CALL A+B C(1)"]),  # drop, kept blank and terminate,
                                            # all in one name
    # --- '_' parity: does the abbreviation take the same scan? ---
    # Only `_X 5` and `_X(5)` were measured before. zerobas falls '_' through
    # into tk_call_name, so it is the same code, but "the same code in
    # zerobas" is not a reading about the reference.
    ("cnm-uctl",     ["20 _X"]),
    ("cnm-upar",     ["20 _X(5)"]),
    ("cnm-uplus",    ["20 _X+5"]),
    ("cnm-uminus",   ["20 _X-5"]),
    ("cnm-usemi",    ["20 _X;5"]),
    ("cnm-ucolon",   ["20 _X:5"]),
    ("cnm-ublk",     ["20 _X 5"]),
    ("cnm-ulow",     ["20 _abc"]),
    ("cnm-ucolstmt", ["20 _X:PRINT 5"]),
]

# --- the `lnr` battery: which reserved word arms line-number mode? ---
# Every reserved word in the project's 162-word denominator
# (docs/archive/kwsweep-msx1-coverage.md) is asked the same question in the same
# shape, `20 <WORD> 10`: does the 10 become a line-number reference?
#
#     armed      line 20 | <tok> <0E><0A><00>
#     not armed  line 20 | <tok> <0F><0A>          (the ordinary constant 10)
#
# It is a walk because the filed list (GOTO/GOSUB/THEN/RESTORE/RUN/RESUME
# implemented; LIST/DELETE/AUTO/RENUM/ELSE missing) is a sample from two
# batteries aimed at blanks, and sampled rules have proved wrong when the
# whole space was walked. The payload carries no blank inside the number: `20
# GOTO 1 0` diverges for two reasons on a machine with neither the arm nor the
# blank rule, and a row with two causes measures neither.
#
# `REM`, `DATA` and `CALL` cannot answer: they swallow or re-scan the rest of
# the statement, so no observable line number can follow. They stay in the
# walk and are read as unobservable, not as negatives.
LNR = [
    ("lnr-bload",          ["20 BLOAD 10"]),
    ("lnr-bsave",          ["20 BSAVE 10"]),
    ("lnr-save",           ["20 SAVE 10"]),
    ("lnr-files",          ["20 FILES 10"]),
    ("lnr-merge",          ["20 MERGE 10"]),
    ("lnr-open",           ["20 OPEN 10"]),
    ("lnr-input",          ["20 INPUT 10"]),
    ("lnr-line",           ["20 LINE 10"]),
    ("lnr-close",          ["20 CLOSE 10"]),
    ("lnr-put",            ["20 PUT 10"]),
    ("lnr-get",            ["20 GET 10"]),
    ("lnr-field",          ["20 FIELD 10"]),
    ("lnr-lset",           ["20 LSET 10"]),
    ("lnr-rset",           ["20 RSET 10"]),
    ("lnr-eof",            ["20 EOF 10"]),
    ("lnr-lof",            ["20 LOF 10"]),
    ("lnr-dskf",           ["20 DSKF 10"]),
    ("lnr-mki",            ["20 MKI$ 10"]),
    ("lnr-cvi",            ["20 CVI 10"]),
    ("lnr-kill",           ["20 KILL 10"]),
    ("lnr-name",           ["20 NAME 10"]),
    ("lnr-max",            ["20 MAX 10"]),
    ("lnr-csave",          ["20 CSAVE 10"]),
    ("lnr-cload",          ["20 CLOAD 10"]),
    ("lnr-load",           ["20 LOAD 10"]),
    ("lnr-poke",           ["20 POKE 10"]),
    ("lnr-peek",           ["20 PEEK 10"]),
    ("lnr-rem",            ["20 REM 10"]),
    ("lnr-goto",           ["20 GOTO 10"]),
    ("lnr-gosub",          ["20 GOSUB 10"]),
    ("lnr-return",         ["20 RETURN 10"]),
    ("lnr-if",             ["20 IF 10"]),
    ("lnr-then",           ["20 THEN 10"]),
    ("lnr-else",           ["20 ELSE 10"]),
    ("lnr-for",            ["20 FOR 10"]),
    ("lnr-to",             ["20 TO 10"]),
    ("lnr-step",           ["20 STEP 10"]),
    ("lnr-next",           ["20 NEXT 10"]),
    ("lnr-data",           ["20 DATA 10"]),
    ("lnr-read",           ["20 READ 10"]),
    ("lnr-restore",        ["20 RESTORE 10"]),
    ("lnr-run",            ["20 RUN 10"]),
    ("lnr-new",            ["20 NEW 10"]),
    ("lnr-end",            ["20 END 10"]),
    ("lnr-stop",           ["20 STOP 10"]),
    ("lnr-on",             ["20 ON 10"]),
    ("lnr-cont",           ["20 CONT 10"]),
    ("lnr-print",          ["20 PRINT 10"]),
    ("lnr-using",          ["20 USING 10"]),
    ("lnr-call",           ["20 CALL 10"]),
    ("lnr-let",            ["20 LET 10"]),
    ("lnr-clear",          ["20 CLEAR 10"]),
    ("lnr-defint",         ["20 DEFINT 10"]),
    ("lnr-def",            ["20 DEF 10"]),
    ("lnr-usr",            ["20 USR 10"]),
    ("lnr-list",           ["20 LIST 10"]),
    ("lnr-cls",            ["20 CLS 10"]),
    ("lnr-screen",         ["20 SCREEN 10"]),
    ("lnr-color",          ["20 COLOR 10"]),
    ("lnr-width",          ["20 WIDTH 10"]),
    ("lnr-key",            ["20 KEY 10"]),
    ("lnr-off",            ["20 OFF 10"]),
    ("lnr-vpoke",          ["20 VPOKE 10"]),
    ("lnr-vpeek",          ["20 VPEEK 10"]),
    ("lnr-out",            ["20 OUT 10"]),
    ("lnr-inp",            ["20 INP 10"]),
    ("lnr-varptr",         ["20 VARPTR 10"]),
    ("lnr-base",           ["20 BASE 10"]),
    ("lnr-and",            ["20 AND 10"]),
    ("lnr-or",             ["20 OR 10"]),
    ("lnr-xor",            ["20 XOR 10"]),
    ("lnr-not",            ["20 NOT 10"]),
    ("lnr-mod",            ["20 MOD 10"]),
    ("lnr-eqv",            ["20 EQV 10"]),
    ("lnr-imp",            ["20 IMP 10"]),
    ("lnr-csrlin",         ["20 CSRLIN 10"]),
    ("lnr-pos",            ["20 POS 10"]),
    ("lnr-tab",            ["20 TAB( 10"]),
    ("lnr-spc",            ["20 SPC( 10"]),
    ("lnr-len",            ["20 LEN 10"]),
    ("lnr-left",           ["20 LEFT$ 10"]),
    ("lnr-right",          ["20 RIGHT$ 10"]),
    ("lnr-mid",            ["20 MID$ 10"]),
    ("lnr-str",            ["20 STR$ 10"]),
    ("lnr-val",            ["20 VAL 10"]),
    ("lnr-asc",            ["20 ASC 10"]),
    ("lnr-chr",            ["20 CHR$ 10"]),
    ("lnr-hex",            ["20 HEX$ 10"]),
    ("lnr-oct",            ["20 OCT$ 10"]),
    ("lnr-bin",            ["20 BIN$ 10"]),
    ("lnr-fre",            ["20 FRE 10"]),
    ("lnr-space",          ["20 SPACE$ 10"]),
    ("lnr-string",         ["20 STRING$ 10"]),
    ("lnr-instr",          ["20 INSTR 10"]),
    ("lnr-inkey",          ["20 INKEY$ 10"]),
    ("lnr-abs",            ["20 ABS 10"]),
    ("lnr-sgn",            ["20 SGN 10"]),
    ("lnr-int",            ["20 INT 10"]),
    ("lnr-fix",            ["20 FIX 10"]),
    ("lnr-cint",           ["20 CINT 10"]),
    ("lnr-csng",           ["20 CSNG 10"]),
    ("lnr-cdbl",           ["20 CDBL 10"]),
    ("lnr-sqr",            ["20 SQR 10"]),
    ("lnr-atn",            ["20 ATN 10"]),
    ("lnr-exp",            ["20 EXP 10"]),
    ("lnr-log",            ["20 LOG 10"]),
    ("lnr-sin",            ["20 SIN 10"]),
    ("lnr-cos",            ["20 COS 10"]),
    ("lnr-tan",            ["20 TAN 10"]),
    ("lnr-rnd",            ["20 RND 10"]),
    ("lnr-dim",            ["20 DIM 10"]),
    ("lnr-erase",          ["20 ERASE 10"]),
    ("lnr-error",          ["20 ERROR 10"]),
    ("lnr-err",            ["20 ERR 10"]),
    ("lnr-erl",            ["20 ERL 10"]),
    ("lnr-time",           ["20 TIME 10"]),
    ("lnr-resume",         ["20 RESUME 10"]),
    ("lnr-sound",          ["20 SOUND 10"]),
    ("lnr-play",           ["20 PLAY 10"]),
    ("lnr-beep",           ["20 BEEP 10"]),
    ("lnr-pset",           ["20 PSET 10"]),
    ("lnr-preset",         ["20 PRESET 10"]),
    ("lnr-point",          ["20 POINT 10"]),
    ("lnr-circle",         ["20 CIRCLE 10"]),
    ("lnr-paint",          ["20 PAINT 10"]),
    ("lnr-draw",           ["20 DRAW 10"]),
    ("lnr-sprite",         ["20 SPRITE 10"]),
    ("lnr-vdp",            ["20 VDP 10"]),
    ("lnr-stick",          ["20 STICK 10"]),
    ("lnr-strig",          ["20 STRIG 10"]),
    ("lnr-pdl",            ["20 PDL 10"]),
    ("lnr-pad",            ["20 PAD 10"]),
    ("lnr-locate",         ["20 LOCATE 10"]),
    ("lnr-swap",           ["20 SWAP 10"]),
    ("lnr-troff",          ["20 TROFF 10"]),
    ("lnr-tron",           ["20 TRON 10"]),
    ("lnr-motor",          ["20 MOTOR 10"]),
]

# --- the `lnrx` battery: the same walk over the words zerobas has no token
# for ---
# Informational by construction, as an attribution argument: `20 RENUM 10`
# stores `RENUM 10` verbatim on zerobas, so the row is red because the word is
# absent and would still be red if the $0E arm were perfect. A row that can
# diverge for two reasons measures neither, so these rows measure only the
# reference. They are the oracle-lock the keyword-gap item needs and say
# nothing about this defect.
LNRX = [
    ("lnrx-renum",         ["20 RENUM 10"]),
    ("lnrx-delete",        ["20 DELETE 10"]),
    ("lnrx-auto",          ["20 AUTO 10"]),
    ("lnrx-defsng",        ["20 DEFSNG 10"]),
    ("lnrx-defdbl",        ["20 DEFDBL 10"]),
    ("lnrx-defstr",        ["20 DEFSTR 10"]),
    ("lnrx-fn",            ["20 FN 10"]),
    ("lnrx-lprint",        ["20 LPRINT 10"]),
    ("lnrx-llist",         ["20 LLIST 10"]),
    ("lnrx-lpos",          ["20 LPOS 10"]),
    ("lnrx-mks",           ["20 MKS$ 10"]),
    ("lnrx-mkd",           ["20 MKD$ 10"]),
    ("lnrx-cvs",           ["20 CVS 10"]),
    ("lnrx-cvd",           ["20 CVD 10"]),
    ("lnrx-dski",          ["20 DSKI$ 10"]),
    ("lnrx-dsko",          ["20 DSKO$ 10"]),
    ("lnrx-copy",          ["20 COPY 10"]),
    ("lnrx-set",           ["20 SET 10"]),
    ("lnrx-attr",          ["20 ATTR$ 10"]),
    ("lnrx-ipl",           ["20 IPL 10"]),
    ("lnrx-cmd",           ["20 CMD 10"]),
    ("lnrx-lfiles",        ["20 LFILES 10"]),
    ("lnrx-loc",           ["20 LOC 10"]),
    ("lnrx-wait",          ["20 WAIT 10"]),
    ("lnrx-inputs",        ["20 INPUT$ 10"]),
]

# --- the `lnv` battery: how big may a line-number reference be? ---
# The second half of the filed item: `20 GOTO 99999` tokenises three bytes
# shorter on zerobas (seen as a length only, from `s7-fired`'s ONELIN/ARYTAB
# pointers; never the bytes). These rows read the bytes.
#
# zerobas' bl_acc has no ceiling: it wraps at 16 bits, so 99999 stores as
# $0E,$869F (line 34463), silently. The leading line number has a saturating
# guard; this accumulator, the other copy, never did.
#
# The digit ladder and the boundary run are both contiguous.
# `num-max`/`num-over`/`num-huge` sampled three values and could not say where
# the cut is, so 65528..65537 is walked one at a time.
LNV = [
    ("lnv-d1",       ["20 GOTO 1"]),          # control: 1 digit
    ("lnv-d2",       ["20 GOTO 12"]),
    ("lnv-d3",       ["20 GOTO 123"]),
    ("lnv-d4",       ["20 GOTO 1234"]),
    ("lnv-d5",       ["20 GOTO 12345"]),
    ("lnv-d6",       ["20 GOTO 123456"]),
    ("lnv-d7",       ["20 GOTO 1234567"]),
    ("lnv-d8",       ["20 GOTO 12345678"]),
    ("lnv-b28",      ["20 GOTO 65528"]),      # the contiguous boundary run
    ("lnv-b29",      ["20 GOTO 65529"]),      # the leading number's ceiling
    ("lnv-b30",      ["20 GOTO 65530"]),
    ("lnv-b31",      ["20 GOTO 65531"]),
    ("lnv-b32",      ["20 GOTO 65532"]),
    ("lnv-b33",      ["20 GOTO 65533"]),
    ("lnv-b34",      ["20 GOTO 65534"]),
    ("lnv-b35",      ["20 GOTO 65535"]),      # the 16-bit ceiling
    ("lnv-b36",      ["20 GOTO 65536"]),      # one past it
    ("lnv-b37",      ["20 GOTO 65537"]),
    ("lnv-huge",     ["20 GOTO 99999"]),      # the filed row, reproduced
    ("lnv-huge2",    ["20 GOTO 100000"]),
    ("lnv-mega",     ["20 GOTO 655290"]),     # the ceiling with a 0 behind it
    ("lnv-zero",     ["20 GOTO 0"]),          # control: value 0
    ("lnv-lead0",    ["20 GOTO 0010"]),       # leading zeros, small value
    ("lnv-lead00",   ["20 GOTO 00000010"]),   # 8 digits, value 10
    ("lnv-thenh",    ["20 IF A THEN 99999"]), # is the rule the accumulator or GOTO?
    ("lnv-elseh",    ["20 IF A THEN 1 ELSE 99999"]),
]

# --- the `lna` battery: where in the argument does the mode reach? ---
# After a branch keyword the mode runs to the end of the statement: every
# digit run becomes $0E, whatever stands between. Whether the verbs added here
# behave the same way is a separate question, and `LIST 10-20` asks it: a
# range whose second number is a line and whose separator is an operator.
#
# The `RENUM`/`AUTO`/`DELETE` rows are informational for the `lnrx` reason (no
# token on zerobas), but the reference's answer is the denominator. `AUTO
# 10,5` is the one payload in the language where the second number is not a
# line number; if it still crunches to $0E, "line-number verb" is the wrong
# name for the mechanism.
LNA = [
    ("lna-listctl",  ["20 LIST 10"]),         # control: the single-argument form
    ("lna-listrng",  ["20 LIST 10-20"]),      # a range
    ("lna-listopen", ["20 LIST -20"]),        # open range, leading '-'
    ("lna-listplus", ["20 LIST 10+20"]),      # does the mode run on past '+'?
    ("lna-listkw",   ["20 LIST 10 AND 20"]),  # a word disarms
    ("lna-listcol",  ["20 LIST 10:20"]),      # ':' disarms
    # The three rows above cover the shapes the line-number reference needed;
    # the four here are the ones the statement half needs and nobody had
    # locked. A handler written against bytes no reference confirmed is
    # written against nothing (docs/archive/delete-msx1-characterization.md §1 made
    # the same argument for the four DELETE shapes).
    ("lna-listhi",   ["20 LIST 30-"]),        # open high end: is the '-' kept?
    ("lna-listnone", ["20 LIST"]),            # no argument at all
    ("lna-listcomma",["20 LIST 10,30"]),      # does the mode arm across a ','?
    ("lna-listdot",  ["20 LIST ."]),          # '.' -- crunched, or literal $2E?
    ("lna-elsectl",  ["20 IF A THEN 10 ELSE 20"]),
    ("lna-elseb",    ["20 IF A THEN B=1 ELSE 20"]),   # ELSE reached with the
                                              # mode already disarmed by a name
    ("lna-elseplus", ["20 IF A THEN 1 ELSE 20+30"]),
    ("lna-elsecol",  ["20 IF A THEN 1 ELSE 20:30"]),
    ("lna-renum3",   ["20 RENUM 10,20,30"]),  # informational (no token on zb)
    ("lna-auto2",    ["20 AUTO 10,5"]),       # informational -- the increment
    ("lna-delrng",   ["20 DELETE 10-20"]),    # informational
    # --- the argument shapes the statement half has to parse ---
    # The statement may not be written against a crunch nobody locked. Only
    # `DELETE 10` (lnrx-delete) and `DELETE 10-20` (lna-delrng) had a
    # reference answer; the four shapes an editor verb actually takes
    # (open-low, open-high, bare, and the '.' current-line form) had none.
    # `lna-delcomma` is here because the mechanism makes it look legal: `AUTO
    # 10,5` proves a comma keeps the mode armed, so DELETE's second number
    # will be a $0E too whether or not the statement accepts a comma.
    ("lna-delopen",  ["20 DELETE -30"]),      # open low end
    ("lna-delhi",    ["20 DELETE 30-"]),      # open high end (nothing behind '-')
    ("lna-delnone",  ["20 DELETE"]),          # no argument at all
    ("lna-deldot",   ["20 DELETE ."]),        # the '.' current-line form
    ("lna-delcomma", ["20 DELETE 10,30"]),    # a comma, not a '-'
    # --- does a '.' disarm line-number mode? ---
    # This is the row the resolver's parse stands on, and nothing locked it.
    # `lna-listdot` / `lna-deldot` say a lone '.' reaches the statement as the
    # literal $2E; they say nothing about the number on the other side of a
    # '-'. Line-number mode is armed by the keyword and disarmed by (among
    # others) a name character, and '.' is a name character everywhere else in
    # this probe (the `dot` battery). If '.' disarms, `LIST .-30`'s 30 arrives
    # as ASCII digits, not $0E, and a resolver written against $0E parses
    # garbage.
    ("lna-listdotd", ["20 LIST .-30"]),       # '.' then '-' then a number
    ("lna-listddot", ["20 LIST 10-."]),       # a number then '-' then '.'
    ("lna-listdotb", ["20 LIST . -30"]),      # ...with the blanks the editor keeps
    ("lna-deldotd",  ["20 DELETE .-30"]),     # the same four for DELETE, whose
    ("lna-delddot",  ["20 DELETE 10-."]),     # arming is its own kwtable entry
    ("lna-deldotdd", ["20 DELETE .-."]),      # '.' on both ends
]

# --- the `lnr2` battery: the walk's positives, asked in a real program shape
# ---
# `20 ERL 10` and `20 RETURN 10` are not programs anyone writes, and a walk
# built from nonsense could have readings that are artifacts of the nonsense.
# The crunch is context-free (it never parses), so the reading should transfer
# unchanged; these rows say it does, in shapes a user types. `IF ERL=100 THEN
# 1` is the only shape in the language where the ERL arm is observable.
LNR2 = [
    ("lnr2-goto",    ["20 A=1:GOTO 10"]),     # control: an already-armed verb in
                                              # exactly this shape, so a red row
                                              # here is about the verb and not
                                              # about reaching it past a ':'
    ("lnr2-nokw",    ["20 A=1:B=10"]),        # control: no verb at all -> <0F><0A>
    ("lnr2-return",  ["20 A=1:RETURN 10"]),
    ("lnr2-erl",     ["20 IF ERL=100 THEN 1"]),
]

# --- the `lnv2` battery: the split rule crossed with its neighbours ---
# The size split does not live alone: a blank inside a reference is
# transparent, and the mode survives the reference. Both meet the split, and a
# rule measured only on bare digit runs would not know it.
LNV2 = [
    ("lnv2-blk29",   ["20 GOTO 6 5 5 2 9"]),  # control: blanks reach 65529, no split
    ("lnv2-blk30",   ["20 GOTO 6 5 5 3 0"]),  # blanks reach 65530 -> does it split?
    ("lnv2-listbig", ["20 LIST 99999"]),      # the split under a newly-armed verb
    ("lnv2-onbig",   ["20 ON A GOTO 99999,1"]),  # a split inside a list: the
                                              # ON..GOTO trap parsers walk this
    ("lnv2-erlbig",  ["20 IF ERL=99999 THEN 1"]),
]

# --- the `lnrd` battery: what the missing $0E costs at run time ---
# Say-mode only; four of the five verbs here are not just a byte-level
# question.
#   * `if_false` (basic/interp.asm) already tests `cp LINENO_TOKEN` after the
#     $A1 and jumps to ex_goto_at, so `IF ... ELSE <line>` is a written
#     feature that never fired because the crunch never produced the $0E;
#     `lnrd-else` says whether it fires.
#   * `ERL=<n>` puts the $0E inside an expression, and `ev_f` (basic/expr.asm)
#     has arms for $0B/$0C/$1C/$0F but none for $0E. Arming ERL without
#     teaching the evaluator would break a shape that works today; `lnrd-erl`
#     catches that and must be green before and after.
#   * `ex_list` walks past its argument and lands on it with `jp exec_stmt`,
#     so changing the argument's bytes changes what exec_stmt is handed.
#   * `RETURN <line>` is not implemented (ex_return ignores HL and pops the
#     frame); `lnrd-return` measures the gap and is expected to stay
#     divergent.
LNRD = [
    ("lnrd-ctl",     ["10 IF 0 THEN A=1 ELSE A=2", "RUN",
                      'PRINT"[";A;ERR;"]"']),   # control: ELSE + statements,
                                                # which works today -> 2, ERR 0
    ("lnrd-then",    ["10 IF 1 THEN 20 ELSE 30", "20 A=20:END", "30 A=30:END",
                      "RUN", 'PRINT"[";A;ERR;"]"']),   # control: the THEN arm
                                                # already exists -> 20, ERR 0
    ("lnrd-else",    ["10 IF 0 THEN 20 ELSE 30", "20 A=20:END", "30 A=30:END",
                      "RUN", 'PRINT"[";A;ERR;"]"']),
    ("lnrd-erlctl",  ["10 ON ERROR GOTO 40", "20 ERROR 7", "30 END", "40 A=9",
                      "RUN", 'PRINT"[";A;ERR;"]"']),   # control: the handler
                                                # runs, no ERL compare
    ("lnrd-erl",     ["10 ON ERROR GOTO 40", "20 ERROR 7", "30 END",
                      "40 IF ERL=20 THEN A=1", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("lnrd-list",    ["10 A=1:LIST 20:A=2", "20 REM", "RUN",
                      'PRINT"[";A;ERR;"]"']),
    ("lnrd-return",  ["10 GOSUB 40", "20 A=20:END", "30 A=30:END",
                      "40 RETURN 30", "RUN", 'PRINT"[";A;ERR;"]"']),
]

# --- the `kwgd` battery: what DELETE / RENUM do at run time ---
# Say-mode only. Adding a token for a statement with no handler is a run-time
# change: `DELETE 20` crunched to `DE<88>E 20` and the executor saw a name
# followed by a LET token, whereas statement token $A8 makes `exec_stmt`'s
# table search fall through to `stmt_error`. Both are expected to be a Syntax
# error, and these rows turn "expected" into a reading before and after.
#
# The controls each move their own subject. `kwgd-delctl` reads the value
# `kwgd-delete` must change (A = 2 with line 20 present); `kwgd-renctl` shows
# the direct-mode `GOTO` instrument reads ` 2  0 ` when the target exists, so
# `kwgd-renum`'s ` 0  8 ` is a missing line, not a broken instrument;
# `kwgd-ctl` pins the error class for a word no side can dispatch.
#
# Direct mode on purpose: DELETE and RENUM inside a RUN rewrite the program
# under the interpreter's cursor, a second variable this battery should not
# carry.
KWGD = [
    ("kwgd-ctl",     ["ZZTOP 10", 'PRINT"[";ERR;"]"']),   # control: a word no
                                            # side has a token for -> the
                                            # undispatchable-statement class
    ("kwgd-delctl",  ["10 A=1", "20 A=2", "RUN",
                      'PRINT"[";A;ERR;"]"']),  # control: line 20 still there -> 2
    ("kwgd-delete",  ["10 A=1", "20 A=2", "DELETE 20", "RUN",
                      'PRINT"[";A;ERR;"]"']),  # deleted -> A stays 1
    ("kwgd-renctl",  ["10 A=1", "20 A=2:END", "GOTO 20",
                      'PRINT"[";A;ERR;"]"']),  # control: the GOTO instrument
                                            # reads 2 when the line EXISTS
    ("kwgd-renum",   ["10 A=1", "20 A=2:END", "RENUM 100", "GOTO 110",
                      'PRINT"[";A;ERR;"]"']),  # 20 -> 110 only if RENUM ran
]

# --- the `kwgz` battery: the same question for AUTO and LLIST, zerobas only
# ---
# These rows stay zerobas-only because this probe plugs no printer and has no
# key-matrix seam: `AUTO` is interactive and `LLIST` would drive an unplugged
# LPTOUT, either of which hangs a reference. That is a property of this
# apparatus, not of the verbs: `make editverb-acceptance` measures both on
# three sides (`plug printerport logger` reports READY so LLIST cannot block,
# and Ctrl-STOP rides the key matrix; docs/archive/editverb-msx1-characterization.md
# §1). The keyword sweep still repeats the old reason for
# `LPRINT`/`LPOS`/`LFILES` (filed in TODO.md). omsx_repl raises SystemExit on
# its 240 s cap, so one such row kills a run.
#
# The reading is one-sided: these four rows measure only what zerobas does,
# before and after the token lands. They carry no oracle lock and gate
# nothing, and `SIDE_LOCK` below makes the probe fail loudly if anyone points
# them at a reference. `kwgz-delete`/`kwgz-renum` repeat the two safe verbs in
# this shape so the zerobas-side reading covers all four verbs.
KWGZ = [
    ("kwgz-ctl",     ["10 A=1", 'PRINT"[";ERR;"]"']),     # control: nothing went
                                            # wrong -> 0, so a 2 below is a value
                                            # this instrument can distinguish
    ("kwgz-delete",  ["DELETE 10", 'PRINT"[";ERR;"]"']),
    ("kwgz-auto",    ["AUTO 10", 'PRINT"[";ERR;"]"']),
    ("kwgz-renum",   ["RENUM 10", 'PRINT"[";ERR;"]"']),
    ("kwgz-llist",   ["LLIST 10", 'PRINT"[";ERR;"]"']),
]

# --- the `dlt` battery: what `DELETE <range>` does ---
# Say-mode only, and a contiguous walk of the argument space. `kwgd-delete`
# shows one shape (`DELETE 20`) diverges; it cannot say what the rule is:
# whether a missing endpoint is an error or a no-op, whether a reversed range
# deletes nothing or everything, whether the bare verb is legal.
#
# The program is a bitmask: four lines each add a distinct power of two, so
# `A` after `RUN` says which lines survived (15 = all, 13 = line 20 gone, 9 =
# 20 and 30 gone, 0 = none). A survivor count could not tell `DELETE 30-20`
# deleting the pair from deleting one.
#
# Every row reads `A` and `ERR`, since a row with only the mask cannot
# separate "the range was empty" from "the statement raised". `dlt-errctl`
# pins the instrument: if `RUN` did not preserve ERRFLG every ERR here would
# read 0 by construction.
#
# Direct mode, as for `kwgd`. `dlt-inprog` is the one row that may not
# terminate, so run it isolated before batching.
DLT = [
    # --- the two controls ---
    # The green control must be able to move its own subject: it is the
    # identical seven-line payload with the DELETE line removed, so every red
    # row below differs from it in exactly one typed line.
    ("dlt-ctl",      ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "RUN", 'PRINT"[";A;ERR;"]"']),
    # Instrument pin: does `RUN` preserve ERR? If this reads ERR 0 the second
    # number in every row below is meaningless and the battery has to be
    # re-cut to read ERR before the RUN.
    ("dlt-errctl",   ["10 A=A+1", "ZZTOP", "RUN", 'PRINT"[";A;ERR;"]"']),
    # --- the walk: a single line number ---
    ("dlt-one",      ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 20", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-miss",     ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 25", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-zero",     ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 0", "RUN", 'PRINT"[";A;ERR;"]"']),
    # --- the walk: a range, every combination of endpoint existence ---
    ("dlt-rng",      ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 20-30", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-lomiss",   ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 15-30", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-himiss",   ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 20-35", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-bothmiss", ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 15-35", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-same",     ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 20-20", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-rev",      ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 30-20", "RUN", 'PRINT"[";A;ERR;"]"']),
    # --- the walk: open ends and the bare verb ---
    ("dlt-openlo",   ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE -30", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-openhi",   ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 20-", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-none",     ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-comma",    ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 10,30", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-dot",      ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE .", "RUN", 'PRINT"[";A;ERR;"]"']),
    # --- the walk: ranges that meet the program at its edges ---
    ("dlt-all",      ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 10-40", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-below",    ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 1-5", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-above",    ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 60-70", "RUN", 'PRINT"[";A;ERR;"]"']),
    # The empty program. `kwgz-delete` asks this of zerobas alone; nothing
    # stops a reference being asked, and without it the "nothing in range"
    # rule is measured only where something is in the text.
    ("dlt-empty",    ["DELETE 10", 'PRINT"[";ERR;"]"']),
    # --- does DELETE reset the variable world, the way every other edit does?
    # ---
    # `vars_reset` is reached by RUN, NEW, CLEAR/MAXFILES and every program
    # edit (basic/program.asm, the note at run_prog). If DELETE is an edit it
    # clears A; if not, A survives. The control says which reading is which.
    ("dlt-vars",     ["10 A=1", "20 B=2", "RUN", "DELETE 20",
                      'PRINT"[";A;ERR;"]"']),
    ("dlt-varsctl",  ["10 A=1", "20 B=2", "RUN", 'PRINT"[";A;ERR;"]"']),
    # --- and does it invalidate the CONT resume point? ---
    ("dlt-cont",     ["10 A=1", "20 STOP", "30 A=A+4", "RUN", "DELETE 30",
                      "CONT", 'PRINT"[";A;ERR;"]"']),
    ("dlt-contctl",  ["10 A=1", "20 STOP", "30 A=A+4", "RUN", "CONT",
                      'PRINT"[";A;ERR;"]"']),
    # Attribution row for `dlt-cont`, which is not about DELETE at all.
    # `dlt-cont` read ` 0  0 ` against the references' ` 0  17 ` the first
    # time zerobas had a DELETE handler. The obvious reading, "DELETE fails to
    # invalidate CONT", is refuted by its own A: 0 (the edit reset did
    # happen). A bare CONT with nothing to continue is the same shape with
    # DELETE removed entirely. A "not mine" falsification says nothing about
    # whose it is; this row says whose.
    ("dlt-contbare", ["CONT", 'PRINT"[";ERR;"]"']),
    # --- the one row that may not terminate ---
    # DELETE from inside a running program: line 20 removes line 40 while the
    # interpreter's cursor is inside the text being memmoved. Run isolated
    # first.
    ("dlt-inprog",   ["10 A=A+1", "20 DELETE 40", "30 A=A+4", "40 A=A+8",
                      "RUN", 'PRINT"[";A;ERR;"]"']),
    # --- cells the first answer makes reachable ---
    # The obvious rule is refuted and its replacement is not yet pinned.
    # `DELETE 20-35` deletes nothing and raises ERR 5 while `DELETE 15-30`
    # deletes two lines cleanly, so the two ends are not symmetric: the high
    # end is checked and the low end is not. But every earlier high end that
    # failed sat strictly inside the program's span (25, 35, 5, 70 against
    # lines 10..40), so nothing separates "a line numbered exactly <hi> must
    # exist" from "<hi> must not be past the last line". The difference is the
    # whole `DELETE 10-65529` idiom.
    ("dlt-hipast",   ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 10-45", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("dlt-hitop",    ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 10-65529", "RUN", 'PRINT"[";A;ERR;"]"']),
    # The low end where "the first line >= lo" is a strict inequality: 25 sits
    # between two stored lines instead of below all of them (dlt-lomiss's 15).
    ("dlt-lomid",    ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 25-30", "RUN", 'PRINT"[";A;ERR;"]"']),
    # Does a failed DELETE still reset the variable world? `dlt-vars` says a
    # succeeding one does. The failing path is a separate decision in the code
    # (whether the ERR-5 exit runs vars_reset), and no earlier row can see it:
    # every failure row RUNs afterwards, and RUN clears the variables itself.
    ("dlt-varsbad",  ["10 A=1", "20 B=2", "RUN", "DELETE 25",
                      'PRINT"[";A;ERR;"]"']),
    ("dlt-contbad",  ["10 A=1", "20 STOP", "30 A=A+4", "RUN", "DELETE 35",
                      "CONT", 'PRINT"[";A;ERR;"]"']),
    # Does the rest of the line run? `dlt-inprog` says a DELETE inside a RUN
    # ends the program; direct mode is a different question (a ':' there is
    # not trailing junk). No RUN here: RUN would clear B and the reading with
    # it.
    ("dlt-tail",     ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "DELETE 20:B=9", 'PRINT"[";B;ERR;"]"']),
    ("dlt-tailctl",  ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "C=1:B=9", 'PRINT"[";B;ERR;"]"']),
    # What is "."? The earlier row read ` 7  0 `: line 40 went, the last line
    # typed and also the highest. One row cannot separate two rules, so line
    # 20 is re-entered last: "last line touched" and "highest line" predict
    # different masks (13 vs 7).
    ("dlt-dotedit",  ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8",
                      "20 A=A+2", "DELETE .", "RUN", 'PRINT"[";A;ERR;"]"']),
]

# --- the `lst` battery: which lines does `LIST <range>` print? ---
# `ex_list` (basic/list.asm) does `inc hl` past the LIST token and ignores the
# argument (a filed Phase-2 divergence), so every row must read the same full
# listing on zerobas and the measured sub-listing on the references.
#
# The readout is `screen_tail`, not `say()` and not the bracket span. say()
# classifies a row as echo when every character in it was typed by the case,
# and every line LIST prints is built from characters the case typed to store
# it, so say() reports `<nothing printed>` for a correct listing and for a
# machine that printed nothing. The bracket span returns one value, and "which
# lines" is a set. `screen_tail` (probes/lib/omsx_repl.py) returns the rows
# between the echoed command and the closing prompt, '|'-joined: exactly what
# LIST printed, both ends of the range in one reading, and the error text on a
# row that errors.
#
# The LIST must be the case's last typed line: screen_tail anchors on the echo
# and stops at the first prompt row, and the closing prompt is bare only when
# nothing was typed after it. A command line whose echo wraps breaks the
# readout silently (probes/basic/basic_probe_missing.py@4d43294:188); the
# longest here, `LIST 10-65529`, is 13 columns against 40.
#
# `lst-all` separates two causes. The tail is the detokenised text, so a row
# can differ because the range differs or because zerobas renders `10 REM A`
# differently. `lst-all` lists everything, which zerobas already implements,
# so it must read identically on all three sides; if it does, every other
# divergence is about the argument, if not the finding is in the detokeniser.
_LSTP = ["10 REM A", "20 REM B", "30 REM C", "40 REM D"]
LST = [
    # The control (above). Must agree on all three sides before any row below
    # is read as a range divergence.
    ("lst-all",      _LSTP + ["LIST"]),
    # Is `LIST n` the same statement as `LIST n-n`? (dlt-one/dlt-same are the
    # DELETE precedent; there they read identically.)
    ("lst-one",      _LSTP + ["LIST 20"]),
    ("lst-same",     _LSTP + ["LIST 20-20"]),
    # The asymmetry, measured and not inherited. DELETE's high end must name a
    # stored line exactly (`DELETE 20-35` is ERR 5 and deletes nothing) while
    # its low end need not. It would be surprising if LIST refused `LIST
    # 20-35`, but the same four-row shape is walked from scratch because a
    # filed title has repeatedly been the wrong subject.
    ("lst-rng",      _LSTP + ["LIST 20-30"]),   # both ends real
    ("lst-lomiss",   _LSTP + ["LIST 15-30"]),   # low end names nothing
    ("lst-himiss",   _LSTP + ["LIST 20-35"]),   # high end names nothing
    ("lst-bothmiss", _LSTP + ["LIST 15-35"]),   # neither does
    # The two rows the earlier DELETE walk could not see: every high end it
    # tried was reachable before the program ran out, so "hi must exist" and
    # the far weaker "hi must not be past the last line" predicted the same
    # answer everywhere. `LIST 10-65529` is the natural "everything from 10
    # on" idiom and separates them.
    ("lst-hipast",   _LSTP + ["LIST 10-45"]),
    ("lst-hitop",    _LSTP + ["LIST 10-65529"]),
    # Is the low end "the first stored line >= lo"? Measured where that is a
    # strict inequality (25 sits between two stored lines) rather than below
    # everything, which lst-lomiss cannot distinguish.
    ("lst-lomid",    _LSTP + ["LIST 25-30"]),
    # A single number that names no stored line. Under DELETE this is ERR 5;
    # under LIST it may equally print nothing, and `<nothing>` and `refused`
    # are different readings that screen_tail can tell apart (an error prints
    # its message into the tail).
    ("lst-miss",     _LSTP + ["LIST 25"]),
    ("lst-zero",     _LSTP + ["LIST 0"]),
    ("lst-below",    _LSTP + ["LIST 1-5"]),     # whole range below the program
    ("lst-above",    _LSTP + ["LIST 60-70"]),   # whole range above it
    # A reversed range. Under DELETE this is ERR 5 even though its high end
    # exists, so it is a rule of its own and not the high-end check firing.
    ("lst-rev",      _LSTP + ["LIST 30-20"]),
    # An absent number. Under DELETE it is 0 on both ends, which makes `DELETE
    # 20-` (= 20-0) an error. For LIST, `LIST 20-` reading as "from 20 to the
    # end" is at least as likely as "20-0", and the two predict different
    # tails; this row decides it.
    ("lst-openlo",   _LSTP + ["LIST -30"]),
    ("lst-openhi",   _LSTP + ["LIST 20-"]),
    # Is a comma a separator? The tokeniser arms a line-number reference
    # across it (lna-listcomma locks the bytes), which is why the run-time
    # answer has to be asked separately.
    ("lst-comma",    _LSTP + ["LIST 10,30"]),
    # The degenerate case: no program at all. Under DELETE this is ERR 5.
    ("lst-empty",    ["LIST 10"]),
    # Measured though out of scope, as with `dlt-dot`: '.' is not crunched
    # (lna-listdot) and reaches the statement as the literal $2E. It names the
    # line the editor last touched, a pseudo-line-number shared by
    # LIST/DELETE/AUTO/RENUM/EDIT that zerobas records nothing of. Pinned, not
    # silently dropped.
    ("lst-dot",      _LSTP + ["LIST ."]),
]

# --- the `lse` battery: ERR, and what LIST ends ---
# The `lst` battery answered "which lines". Three questions it could not:
# (a) `<nothing listed>` is one reading for five rows (lst-miss, lst-zero,
#     lst-below, lst-above, lst-rev), so none says why. The tail separates
#     "listed nothing" from "refused" (a refusal prints its message), but that
#     is an argument, not a measurement; these rows ask ERR. `lst-rev` matters
#     most: under DELETE a reversed range is a rule (ERR 5), not an empty
#     walk.
# (b) The numeric class behind `Syntax error`, which an implementation raises
#     by number.
# (c) Whether LIST ends the line and the program, as DELETE does. DELETE ends
#     the run because it just memmoved the text CURLINE points into; LIST
#     moves nothing, so there is no reason to share the answer.
#
# These are ordinary bracket-span rows (SAY_ONLY, not TAIL_ONLY): each asks
# for one number.
LSE = [
    # The control: ERR after a LIST that everyone agrees about. Without it a 0
    # anywhere below means nothing (`dlt-errctl`: RUN preserves ERR, so a
    # stale code can masquerade as a fresh reading).
    ("lse-ctl",      _LSTP + ["LIST", 'PRINT"[";ERR;"]"']),
    ("lse-rev",      _LSTP + ["LIST 30-20", 'PRINT"[";ERR;"]"']),
    ("lse-miss",     _LSTP + ["LIST 25", 'PRINT"[";ERR;"]"']),
    ("lse-himiss",   _LSTP + ["LIST 20-35", 'PRINT"[";ERR;"]"']),
    ("lse-above",    _LSTP + ["LIST 60-70", 'PRINT"[";ERR;"]"']),
    ("lse-comma",    _LSTP + ["LIST 10,30", 'PRINT"[";ERR;"]"']),
    ("lse-empty",    ["LIST 10", 'PRINT"[";ERR;"]"']),
    # Does LIST end the rest of the typed line? dlt-tail says DELETE does, and
    # its control says a ':'-separated second statement runs in general.
    ("lse-tail",     _LSTP + ["LIST 20:B=9", 'PRINT"[";B;ERR;"]"']),
    ("lse-tailctl",  _LSTP + ["C=1:B=9", 'PRINT"[";B;ERR;"]"']),
    # Does LIST inside a RUN end the program? dlt-inprog says DELETE does. If
    # LIST does not, A = 1+4+8 = 13; if it does, A = 1. A bitmask, not a
    # counter.
    ("lse-inprog",   ["10 A=A+1", "20 LIST 40", "30 A=A+4", "40 A=A+8",
                      "RUN", 'PRINT"[";A;ERR;"]"']),
    # Is LIST a program edit? DELETE clears the variables and invalidates
    # CONT. LIST changes no text, so it should do neither, but "should" is not
    # a reading, and CONT is the half that would go unnoticed.
    ("lse-vars",     ["10 A=1", "20 B=2", "RUN", "LIST 20",
                      'PRINT"[";A;ERR;"]"']),
    ("lse-cont",     ["10 A=1", "20 STOP", "30 A=A+4", "RUN", "LIST 30", "CONT",
                      'PRINT"[";A;ERR;"]"']),
    ("lse-contctl",  ["10 A=1", "20 STOP", "30 A=A+4", "RUN", "CONT",
                      'PRINT"[";A;ERR;"]"']),
    # `.` again: this row makes the lst-dot pin honest rather than inherited.
    # dlt-dotedit separated "last line touched" from "highest line" for
    # DELETE; line 40 in lst-dot is both, so lst-dot alone cannot say LIST
    # shares that mechanism. Re-entering line 20 last predicts `20 REM B`
    # under "last touched" and `40 REM D` under "highest".
    ("lse-dotedit",  _LSTP + ["20 REM B", "LIST ."]),
]

# --- the `cln`/`cle` batteries: `.`, the current-line pseudo-line-number ---
# docs/archive/dotline-msx1-characterization.md. DELETE and LIST measured `.` on one
# verb each; neither measured who writes it, which is what an implementation
# needs. `dlt-dot`/`dlt-dotedit`/`lst-dot`/`lse-dotedit` prove only that
# storing a line writes it. What a RUN, an error, a LIST, a DELETE or a cold
# machine leave in it is unmeasured, and a resolver that guesses is a rule
# written against nothing.
#
# The prologues are split by readout. `cln` rows read a listing (TAIL_ONLY)
# and use REM lines, whose text names the line back; `cle` rows read a
# bracketed value (SAY_ONLY) and use the `dlt` bitmask program, where A says
# which lines survived. A listing cannot be read by the bracket reader (it
# returns `<none>`, which also means "no reading" and compares equal on every
# side), so the split follows the question.
_CLNP = _LSTP                          # 10 REM A / 20 REM B / 30 REM C / 40 REM D
_CLNE = ["20 REM B"]                   # ...line 20 re-ENTERED: "last touched" (20)
                                       # and "highest" (40) now differ, which is
                                       # the only reason any row below separates
_CLNR = ["10 A=A+1", "20 A=A+2", "30 A=A+4"]      # a program that RUNS
_CLNX = ["10 A=A+1", "20 ERROR 7", "30 A=A+4"]    # ...that FAILS at line 20
_CLNS = ["10 A=A+1", "20 STOP", "30 A=A+4"]       # ...that BREAKS at line 20
_CLNRE = ["10 A=A+1"]                  # re-enter line 10 last -> `.` = 10, so a
                                       # `.` that moves to 20 or 30 is visible
_CLND = ["10 A=A+1", "20 A=A+2", "30 A=A+4", "40 A=A+8"]   # the `dlt` bitmask
_CLNDE = ["20 A=A+2"]                  # ...with line 20 re-entered -> `.` = 20

CLN = [
    # === 1. who writes `.`? ===
    # The baseline and the separator, restated inside this battery: a walk
    # that reads its subject from another battery's rows cannot be scored
    # against its own controls.
    ("cln-store",    _CLNP + ["LIST ."]),
    ("cln-edit",     _CLNP + _CLNE + ["LIST ."]),
    # An insert (a number that did not exist) rather than a replacement. Both
    # go through store_line, but only one displaces an existing line, and "the
    # line the editor last touched" does not say which counts.
    ("cln-ins",      _CLNP + ["25 REM E", "LIST ."]),
    # The delete-by-empty-body form. A bare line number deletes line 20
    # through store_line, not through the DELETE verb: a different code path
    # with the same author. If it writes `.`, `.` names a line that no longer
    # exists and `LIST .` prints nothing; if not, `.` is still 40.
    # `cln-sdelctl` separates "listed nothing" from "readout blind".
    ("cln-sdel",     _CLNP + ["20", "LIST ."]),
    ("cln-sdelctl",  _CLNP + ["20", "LIST"]),
    # A direct-mode statement stores no line at all.
    ("cln-direct",   _CLNP + _CLNE + ["C=1", "LIST ."]),
    # === 2. does the DELETE verb write it? ===
    # `.` = 20; delete line 40. If DELETE writes `.`, it is 40 and gone, so
    # nothing is listed. If not, `20 REM B`.
    ("cln-del",      _CLNP + _CLNE + ["DELETE 40", "LIST ."]),
    ("cln-delctl",   _CLNP + _CLNE + ["DELETE 40", "LIST"]),
    # === 3. does LIST write it? ===
    # `.` = 20; list line 40. A LIST that records what it listed reads `40 REM
    # D` back; one that does not reads `20 REM B`.
    ("cln-list",     _CLNP + _CLNE + ["LIST 40", "LIST ."]),
    # `cln-list` says that LIST writes it and cannot say what. In `LIST 40`,
    # line 40 is the argument, the low end, the high end and the only line
    # printed: four candidate rules, one reading (the shape `dlt-dot` had
    # before `dlt-dotedit`). These three walk them apart: a range separates
    # "the last line listed" (30) from "the low end" (10); a bare LIST has no
    # argument; and a LIST that prints nothing separates "what was listed"
    # from "what was asked for".
    ("cln-listrng",  _CLNP + _CLNE + ["LIST 10-30", "LIST ."]),
    ("cln-listbare", _CLNP + _CLNE + ["LIST", "LIST ."]),
    ("cln-listmiss", _CLNP + _CLNE + ["LIST 25", "LIST ."]),
    # The one that matters for the resolver's own ordering: does `LIST .`
    # resolve `.` before overwriting it? `.` = 20, so this lists 20 and 30; if
    # the write happens first the second read is 30, if last it is 20-or-30 by
    # the rule the three rows above settle.
    ("cln-dotthen",  _CLNP + _CLNE + ["LIST .-30", "LIST ."]),
    # === 4. does CLEAR reset it? ===
    # CLEAR resets the variable world; whether the editor's cell is part of
    # that world has no reason to share an answer.
    ("cln-clear",    _CLNP + _CLNE + ["CLEAR", "LIST ."]),
    # === 5. what does running leave in it? ===
    # The control for the whole run group, and not optional: every row below
    # reads `.` after re-entering line 10, so a reading of `10 A=A+1` means
    # "unchanged" only if `.` really was 10 to begin with.
    ("cln-runctl",   _CLNR + _CLNRE + ["LIST ."]),
    ("cln-run",      _CLNR + _CLNRE + ["RUN", "LIST ."]),
    ("cln-err",      _CLNX + _CLNRE + ["RUN", "LIST ."]),
    ("cln-stop",     _CLNS + _CLNRE + ["RUN", "LIST ."]),
    ("cln-cont",     _CLNS + _CLNRE + ["RUN", "CONT", "LIST ."]),
    # An error writes `.` (cln-err), and every error row so far happened in a
    # stored line. ERRLIN's measured convention is that a direct-mode error
    # files 65535, not a line number (basic/sysvars.inc `ERRLIN`), so "the
    # erroring line" is not yet a rule an implementation can write: it does
    # not say what happens when there is no line. If `.` takes 65535 too,
    # `LIST .` lists nothing.
    ("cln-direrr",   _CLNP + _CLNE + ["ERROR 7", "LIST ."]),
    # Whether a trapped error writes it, which is the case an ON ERROR program
    # hits on every pass.
    ("cln-trap",     ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4",
                      "50 RESUME NEXT", "10 ON ERROR GOTO 50", "RUN", "LIST ."]),
    # `cln-trap` reads the handler's line (50), not the erroring line (20)
    # that `cln-err` read, and two rules predict that. Either (H1) a trapped
    # error records where control went, or (H2) `ON ERROR GOTO 50` writes `.`
    # when it resolves its target line, so that a line-number lookup is a
    # writer and this has nothing to do with errors. A row with two candidate
    # causes measures neither, so these separate them: `cln-onerr` arms a
    # handler and never errors (H2 says 50, H1 says 10 unchanged), and
    # `cln-goto` takes an ordinary branch with no handler and no error (H2
    # says 40, H1 says 10).
    ("cln-onerr",    ["10 ON ERROR GOTO 50", "20 A=A+2", "50 END",
                      "10 ON ERROR GOTO 50", "RUN", "LIST ."]),
    ("cln-goto",     ["10 A=1", "20 GOTO 40", "30 A=3", "40 END",
                      "10 A=1", "RUN", "LIST ."]),
    # Whether it is entering the handler or RESUME leaving it. `cln-trap` does
    # both; this one only enters.
    ("cln-trapend",  ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4",
                      "50 END", "10 ON ERROR GOTO 50", "RUN", "LIST ."]),
    ("cln-reslin",   ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4",
                      "50 RESUME 30", "10 ON ERROR GOTO 50", "RUN", "LIST ."]),
    ("cln-res15",    ["10 ON ERROR GOTO 15", "15 RESUME NEXT", "20 ERROR 7",
                      "30 A=A+4", "10 ON ERROR GOTO 15", "RUN", "LIST ."]),
    ("cln-resend",   ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4:END",
                      "50 RESUME NEXT", "10 ON ERROR GOTO 50", "RUN", "LIST ."]),
    # === 6. `.` in every argument position, not just alone ===
    # All with `.` = 20. A resolver that answers only the bare `LIST .` form
    # is a rule one position wide.
    ("cln-lo",       _CLNP + _CLNE + ["LIST .-"]),
    ("cln-hi",       _CLNP + _CLNE + ["LIST -."]),
    ("cln-both",     _CLNP + _CLNE + ["LIST .-."]),
    ("cln-lonum",    _CLNP + _CLNE + ["LIST .-30"]),
    ("cln-numhi",    _CLNP + _CLNE + ["LIST 10-."]),
    # lo > hi. LIST has no reversal rule (spec R-LS3), so this should list
    # nothing and not complain, but only if `.` resolved at all.
    ("cln-rev",      _CLNP + _CLNE + ["LIST 30-."]),
    # ...and with the blanks the editor stores verbatim around it.
    ("cln-blank",    _CLNP + _CLNE + ["LIST . -30"]),
    # === 7. the cold machine ===
    # Not vacuous, and not a measurement of the value either. On a cold
    # machine the program is necessarily empty, so no value of `.` can change
    # what is listed. What these two settle is that `LIST .` cold is not a
    # refusal: an error message would land in the tail, as `lst-comma` proved
    # this readout can see. The value itself is bounded, not measured; see
    # `cle-cold*` for the error-class half.
    ("cln-cold",     ["LIST ."]),
    ("cln-coldctl",  ["LIST 10"]),
]

CLE = [
    # The ERR control: `LIST .` on a program where `.` resolves. Without it a
    # 0 below means nothing (`dlt-errctl`: RUN preserves ERR).
    ("cle-ctl",      _CLNP + _CLNE + ["LIST .", 'PRINT"[";ERR;"]"']),
    # --- the cold machine's error class ---
    # If `.` cold is simply 0 these three agree; if it is a refusal or a
    # different number, `cle-cold`/`cle-colddel` part company with their
    # comparators. That is a bound on the cold value, not a reading of it.
    ("cle-cold",     ["LIST .", 'PRINT"[";ERR;"]"']),
    ("cle-coldlist", ["LIST 0", 'PRINT"[";ERR;"]"']),
    ("cle-colddel",  ["DELETE .", 'PRINT"[";ERR;"]"']),
    ("cle-colddel0", ["DELETE 0", 'PRINT"[";ERR;"]"']),
    # --- DELETE, `.` in every position (the bitmask readout) ---
    # `.` = 20 throughout. A is the sum of the surviving lines' bits, so the
    # answer names the set that survived, which no listing row can do for
    # DELETE (it prints nothing).
    ("cle-dctl",     _CLND + _CLNDE + ["RUN", 'PRINT"[";A;ERR;"]"']),
    ("cle-donly",    _CLND + _CLNDE + ["DELETE .", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("cle-dlo",      _CLND + _CLNDE + ["DELETE .-40", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("cle-dhi",      _CLND + _CLNDE + ["DELETE 10-.", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("cle-dboth",    _CLND + _CLNDE + ["DELETE .-.", "RUN", 'PRINT"[";A;ERR;"]"']),
    # lo > hi through a `.`: for DELETE this is a rule (ERR 5), unlike LIST.
    ("cle-drev",     _CLND + _CLNDE + ["DELETE 30-.", "RUN", 'PRINT"[";A;ERR;"]"']),
    # Does "the high end must name a stored line exactly" apply to a
    # `.`-resolved end? Line 20 is deleted first, so `.` (if DELETE leaves it
    # at 20) names a line that is gone. Compound: it reads that rule only if
    # `cln-del` says DELETE does not rewrite `.`; score it against `cln-del`,
    # not alone.
    ("cle-dgone",    _CLND + _CLNDE + ["DELETE 20", "DELETE 10-.", "RUN",
                                       'PRINT"[";A;ERR;"]"']),
]

# --- the `clp` battery: the same question asked of the published cell ---
# The published work area names this variable: `DOT`, `$F6B5`, 2 bytes, "line
# number of last used (changed, listed, added) line" (C-BIOS `systemvars.asm`,
# the allowed source the sysvar denominator is generated from;
# docs/allowed-sources.md "Tooling / project-internal", rated B/Conditional
# for published sysvar addresses). It sits between two cells zerobas already
# holds at their published addresses (ERRLIN `$F6B3`, ONELIN `$F6B9`).
#
# A PEEK makes the cold machine measurable, which `LIST .` never could: on a
# cold machine the program is empty, so `LIST .` prints nothing whatever `.`
# holds. But a PEEK reads a cell, not the language; it is evidence about `.`
# only where it agrees with the behavioural row asking the same question, so
# every `clp` row has a `cln`/`cle` twin. If they disagree, `$F6B5` is not
# what `.` resolves and the battery measures the wrong byte.
#
# The readout is two typed lines. `PRINT"[";PEEK(&HF6B5);PEEK(&HF6B6);"]"` is
# 38 characters, inside the 40-byte KEYBUF cap, but the screen puts a
# two-column margin in front of everything (see echo_missing() below), so the
# closing `"` wrapped onto the next row and `result_span_after_echo` returned
# `<none>` on vg8020 and zb. The value was on screen all along (`[ 0  0 ]`);
# only the reader lost it. Had cf3300 wrapped too, all three sides would have
# read `<none>` and reported agreement on nothing: the binding limit is COLS
# minus the margin, not the KEYBUF cap. Split, the wire carries 31 and 14
# characters and the readout anchors on the short line. The intermediate `Z=`
# is direct mode, which `cln-direct` measured does not write `.`.
_CLPR = ["Z=PEEK(&HF6B5)+256*PEEK(&HF6B6)",      # 31 chars
         'PRINT"[";Z;"]"']                       # 14 chars

CLP = [
    # The cold read: the row that exists only because the cell readout exists.
    ("clp-cold",     _CLPR),
    # --- the twins of every `cln` writer row ---
    ("clp-store",    _CLNP + _CLPR),
    ("clp-edit",     _CLNP + _CLNE + _CLPR),
    ("clp-ins",      _CLNP + ["25 REM E"] + _CLPR),
    ("clp-sdel",     _CLNP + ["20"] + _CLPR),
    ("clp-direct",   _CLNP + _CLNE + ["C=1"] + _CLPR),
    ("clp-del",      _CLNP + _CLNE + ["DELETE 40"] + _CLPR),
    ("clp-list",     _CLNP + _CLNE + ["LIST 40"] + _CLPR),
    ("clp-clear",    _CLNP + _CLNE + ["CLEAR"] + _CLPR),
    # NEW is measurable here and nowhere else. After a NEW the program is
    # empty, so `LIST .` prints nothing whether NEW reset the cell or not; the
    # behavioural readout cannot ask this question.
    ("clp-new",      _CLNP + _CLNE + ["NEW"] + _CLPR),
    # --- and of every `cln` RUN row ---
    ("clp-runctl",   _CLNR + _CLNRE + _CLPR),
    ("clp-run",      _CLNR + _CLNRE + ["RUN"] + _CLPR),
    ("clp-err",      _CLNX + _CLNRE + ["RUN"] + _CLPR),
    ("clp-stop",     _CLNS + _CLNRE + ["RUN"] + _CLPR),
    ("clp-cont",     _CLNS + _CLNRE + ["RUN", "CONT"] + _CLPR),
    # --- the pub-free control ---
    # A cell may be claimed at the published address only if nothing already
    # writes it. On zerobas every row above is the same reading today (nothing
    # writes $F6B5); on the references this row says the value is `.`-shaped
    # rather than a byte something else parks there, since it PEEKs after a
    # stimulus that touches no line at all.
    ("clp-untouch",  ["C=1", "D=2"] + _CLPR),
    # the cell twins of the two error-shape rows above
    ("clp-direrr",   _CLNP + _CLNE + ["ERROR 7"] + _CLPR),
    ("clp-trap",     ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4",
                      "50 RESUME NEXT", "10 ON ERROR GOTO 50", "RUN"] + _CLPR),
    ("clp-onerr",    ["10 ON ERROR GOTO 50", "20 A=A+2", "50 END",
                      "10 ON ERROR GOTO 50", "RUN"] + _CLPR),
    ("clp-goto",     ["10 A=1", "20 GOTO 40", "30 A=3", "40 END",
                      "10 A=1", "RUN"] + _CLPR),
    ("clp-gosub",    ["10 A=1", "20 GOSUB 40", "30 END", "40 RETURN",
                      "10 A=1", "RUN"] + _CLPR),
    ("clp-trapend",  ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4",
                      "50 END", "10 ON ERROR GOTO 50", "RUN"] + _CLPR),
    # `clp-trapend` (20) against `clp-trap` (50) leaves one variable: `50 END`
    # vs `50 RESUME NEXT`, so RESUME is a writer. But 50 is both the line
    # RESUME sits in and the constant this battery used for every handler, so
    # neither is established. `clp-reslin` separates "RESUME's own line" (50)
    # from "the line it resumes to" (30); `clp-res15` moves the handler to 15
    # so a coincidental 50 cannot survive.
    ("clp-reslin",   ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4",
                      "50 RESUME 30", "10 ON ERROR GOTO 50", "RUN"] + _CLPR),
    ("clp-res15",    ["10 ON ERROR GOTO 15", "15 RESUME NEXT", "20 ERROR 7",
                      "30 A=A+4", "10 ON ERROR GOTO 15", "RUN"] + _CLPR),
    # Separates "RESUME writes `.`" from "an ERR 22 raised in the handler line
    # does"; without it every other row has two sufficient causes. In
    # `clp-trap`/`clp-reslin` the handler is line 50 and RESUME sends control
    # to line 30, which falls into line 50 again, where a second `RESUME` with
    # no error active raises ERR 22 in line 50. So the error writer produces
    # 50 by itself, and so would a RESUME writer. `:END` on line 30 stops the
    # program before line 50 can be re-entered, so only the RESUME itself
    # could write 50 here.
    #   50 -> RESUME is a writer.   20 (the erroring line) -> it is not.
    ("clp-resend",   ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+4:END",
                      "50 RESUME NEXT", "10 ON ERROR GOTO 50", "RUN"] + _CLPR),
]

# --- the `cld`, `csv` and `crf` batteries: questions the `cln`/`clp`
# batteries left as choices ---
# docs/archive/spec-basic-dotgaps.md, measured in
# docs/archive/dotgaps-msx1-characterization.md. Each was a decision taken without a
# reading:
#   `cld`  does a line-storing input (ASCII LOAD / MERGE) write `.`?  zerobas reaches
#          store_line from cload.asm, so it inherits writer (a) regardless.
#   `csv`  the ASCII-SAVE reading was one reference (cf3300; the vg8020 has no disk);
#          a cassette route gives the second, on both machines.
#   `crf`  does a refused store write `.`?  The write sits at `le_ok`, the success
#          path, deliberately: reasoned, not measured.
#
# The readout is variable-free. `clp`'s `Z=PEEK(...)` creates a variable, and
# the `crf` rows read `.` with ~150 bytes free, where the assignment itself
# raises `Out of memory`. `PRINT"[";PEEK(63157);PEEK(63158);"]"` allocates
# nothing and is 36 characters, inside the COLS(40) minus 2-column-margin cap.
# Decimal rather than `&HF6B5` purely to fit: the hex form is 39 characters
# and wraps, returning `<none>`.
_DOTRD = ['PRINT"[";PEEK(63157);PEEK(63158);"]"']

# Pre-state for every `cld` row: `.` is 60 before the load, and no line of the
# loaded program is numbered 60, so any other value below is a write.
_CLDPRE = ["60 REM Y"]
# The wait is not decoration. A cassette LOAD/SAVE runs for ~10-30 emulated
# seconds, and the harness injects one line every `step` seconds regardless;
# each __key call resets GETPNT/PUTPNT, so two lines injected while the tape
# is running collapse into one and the readout would be the line before it.
# The clock has to advance past the operation before the readout is typed.
#
# Padding with REM lines costs screen rows the 24-row display does not have:
# two rows per pad pushed the case's own payload off the top on the CF-3300,
# and `lnblank-echo` reported `MANGLED not echoed: ['60 REM Y',
# 'LOAD"CAS:DOTD"']` for rows whose values were right and stable at `--repeat
# 2`, with the row sitting exactly on the boundary so the same case passed in
# one run and failed in the next (characterization §1.4b). `@WAIT<s>`
# (omsx_repl.WAIT_PREFIX) advances the emulated timeline and types nothing:
# deterministic, free, and invisible to the echo guard because there is
# nothing to echo. The seconds below are the tape operation plus a margin; a
# LOAD must also seek past every earlier file on the shared tape.
_W_LOAD = ["@WAIT20"]     # first file on the tape (~10 s)
_W_LOAD2 = ["@WAIT35"]    # skip DOTA, then load DOTD
_W_LOAD3 = ["@WAIT50"]    # skip DOTA + DOTD, then load DOTT
_W_SAVE = ["@WAIT20"]     # an ASCII save of a 3-line program (~10 s)

CLD = [
    # Control: the tape is mounted and nothing is loaded. Inserting a
    # cassette, which the group's prologue does for every row here, writes
    # nothing by itself, so a `40` below is the LOAD and not the apparatus.
    ("cld-ctl",   _CLDPRE + _DOTRD),
    ("cld-asc",   _CLDPRE + ['LOAD"CAS:DOTA"'] + _W_LOAD + _DOTRD),
    # The only row that can tell a per-line writer from a once-at-the-end one;
    # every other row here is blind to the difference. DOTD holds the same
    # four lines in descending file order (40,30,20,10), so the last line
    # stored is 10 while the last line of the resulting program is still 40. A
    # writer that fires per stored line reads 10; one that records "the
    # program's last line" once the load finished reads 40. Both read `40` on
    # DOTA.
    ("cld-desc",  _CLDPRE + ['LOAD"CAS:DOTD"'] + _W_LOAD2 + _DOTRD),
    ("cld-mrg",   _CLDPRE + ['MERGE"CAS:DOTA"'] + _W_LOAD + _DOTRD),
    # The contrast: a tokenised tape is a block read with no line walk and no
    # store_line, so it should leave `.` alone. This is the non-writer control
    # for the battery; without it "a LOAD writes `.`" is a claim about the
    # verb, when the measurement says it is about storing lines.
    # `CLOAD` rather than `LOAD"CAS:DOTT"`, and that is measured: `LOAD"CAS:"`
    # on a $D3 tape never returns on the reference (it searches past the
    # tokenised file to the end of the tape and waits), so the obvious row is
    # a hang row (§1.2 of the characterization). zerobas answers it (its
    # header dispatch accepts $D3 too), which is a divergence in its own right
    # and filed rather than measured here; a row that hangs one side cannot
    # gate anything.
    # The name matters: a bare `CLOAD` takes the first file on the tape, DOTA,
    # the ASCII one, so the non-writer control read ` 40  0 ` on zerobas (a
    # stored program, like `cld-asc`) and would have looked for a $D3 header
    # past the end of the tape on the references. Named, it skips both ASCII
    # files and loads the tokenised one.
    ("cld-cload", _CLDPRE + ['CLOAD"DOTT"'] + _W_LOAD3 + _DOTRD),
    # the behavioural twin of `cld-asc`: `.` read as `.` rather than as a cell.
    ("cld-list",  _CLDPRE + ['LOAD"CAS:DOTA"'] + _W_LOAD + ["LIST ."]),
]

# --- the `csv` battery: the ASCII-SAVE walk, on a second reference ---
# The program's last line is 40 and the pre-state is `5 REM E`, so `.` is 5
# before the save and a `40` is the walk.
#
# The transcript has to fit the 24-row display: one row per stored program
# line and two per direct command. An earlier longer version scrolled off the
# CF-3300's screen and the echo guard reported `MANGLED not echoed: ['10 REM
# A', '20 REM B']` there and nowhere else. The values were right and stable at
# `--repeat 2`; what failed was the ability to verify the payload, and a
# delivery that cannot be verified may not gate. The `cld` rows tolerate more
# because a cassette LOAD runs long enough that most pads collapse into one
# KEYBUF write and never echo.
_CSVPROG = ["10 REM A", "40 REM D", "5 REM E"]
CSV = [
    ("csv-ctl",   _CSVPROG + _W_SAVE + _DOTRD),
    ("csv-asc",   _CSVPROG + ['SAVE"CAS:D",A'] + _W_SAVE + _DOTRD),
    # This row is not "the tokenised save" despite its shape. `SAVE"CAS:name"`
    # with no `,A` writes an $EA ASCII tape on both references (decoded off
    # the recorded WAV, characterization §3.2), so it drives the same walk
    # `,A` does and writes `.` for the same reason. It stays a separate row
    # because the statement form differs from `csv-asc`; zerobas' earlier
    # tokenised write is described at basic/save.asm@b4f5f54:12.
    ("csv-tok",   _CSVPROG + ['SAVE"CAS:E"'] + _W_SAVE + _DOTRD),
    # ...and this is the tokenised one. CSAVE writes $D3 on every side, walks
    # no lines and leaves `.` alone: the control that keeps "an ASCII save
    # writes it" from being read as "any cassette save writes it".
    ("csv-csave", _CSVPROG + ['CSAVE"F"'] + _W_SAVE + _DOTRD),
]

# --- the `dsk` battery: the same two rules over the disk device ---
# Capability-locked to cf3300 + zb: the VG-8020 has no disk at all (§1.3).
# These rows turn the characterization's cf3300-only §4 table from a doc
# reading into a gating one.
_DSKPROG = ["10 REM A", "20 REM B", "30 REM C", "40 REM D", "5 REM E"]
DSK = [
    ("dsk-ctl",     _DSKPROG + _DOTRD),
    ("dsk-savasc",  _DSKPROG + ['SAVE"A:DOTX.BAS",A'] + _DOTRD),
    ("dsk-savtok",  _DSKPROG + ['SAVE"A:DOTY.BAS"'] + _DOTRD),
    ("dsk-load",    _DSKPROG[:4] + ['SAVE"A:DOTX.BAS",A', "NEW", "60 REM Y",
                                    'LOAD"A:DOTX.BAS"'] + _DOTRD),
    ("dsk-mrg",     _DSKPROG[:4] + ['SAVE"A:DOTX.BAS",A', "NEW", "60 REM Y",
                                    'MERGE"A:DOTX.BAS"'] + _DOTRD),
]

# --- the `crf` battery: does a refused store write `.`? ---
# Two refusal shapes, and they refuse at different stages:
#
#   `crf-ovr*`  `65530 REM B` -- past the 65529 ceiling, refused with `Syntax
#               error` at the line number (lnblank-msx1-characterization §3).
#   `crf-oom*`  a line that does not fit -- refused with `Out of memory` at the
#               store, after the number has been accepted.
#
# If both wrote, the rule would be "the number typed, whatever happens next";
# if neither did, "the success path". The pair locates the write between them,
# which is what places the instruction.
#
# The shrink is two CLEARs and the second is the measurement's own apparatus.
# `CLEAR <strings>,<himem>` is the only knob that reaches the reference's
# store check; the first CLEAR lowers HIMEM to TXTTAB+1000 and the second
# spends 300 of those bytes on string space, leaving ~148 free: enough for the
# 12-byte `99 REM Z` typed before it, not for the 32-byte line that follows.
# `A` is computed from TXTTAB ($F676) rather than written as a constant
# because the CF-3300's Disk BASIC text base is not the VG-8020's. `CLEAR` is
# a measured non-writer (`cln-clear`, `clp-clear`), the only reason a row may
# use it as scaffolding.
#
# The order of the shrink and the first store is not free. With `99 REM Z`
# stored before the shrink, `CLEAR 300,A+1000` itself raises `Out of memory`,
# the shrink never happens and the "refused" line is an ordinary successful
# store (free memory reads 409 instead of 148 and `crf-oomlst` lists both
# lines). The companion row `crf-oomlst` caught that on the reference side.
_CRFSHRINK = ["A=PEEK(&HF676)+256*PEEK(&HF677)", "CLEAR 300,A+1000"]
_CRFBIG = "20 REM " + "B" * 26          # 33 typed chars -> 32 stored bytes
CRF = [
    # --- the ceiling refusal: refused at the number ---
    ("crf-ovrctl",  ["10 REM A"] + _DOTRD),
    ("crf-ovr",     ["10 REM A", "65530 REM B"] + _DOTRD),
    ("crf-huge",    ["10 REM A", "99999 REM B"] + _DOTRD),
    ("crf-ovrsay",  ["10 REM A", "65530 REM B"]),
    # --- the store refusal: refused at the memory check ---
    ("crf-oomctl",  _CRFSHRINK + ["99 REM Z"] + _DOTRD),
    ("crf-oom",     _CRFSHRINK + ["99 REM Z", _CRFBIG] + _DOTRD),
    ("crf-oomsay",  _CRFSHRINK + ["99 REM Z", _CRFBIG]),
    # The companion that makes `crf-oom` a measurement; without it the row
    # agreed on every side while measuring nothing on one of them. In the
    # pilot zerobas had 646 free bytes where both references had 148, so the
    # line zerobas was asked to refuse was stored, and the row read ` 20  0 `
    # on all three sides (docs/archive/dotgaps-msx1-characterization.md §4.2). This
    # row lists the program: only `99 REM Z` may appear, on every side, or
    # `crf-oom` is not about a refusal at all.
    ("crf-oomlst",  _CRFSHRINK + ["99 REM Z", _CRFBIG, "LIST"]),
]

# label -> the device the row needs, which decides both the openMSX plumbing
# and the group it is delivered in (one prologue per run_cases call, so a row
# needing a mounted tape may not share a call with one needing a recording
# tape).
#   "tape-load"  a read-only .cas carrying DOTA/DOTD/DOTT is inserted
#   "tape-save"  a fresh recording tape (`cassetteplayer new`) is created
#   "disk"       a throwaway copy of disk/test720.dsk in drive A
DEVICE = ({lb: "tape-load" for lb, _l in CLD}
          | {lb: "tape-save" for lb, _l in CSV}
          | {lb: "disk" for lb, _l in DSK})

# label -> the only sides it may be measured on, with a per-row reason and a
# kind. The kinds are different instructions to the runner:
#
#   "hang"        running the row on another side hangs that machine, so the row
#                 is dropped from any run that includes such a side. It gates
#                 nothing, ever, and says so.
#   "capability"  the other side simply lacks the hardware. The row runs on the
#                 sides that have it and gates across those, which is how a
#                 cf3300-only disk reading becomes a gating row. A capability-
#                 locked row left with fewer than two sides is reported as
#                 measured-but-not-gating rather than counted as a pass.
SIDE_LOCK = ({lb: (frozenset({"zb"}), "hang",
               "AUTO enters interactive line-entry and LLIST drives an "
               "unplugged LPTOUT; both HANG a reference machine (the keyword "
               "sweep already files them as crunch-only for this reason)")
              for lb, _l in KWGZ}
             | {lb: (frozenset({"cf3300", "zb"}), "capability",
                 "the VG-8020 has no disk interface, so `A:` is not a device "
                 "there; the row gates cf3300 against zerobas")
                for lb, _l in DSK})

# --- the `cnmd` battery: what the eaten characters mean ---
# Say-mode only. Storing `X5` instead of `X` + <F1> + <16> is a divergence
# worth fixing only if it changes what the machine does, and the CALL
# dispatcher matches the stored name against the extended-statement handlers
# in every slot, so a name that grew a trailing `5` is a different name.
#
# The payload aborts on purpose, so the brackets may not live on the payload
# line: an untrapped error never reaches its own ']' and `<none>` on every
# side compares equal (docs/archive/namedot-msx1-characterization.md §4). `ERR` is
# asked on the next line, in direct mode, where it prints its brackets either
# way.
#
# No `CALL FORMAT` row: it is a shipped verb that writes a disk and prompts;
# `cnm-format` pins its bytes and `diskbasic-acceptance` runs it.
CNMD = [
    ("cnmd-ctl",     ["10 CALL X", "RUN", 'PRINT"[";ERR;"]"']),   # control: a
                                            # plain unknown device name
    ("cnmd-blk",     ["10 CALL X 5", "RUN", 'PRINT"[";ERR;"]"']),
    ("cnmd-plus",    ["10 CALL X+5", "RUN", 'PRINT"[";ERR;"]"']),
    # The three rows above cannot separate the rules, and this pair is why
    # they are not the whole battery. An unknown device raises `Syntax error`
    # whether its name came out `X`, `X5` or `X 5`, so all three read the same
    # on every side: they pin that the fix does not change the error class and
    # measure nothing about the name. The only extended statement that exists
    # on either reference is `CALL FORMAT`, which writes a disk, so a row
    # reaching a live handler cannot be written (characterization §7).
    #
    # This pair asks the one reachable semantic question: does ':' still end
    # the statement? `ON ERROR` + `RESUME NEXT` resumes at the next statement,
    # so `A` reads 7 only if the ':' terminated the name scan and `A=7` is a
    # statement of its own. A widened scan that swallows ':' makes line 20 a
    # single statement and RESUME NEXT skips to line 30 with A=0. A
    # must-not-move cell: both references and zerobas terminate at ':' today.
    ("cnmd-colstmt", ["10 ON ERROR GOTO 100", "20 CALL X:A=7",
                      '30 PRINT"[";A;ERR;"]"', "100 RESUME NEXT", "RUN"]),
    ("cnmd-colctl",  ["10 ON ERROR GOTO 100", "20 A=0:A=7",
                      '30 PRINT"[";A;ERR;"]"', "100 RESUME NEXT", "RUN"]),
]

# --- the `lnld` battery: what a line-number list means, not what it stores
# ---
# Say-mode only; the byte gloss cannot substitute. Two extra $0E bytes in a
# stored line are a divergence worth fixing only if the executor reads them,
# and the trap parsers (ON KEY/ON STRIG GOSUB) walk a crunched list looking
# for exactly that byte: emitting more or fewer than today can run them off
# the end of their list. These rows ask which $0E the machine honours.
#
# Every payload prints brackets, and `ERR` is why they can. A payload whose
# statement aborts never reaches its own ']', so the behaviour under test
# destroys the reading and `<none>` on every side compares equal
# (docs/archive/namedot-msx1-characterization.md §4). The target lines record where
# the branch landed in A and the trailing PRINT reads A and ERR together, so
# one bracket span carries both "which line ran" and "did it abort".
LNLD = [
    # Which $0E does GOTO honour, the first or the last?
    ("lnld-goto",    ["10 GOTO 30.40", "30 A=30:END", "40 A=40:END", "RUN",
                      'PRINT"[";A;ERR;"]"']),
    ("lnld-ctl",     ["10 GOTO 30", "30 A=30:END", "40 A=40:END", "RUN",
                      'PRINT"[";A;ERR;"]"']),   # control: no dot -> 30, ERR 0
    # These two are the pair that answers it. If only the first reference is
    # honoured, a missing second target is harmless (30, ERR 0) and a missing
    # first one aborts (0, ERR 8 = Undefined line number). If the last is
    # honoured the two readings swap. Either row alone is ambiguous.
    ("lnld-und2",    ["10 GOTO 30.99", "30 A=30:END", "RUN",
                      'PRINT"[";A;ERR;"]"']),   # second target does not exist
    ("lnld-und1",    ["10 GOTO 99.30", "30 A=30:END", "RUN",
                      'PRINT"[";A;ERR;"]"']),   # first target does not exist
    # Does the '.' make a new list slot? ON 2 GOTO picks the second entry, so
    # under "the dot separates entries" this lands on 40 and under "commas
    # only" on 50. The most decisive row in the battery.
    ("lnld-on",      ["10 ON 2 GOTO 30.40,50", "30 A=30:END", "40 A=40:END",
                      "50 A=50:END", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("lnld-onctl",   ["10 ON 2 GOTO 30,50", "30 A=30:END", "40 A=40:END",
                      "50 A=50:END", "RUN", 'PRINT"[";A;ERR;"]"']),  # control: 50
]

# --- the `err` battery: which error class a rejected line number raises ---
# Say-mode only. These rows read the screen, not the stored line, so they
# cannot share the measurement run, and their claim is what `PRINT ERR` reads
# afterwards. The refusal happens at line entry, not during RUN, so a handler
# cannot see it and asking afterwards is the only readout (the same reasoning
# as basic_probe_linemax.py's `code` battery). `err-ctl` pins what ERR reads
# when no error happened, so the reject row's value is a difference and not a
# number floating on its own.
ERRB = [
    ("err-over",     ["65530 REMX", 'PRINT"[";ERR;"]"']),
    ("err-ctl",      ["65529 REMX", 'PRINT"[";ERR;"]"']),
]
# --- the `lnrt` battery: what `RETURN <line>` does ---
# Say-mode only: `40 RETURN 30` already crunches byte-exactly to `<8E>
# <0E><1E><00>` on all three sides; the question is where control went and
# what was left on the GOSUB stack.
#
# Target lines accumulate (`A=A+n`) instead of assigning: with `A=20` /
# `A=30`, "never branched" and "branched, then came back through the caller"
# read the same ` 20  0 `. Accumulating gives each path its own number: 20 =
# never branched, 30 = branched and stopped, 50 = branched and the frame was
# still there.
#
# The walk covers every way the statement is reached:
#   the argument -- absent (ctl), present, blank-separated, 0, an expression, a
#                   missing line, trailing statements;
#   the stack    -- no frame, one frame, two (pops one or all?), and whether a
#                   failed branch pops;
#   the context  -- run mode, direct mode, inside an ON ERROR handler (what
#                   MS-BASIC documents `RETURN <line>` for).
LNRT = [
    # -- Controls. Each reads a value a subject row must change, and each can
    # move its own subject: break bare RETURN and `lnrt-ctl` goes red; break
    # the empty-stack check and `lnrt-nogosctl` goes red; break find_line and
    # `lnrt-undctl` goes red.
    ("lnrt-ctl",      ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:END",
                       "40 RETURN", "RUN", 'PRINT"[";A;ERR;"]"']),
    ("lnrt-nogosctl", ["10 RETURN", "20 A=A+20:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),      # RETURN without GOSUB = ERR 3
    ("lnrt-undctl",   ["10 GOSUB 99", "20 A=A+20:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),      # undefined line = ERR 8, via
                                                    # GOSUB's own find_line
    # -- The subject: does the branch happen at all?
    ("lnrt-line",     ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:END",
                       "40 RETURN 30", "RUN", 'PRINT"[";A;ERR;"]"']),
    # Backwards, to a line before the GOSUB: separates "branch" from "fall to
    # the next line" and from a forward-only search. `1 GOTO 10` makes line 5
    # reachable only by the branch; without it RUN enters at line 5 and ends
    # before reaching the GOSUB, so the row agrees on all sides because
    # nothing under test ran.
    ("lnrt-back",     ["1 GOTO 10", "5 A=A+5:END", "10 GOSUB 40",
                       "20 A=A+20:END", "40 RETURN 5", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # Bare RETURN with a further statement on its line: the terminator that is
    # not end-of-line. It must stay a bare RETURN (27 would mean the trailing
    # statement ran; ERR 2 would mean the ':' was read as an argument).
    ("lnrt-bcolon",   ["10 GOSUB 40", "20 A=A+20:END", "40 RETURN:A=A+7", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # -- The stack. Three-way readings, no two paths share a number.
    #   pop  : 30 then RETURN on an empty stack  -> ` 30  3 `
    #   nopop: 30 then RETURN through the frame  -> ` 50  0 `
    #   none : never branched                    -> ` 20  0 `
    ("lnrt-pop",      ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:RETURN",
                       "40 RETURN 30", "RUN", 'PRINT"[";A;ERR;"]"']),
    # With line 40 as a bare `GOSUB 60`, "popped one and branched to 30, then
    # RETURNed through the outer frame" and "never branched, resumed after
    # GOSUB 60 and fell into line 50" both land on ` 50  0 `, a row with two
    # candidate causes. `:A=A+7:END` on line 40 gives the not-branched history
    # its own arithmetic and terminator:
    #   pops one : +30, RETURN through the outer frame -> line 20 -> ` 50  0 `
    #   pops all : +30, RETURN on an empty stack       -> ` 30  3 `
    #   pops none: never branched, resumes on line 40  -> ` 7  0 `
    ("lnrt-depth",    ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:RETURN",
                       "40 GOSUB 60:A=A+7:END", "60 RETURN 30", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    ("lnrt-nogos",    ["10 RETURN 30", "20 A=A+20:END", "30 A=A+30:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),      # a branch with no frame to pop
    # -- Which check comes first, the empty stack or the argument?
    # `lnrt-nogos` cannot say: its line 30 exists and its argument is well
    # formed, so "pop first" and "parse first" both end at ERR 3. These two
    # separate them, and decide the implementation's order, not just its
    # outcome:
    #   ERR 3 -> the stack is checked before the argument is looked at
    #   ERR 2 / ERR 8 -> the argument is parsed and resolved first
    ("lnrt-nogosbad", ["10 B=1:RETURN B", "20 A=A+20:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    ("lnrt-nogosund", ["10 RETURN 99", "20 A=A+20:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # -- A failed branch. `lnrt-undef` says which error; `lnrt-undefp` says
    # whether the frame was popped before the failure, by asking a handler to
    # RETURN through it. Handler entry pushes no frame on MS-BASIC, so:
    #   frame survived : handler RETURNs to line 30 -> A = 3+50, ERR 8
    #   frame popped   : handler RETURNs on empty   -> ERR 3 inside a handler
    ("lnrt-undef",    ["10 GOSUB 40", "20 A=A+20:END", "40 RETURN 99", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    ("lnrt-undefp",   ["10 ON ERROR GOTO 50", "20 GOSUB 40", "30 A=A+3:END",
                       "40 RETURN 99", "50 A=A+50:RETURN", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # The same question for the syntax error, which may be a different answer
    # in a different implementation. The cheapest correct branch pops the
    # frame and hands the cursor to GOTO's own parser, which pops on ERR 2 as
    # well as ERR 8; a version that checks for `$0E` itself pops on neither.
    # This row decides which is faithful instead of which is cheaper.
    #   frame survived : handler RETURNs to line 30 -> A = 3+50, ERR 2
    #   frame popped   : handler RETURNs on empty   -> A = 50,   ERR 3
    ("lnrt-varp",     ["10 ON ERROR GOTO 50", "20 GOSUB 40", "30 A=A+3:END",
                       "40 B=1:RETURN B", "50 A=A+50:RETURN", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # -- The argument's own space.
    ("lnrt-zero",     ["10 GOSUB 40", "20 A=A+20:END", "40 RETURN 0", "RUN",
                       'PRINT"[";A;ERR;"]"']),      # is 0 a line, or "no argument"?
    ("lnrt-blank",    ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:END",
                       "40 RETURN 3 0", "RUN", 'PRINT"[";A;ERR;"]"']),
                                                    # blanks inside a line
                                                    # number are skipped -> 30
    ("lnrt-var",      ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:END",
                       "40 B=30:RETURN B", "RUN", 'PRINT"[";A;ERR;"]"']),
                                                    # not a $0E: an expression
    ("lnrt-trail",    ["10 GOSUB 40", "20 A=A+20:END", "30 A=A+30:END",
                       "40 RETURN 30:A=A+7", "RUN", 'PRINT"[";A;ERR;"]"']),
    # -- Which line is the error attributed to? The cheapest implementation of
    # the branch pops the frame first, and the pop writes CURLINE := the
    # caller's line; if it then errors, the error is filed against the caller.
    # These rows read ERL, so a correct outcome reached with a corrupted
    # CURLINE cannot pass. `lnrt-erlctl` pins what ERL reads for an ordinary
    # error on the same line 40, so the two subject rows are a difference and
    # not a number floating on its own.
    ("lnrt-erlctl",   ["10 ON ERROR GOTO 50", "20 GOSUB 40", "30 END",
                       "40 ERROR 7", "50 A=ERL:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    ("lnrt-erlund",   ["10 ON ERROR GOTO 50", "20 GOSUB 40", "30 END",
                       "40 RETURN 99", "50 A=ERL:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    ("lnrt-erlvar",   ["10 ON ERROR GOTO 50", "20 GOSUB 40", "30 END",
                       "40 B=1:RETURN B", "50 A=ERL:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # -- The context. `RETURN <line>` out of an ON ERROR handler is the shape
    # MS-BASIC documents the feature for, and the handler is entered without a
    # GOSUB frame, so this is `lnrt-nogos` in the one context where it is
    # supposed to work. `lnrt-onerrctl` runs the identical program with RESUME
    # 70, which works, so ` 120 ` is a value the instrument is known to read.
    ("lnrt-onerrctl", ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+3:END",
                       "50 A=A+50:RESUME 70", "70 A=A+70:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    ("lnrt-onerr",    ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 A=A+3:END",
                       "50 A=A+50:RETURN 70", "70 A=A+70:END", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # Does leaving a handler by RETURN <line> re-arm error trapping (as RESUME
    # does)? The handler counts its own entries and stops at two, so neither
    # answer can loop:
    #   re-armed     : ERROR 9 traps again -> A = 2
    #   still inside : ERROR 9 is fatal    -> A = 1, ERR 9
    ("lnrt-retrap",   ["10 ON ERROR GOTO 50", "20 ERROR 7", "30 END",
                       "50 A=A+1:IF A=2 THEN END", "60 RETURN 70",
                       "70 ERROR 9", "80 END", "RUN", 'PRINT"[";A;ERR;"]"']),
    # Direct mode: typed at the prompt, with the target line present.
    ("lnrt-dir",      ["10 A=A+10:END", "30 A=A+30:END", "RETURN 30",
                       'PRINT"[";A;ERR;"]"']),
    # Aimed at the implementation's own justification, not its behaviour.
    # zerobas' ex_return pushes the token cursor before the empty-stack check
    # and does not pop it on the ERR-3 arm, deliberately: raise_error's two
    # exits both reset SP from SAVSTK, so the byte a `pop hl` would cost buys
    # nothing (docs/archive/spec-basic-retln.md §4). That argument is a claim, and one
    # RETURN-without-GOSUB cannot test it: two stray bytes are invisible. Two
    # hundred of them are 400 bytes of stack, which is not. If the reasoning
    # is wrong this row does not read a different number, it takes the machine
    # down.
    # The row is driven by a counter and a branch, not a `FOR` loop: `20 FOR
    # I=1 TO 200:RETURN:NEXT` read ` 203  0 ` on zerobas and ` 5  0 ` on both
    # references, which is the separate divergence `lnrt-forret`, not a stack
    # leak.
    ("lnrt-leak",     ["10 ON ERROR GOTO 50", "20 A=A+1:IF A>200 THEN 30",
                       "25 RETURN", "30 A=A+3:END", "50 RESUME 20", "RUN",
                       'PRINT"[";A;ERR;"]"']),
    # Out of scope but found by this apparatus, and pinned so it cannot be
    # forgotten. MS-BASIC's RETURN discards the FOR entries it walks past
    # looking for a GOSUB frame, and with no GOSUB frame at all that means the
    # open FOR. An ordinary error trap is not the variable: `lnrt-forerr` is
    # the identical program with `ERROR 7` in place of `RETURN` and reads `
    # 103  0  4 ` on all three sides (the FOR frame survives). zerobas keeps
    # FOR and GOSUB on separate RAM stacks, so nothing is walked past and the
    # loop survives. Architectural, unrelated to `RETURN <line>`, filed in
    # TODO.md.
    #   refs   : RETURN traps (A=1), RESUME NEXT lands on NEXT, which is now
    #            NEXT-without-FOR and traps too (A=2), and that resume falls into
    #            line 30 -> ` 102  0  1 `
    #   zerobas: three iterations -> ` 103  0  4 `
    ("lnrt-forret",   ["10 ON ERROR GOTO 50", "20 FOR I=1 TO 3:RETURN:NEXT",
                       "30 A=A+100:END", "50 A=A+1:RESUME NEXT", "RUN",
                       'PRINT"[";A;ERR;I;"]"']),
    # The control: one variable changes (`ERROR 7` for `RETURN`) and the
    # divergence vanishes.
    ("lnrt-forerr",   ["10 ON ERROR GOTO 50", "20 FOR I=1 TO 3:ERROR 7:NEXT",
                       "30 A=A+100:END", "50 A=A+1:RESUME NEXT", "RUN",
                       'PRINT"[";A;ERR;I;"]"']),
    # --- the denominator `lnrt-forret` never had ---
    # `lnrt-forret` measures one corner of the rule "RETURN discards the FOR
    # entries it walks past looking for a GOSUB frame": the corner with no
    # GOSUB frame at all. That single row cannot distinguish the rule from a
    # much narrower one ("a RETURN that finds no frame clears the FOR stack"),
    # and the two prescribe different code. These three put a real GOSUB frame
    # underneath.
    #
    # Predictions, written before the run:
    #   lnrt-forgsb   refs ` 1  0  7 `  zb ` 1  0  8 `
    #   lnrt-forgctl  all three ` 0  0  3 `   <- green control
    #   lnrt-forgdeep refs ` 1  0  7  4 `  zb ` 1  0  8  4 `
    #
    # The discriminator is `I`, not `A`. Both sides trap exactly once and read
    # A=1; what separates them is whether the NEXT on line 30 found a live
    # frame (I steps to 8) or none (I stays at the FOR's initial 7). A row
    # scored on the error count would agree on both sides and read as green.
    ("lnrt-forgsb",   ["10 ON ERROR GOTO 90", "20 GOSUB 200", "30 NEXT I",
                       "40 END", "90 A=A+1:RESUME NEXT", "200 FOR I=7 TO 9",
                       "210 RETURN", "220 GOTO 40", "RUN",
                       'PRINT"[";A;ERR;I;"]"']),
    # The green control: the FOR is opened before the GOSUB, so the RETURN
    # finds its frame with nothing above it and has nothing to walk past. If
    # this row ever diverges, the rule under test is not "discards what it
    # walks past" but something that damages an unrelated FOR, and the fix
    # would be wrong.
    ("lnrt-forgctl",  ["10 ON ERROR GOTO 90", "20 FOR I=1 TO 2", "30 GOSUB 200",
                       "40 NEXT I", "50 END", "90 A=A+1:RESUME NEXT",
                       "200 RETURN", "RUN",
                       'PRINT"[";A;ERR;I;"]"']),
    # Two frames above the GOSUB frame: "entries", plural, is part of the rule
    # and one frame cannot test it.
    ("lnrt-forgdeep", ["10 ON ERROR GOTO 90", "20 GOSUB 200", "30 NEXT I",
                       "40 END", "90 A=A+1:RESUME NEXT", "200 FOR I=7 TO 9",
                       "205 FOR J=4 TO 6", "210 RETURN", "220 GOTO 40", "RUN",
                       'PRINT"[";A;ERR;I;J;"]"']),
    # `RETURN <line>` is a second route through the same pop, and a fix sited
    # in `ret_frame` changes it whether or not anyone measured it. This arm
    # pops the frame before it parses (docs/archive/spec-basic-retln.md), so it walks
    # the same entries, but nothing had put a FOR above that frame.
    # Prediction: refs ` 1  0  7 `, zb ` 1  0  8 ` (the `lnrt-forgsb` shape).
    ("lnrt-forgline", ["10 ON ERROR GOTO 90", "20 GOSUB 200", "30 NEXT I",
                       "40 END", "90 A=A+1:RESUME NEXT", "200 FOR I=7 TO 9",
                       "210 RETURN 30", "220 GOTO 40", "RUN",
                       'PRINT"[";A;ERR;I;"]"']),
]

# Rows whose reading is `screen_tail` (the rows the machine printed between
# the command echo and the closing prompt) rather than the bracket span. The
# `lst` battery's subject is a set of lines, which no single bracketed value
# can carry, and say() is blind to a listing (see LST's header). TAIL_ONLY is
# a subset of SAY_ONLY: these rows read the screen, so they need all the
# isolation and filtering SAY_ONLY arranges; only the final decode differs.
#
# `lse-dotedit` lives in the `lse` battery but reads a listing, so it is named
# here. The batteries are split by question (which lines / which ERR) and the
# readout follows the question, not the label prefix: handing a listing to the
# bracket-span reader returns `<none>`, a value that also means "no reading"
# and compares equal on every side.
# The whole `cln` battery is tail and the whole `cle` battery is not, split by
# readout: every `cln` row's last typed line is a `LIST` (a set of lines),
# every `cle` row's a `PRINT"[";...;"]"` (one bracketed value).
TAIL_ONLY = ({lb for lb, _l in LST + CLN} | {"lse-dotedit"}
             # Rows whose answer is a listing or an error message rather than
             # a bracketed value: the `cln`/`cle` readout split, applied per
             # row.
             | {"cld-list", "crf-ovrsay", "crf-oomsay", "crf-oomlst"})

SAY_ONLY = {lb for lb, _l in ERRB + DIRB + DOTD + LNLD + CNMD + LNRD + KWGD
            + KWGZ + LNRT + DLT + LSE + CLE + CLP + CLD + CSV + DSK + CRF} | TAIL_ONLY

CASES = (NUM + BODY + LIT + DEC + EXP + EXPK + EXPW + EXPB + NAM + DOT + REF + LNL + CNM
         + LNR + LNRX + LNR2 + LNV + LNV2 + LNA
         + ERRB + DIRB + DOTD + LNLD + CNMD + LNRD + KWGD + KWGZ + LNRT + DLT
         + LST + LSE + CLN + CLE + CLP + CLD + CSV + DSK + CRF)

# Rows measured and reported but never gating. Each diverges for a reason the
# defect it sits beside does not own, so counting it would credit or blame the
# wrong cause. The `lnrx` rows diverge because the word is absent from
# kwtable.inc and would still diverge with the $0E arm perfect; a row that can
# diverge for two reasons measures neither.
#
# `lnrx-lprint`, `lnrx-lpos` (docs/archive/spec-basic-lptverb.md), `lnrx-lfiles`
# (docs/archive/spec-basic-lfiles.md), `lnr-defint` and
# `lnrx-defsng`/`-defdbl`/`-defstr` (basic/kwtable.inc rows, basic/usr.asm
# `ex_deftype`) graduated to gating rows once their keywords got real tokens.
# `lnrx-fn` stays because DEF FN has no token here. `lnrx-wait` (`WAIT 10`
# stored verbatim) is a load-bearing control: it must keep diverging, and
# agreement there would mean entries were added that no spec authorises.
#
# A row whose divergence has been fixed graduates by being deleted from this
# literal, never by prose about it. A graduation stated in a spec, a commit
# message and a comment but never made here left two rows agreeing and gating
# nothing for a whole slice, because the verdict loop's `if label not in
# INFORMATIONAL` is what decides whether a row counts.
INFORMATIONAL = {"num-tab", "dec-eol", "dec-eolctl",
                 # the tokenless words that do not arm on the reference either
                 "lnrx-fn",
                 "lnrx-mks", "lnrx-mkd",
                 "lnrx-cvs", "lnrx-cvd", "lnrx-dski", "lnrx-dsko",
                 "lnrx-copy", "lnrx-set", "lnrx-attr", "lnrx-ipl",
                 "lnrx-cmd", "lnrx-loc", "lnrx-wait"}
CONTROLS = {"num-plain", "num-nospace", "num-stop", "num-lead", "num-zero",
            "lit-ctl", "lit-str", "lit-rem", "ref-ctl", "ref-sp",
            "dec-ctl", "dec-hexctl", "dec-dotlead0",
            "dec-eok", "dec-edata",
            # B and W predict the same bytes for these five. The non-reserved
            # tails must keep losing their marker (rule C) or the reading "a
            # blank protects the word" is what the reds really say.
            # `expk-ifelsei` is not here: it measured red. `1` reaches the
            # exponent scan as `1.5` does, so `IF 0 THEN A=1 ELSE B=2` loses
            # its $A1 like the float line. It is a gating row and says this
            # defect has nothing to do with floats.
            "expk-nonkw", "expk-nonkwd", "expk-okdig",
            "expb-eldig", "expb-dlblk",
            "nam-ctl", "nam-eqnum", "nam-amp0",
            # F and N predict the same bytes for these.
            "dot-ctl", "dot-let", "dot-start", "dot-str", "dot-rem", "dot-data",
            "dotd-ctl",
            # E, D and A predict the same bytes for these.
            "lnl-ctl", "lnl-nokw", "lnl-colctl", "lnld-ctl", "lnld-onctl",
            # The two rows that got a digit past the CALL device-name scan:
            # '(' ends the extended-statement name and leaves the mode armed
            # (lnl-paren), so the <16> here is CALL/'_' clearing it.
            "lnl-callpar", "lnl-underpar",
            # N, S and P predict the same bytes for these. The `format` cell
            # is must-not-move and shipped, not merely agreeing.
            "cnm-ctl", "cnm-par", "cnm-thenctl", "cnm-noblk", "cnm-format",
            "cnm-uctl", "cnm-upar", "cnmd-ctl", "cnmd-colctl",
            # The six verbs that already armed, plus the token-space
            # neighbours of every arming token: a range or threshold
            # implementation of the arming rule breaks exactly these and
            # nothing else.
            "lnr-goto", "lnr-gosub", "lnr-then", "lnr-restore", "lnr-run",
            "lnr-resume",
            "lnr-if", "lnr-stop", "lnr-print", "lnr-clear", "lnr-new",
            "lnr-on", "lnr-error", "lnr-to", "lnr-err",
            # The three that cannot answer (they swallow or re-scan the rest
            # of the statement). Pinned because they agree: "unobservable" is
            # a reading and must not quietly become "armed".
            "lnr-rem", "lnr-data", "lnr-call",
            "lnr2-goto", "lnr2-nokw",
            # Values that do not reach the bound, so the split rule and the
            # old wrap predict the same bytes. `lnv-lead00` separates the
            # split rule from a digit-count rule: eight digits, no split.
            "lnv-d1", "lnv-d2", "lnv-d3", "lnv-d4", "lnv-d5",
            "lnv-b28", "lnv-b29", "lnv-zero", "lnv-lead0", "lnv-lead00",
            "lnv2-blk29",
            # Say-mode: `lnrd-erl` is the load-bearing one. It is green before
            # arming ERL and is the row that rule exists for: arming ERL
            # without ev_f's $0E arm puts a $0E where the evaluator has none.
            "lnrd-ctl", "lnrd-then", "lnrd-erlctl", "lnrd-erl", "lnrd-list",
            # Four of these are non-writer controls rather than "same bytes
            # either way" ones, each the contrast that keeps its battery's
            # positive rows from being read one word too wide: `cld-cload` (a
            # tokenised load stores no lines), `csv-csave` (a tokenised save
            # walks none), `dsk-savtok` (the same over disk). The pre-state
            # controls say the apparatus itself (a mounted tape, a `CLEAR`)
            # writes nothing.
            "cld-ctl", "cld-cload", "csv-ctl", "csv-csave",
            "dsk-ctl", "dsk-savtok", "crf-ovrctl", "crf-oomctl"}

# --- KNOWN_DIVERGE: empty ---
# An entry records what zerobas actually reads for a row it knowingly diverges
# on; the row passes only while it keeps diverging in exactly that way. Fix
# the behaviour and the entry stops matching, the gate goes red, and the entry
# is retired by deleting it (never by updating it, which would keep
# suppressing the row). Every cohort that sat here retired that way and none
# rotted: the `lit-` rows, `dec-expbad*` (docs/archive/spec-basic-expbad.md),
# `nam-dot` (docs/archive/spec-basic-namedot.md), `dot-goto`
# (docs/archive/spec-basic-lnlist.md), the `lnl-` rows (docs/archive/spec-basic-cname.md), the
# `lnrx-`/`ref-` rows for DELETE/AUTO/RENUM/LLIST
# (docs/archive/lnref-msx1-characterization.md §1), `lnrd-return`
# (docs/archive/spec-basic-retln.md), `kwgd-delete` (docs/archive/spec-basic-delete.md) and
# `kwgd-renum` (docs/archive/spec-basic-editverb.md).
#
# The set is empty: every gating row agrees with both references. Adding an
# entry is how a known divergence stays measurable; leaving one in after it
# agrees is how an allowlist rots.
#
# What the cohorts showed:
#   * A divergence that persists with the blank removed (`dec-expbad0`) does
#     not belong to the blank rule; closing it there would close an item on
#     another defect's measurement.
#   * One row cannot tell rules apart. `dot-goto` was filed as "a '.' does not
#     end a line-number list", but after a branch keyword every digit run is a
#     $0E reference (`1+5`, `1;5`, `1\5`; `1.5.7` carries three). The `lnl-`
#     rows were filed as "the scan stops short", and the real boundary is the
#     ASCII range $21..$2F (docs/archive/cname-msx1-characterization.md §2): `+ - * /`
#     are dropped while `; < = > ? @ [ \ ] ^ _ ` ~` are kept, so no property
#     of the operator separates them. A pin keeps such a row measurable until
#     a battery can.
#   * Pinning the rows for DELETE/AUTO/RENUM/LLIST (which arm line-number mode
#     on both references while zerobas had no kwtable.inc entry) to zerobas'
#     exact bytes meant that adding the keywords without their arming bytes
#     could not pass quietly.
KNOWN_DIVERGE = {
    # Retired entries (each deleted rather than updated):
    #   * `lnrt-forret` was pinned to zerobas' ` 103  0  4 ` against the
    #     references' ` 102  0  1 `. The GOSUB frame now records FSP and
    #     RETURN truncates the FOR stack back to it (basic/program.asm
    #     gosub_push / ret_frame; the no-frame arm clears it), so all three
    #     sides read ` 102  0  1 `. Its no-frame corner could not have
    #     specified the fix: four rows with a real frame underneath
    #     (lnrt-forgsb/-forgctl/-forgdeep/-forgline) had to be measured first.
    #     Its control `lnrt-forerr` stays green: an ordinary error trap is not
    #     what discards the frame, `RETURN` is.
    #   * `csv-tok`: `SAVE"CAS:name"` without `,A` wrote a tokenised tape on
    #     zerobas and an ASCII one on the references, so only the reference's
    #     walk moved `.`. basic/save.asm now writes ASCII
    #     (docs/archive/spec-basic-cassave.md) and the row went green with no `.`
    #     change, as predicted.
    #   * `crf-oomsay`, `crf-oomlst`, `crf-oomctl`, `crf-oom`: zerobas' line
    #     store keeps STK_STORE_RESERVE (141), the VG-8020's own store edge to
    #     the byte (evidence/storeedge_s3.out), it reserves channel #0's FCB
    #     block as the references do (evidence/fcb0_full_lnblank.out@a5bdd1314; with a
    #     store reserve of 116 it had listed both lines:
    #     evidence/edge_lnblank-say.out), and STK_EVAL_RESERVE dropped 128
    #     -> 84, measured (evidence/lnblanksay_r84.out@a5bdd1314), so all four agree.
    #     The rule `crf-oom` is about is also gated by tests/test_program.py.

    #   * `dlt-dot`, `dlt-dotedit`, `lst-dot`, `lse-dotedit` were pinned at `
    #     15  2 ` and `Syntax error` (the trailing-junk rule answering a `$2E`
    #     the verb did not know). `.` is now resolved in ldr_num, the one
    #     place DELETE and LIST read a line number from, so all four read the
    #     references' values (` 7  0 `, ` 13  0 `, `40 REM D`, `20 REM B`).
    #     The pin was load-bearing: dropping the `cp '.'` arm puts all four
    #     back at their pinned values (docs/archive/spec-basic-dotline.md §1).
    #   * `lst-comma`: the error class agreed (` 2 `) and only the message
    #     capitalisation differed (`syntax error` vs `Syntax error`); the
    #     lowercase house style was withdrawn tree-wide
    #     (docs/archive/spec-basic-msgexact.md) and the row is simply green. It was
    #     the first row here to read an error message rather than a code.
}


def battery(label):
    return label.split("-")[0]


# --- decoding ----------------------------------------------------------------
def gloss(b: bytes) -> str:
    """Body bytes -> a readable string: printable ASCII verbatim, everything else
    as <XX>. Byte-exact and legible, so a characterization table can be read
    without a token decoder."""
    return "".join(chr(x) if 0x20 <= x < 0x7F else f"<{x:02X}>" for x in b)


def decode(hexstr):
    """One capture -> its reading. Four distinct values, never folded together:

      None                       -> NOCAPTURE: the run never produced a capture.
                                    Fatal: two sides that both failed compare
                                    equal and would print `agree`.
      "REFUSED (empty program)"  -> the line was rejected on entry. A behaviour.
      "RUNT ..."                 -> a stored line too short to have a header.
      "line N | body"            -> the reading.

    The 2-byte link is dropped: it is an absolute address and the CF-3300's
    text base is not the VG-8020's."""
    if hexstr is None:
        return "NOCAPTURE"
    if hexstr == "":
        return "REFUSED (empty program)"
    b = bytes.fromhex(hexstr)
    if len(b) < 5:
        return f"RUNT {b.hex()}"
    lineno = b[2] | (b[3] << 8)
    body = b[4:]
    if body and body[-1] == 0:          # the line terminator, not a value byte:
        body = body[:-1]                # the link fixed the extent for us
    return f"line {lineno} | {gloss(body)}"


# `<NO ECHO>` is described as fatal, so it must be in this list: only these
# prefixes are refused, and three sides that all lost the echo row would
# otherwise compare equal and report agreement (the `nam` shape through a
# second sentinel).
BAD = ("NOCAPTURE", "UNSTABLE", "<NO ECHO>")


def is_bad(v) -> bool:
    return any(v.startswith(p) for p in BAD)


# --- a SAY_ONLY row's reading, with the span reader's reason kept ---
# `result_span_after_echo` returns None for four situations, and folding them
# into one `<none>` compares equal on every side. So: no capture -> NOCAPTURE
# and no echo row -> `<NO ECHO>` (both refused by is_bad); no bracket and an
# unterminated one stay readings (a side that aborts where the others print is
# a real divergence) but carry their reason, and a row where no side has a
# reading is refused below as blind.
NO_READING = "<none"


def say_span(raw, cmdline):
    if raw is None:
        return "NOCAPTURE"
    why = {}
    got = omsx_repl.result_span_after_echo(raw, cmdline, why)
    if got is not None:
        return got
    r = why.get("reason", "")
    if "echo row" in r:
        return "<NO ECHO>"
    # key on the reason's own distinguishing phrase: the no-'[' text also
    # contains "aborted" (it names both of its possible causes)
    return f"{NO_READING}: {'aborted mid-PRINT' if 'mid-PRINT' in r else 'no bracket'}>"


def blind(values) -> bool:
    """True iff every side that answered has no reading: such a row compares
    equal and would report agreement while having measured nothing."""
    return bool(values) and all(v.startswith(NO_READING) for v in values)


# --- the echo guard ---
# The standard echo guard squeezes whitespace, which would blind it to the
# only character under test. diskbasic_probe_chancost.py's echo_missing()
# collapses runs of blanks so a wrapped echo still matches; this subject is
# the blank, so `2 0 REMX` and `20 REMX` would squeeze to the same string and
# a dropped space would read as a clean echo. Blanks are compared intact.
# Nothing here is longer than 26 characters, so no echo wraps and the squeeze
# buys nothing.
#
# Not squeezing exposes the left margin: the screen puts a two-column margin
# in front of everything:
#
#     row 0: '  Ok                 '
#     row 1: '  20 REMX            '
#
# `lstrip()` is not the fix: `num-lead` types ' 20 REMX', whose leading blank
# is the measurement. So the margin is measured per capture (the narrowest
# indent on the screen, which the prompt row always supplies) and exactly that
# many columns are removed. A payload's own leading blanks survive; an
# inserted or dropped one still fails.
def echo_missing(raw, lines, prompt):
    if raw is None:
        return ["<NO CAPTURE>"]
    rows = [raw[r * omsx_repl.COLS:(r + 1) * omsx_repl.COLS].rstrip()
            for r in range(omsx_repl.ROWS)]
    live = [r for r in rows if r.strip()]
    if not live:
        return ["<BLANK SCREEN>"]
    margin = min(len(r) - len(r.lstrip(" ")) for r in live)
    seen = {r[margin:] for r in live}
    seen |= {r[len(prompt):] for r in seen if prompt and r.startswith(prompt)}
    # A `@WAIT<s>` pseudo-line types nothing (omsx_repl.is_wait): it only
    # advances the emulated clock past a tape operation. There is no echo to
    # find, and treating it as a missing payload would fail every tape row.
    return [ln for ln in lines
            if not omsx_repl.is_wait(ln) and ln not in seen]


# --- driving one side --------------------------------------------------------
def say(raw, lines, margin_lines):
    """What the machine printed, with the case's own echo stripped off. A screen
    row built only from characters the case itself typed is echo, not output.

    The echo alphabet is derived from the case, never hard-coded (the
    discipline basic_probe_linemax.py `say` arrived at after a hard-coded
    alphabet reported a battery's own echo as machine output on every row).

    This exists for one question the stored-line readout cannot answer: a row
    reading `REFUSED (empty program)` says the line was rejected but not with
    which error, and a refusal this project implements needs the reference's
    error class, not just the fact of it."""
    if raw is None:
        return "NOCAPTURE"
    # Join first: `set(margin_lines)` would be a set of strings, not
    # characters, and would exclude nothing, so the reset lines' own echo
    # would be reported as machine output on every row. `@WAIT` pseudo-lines
    # are not typed, so their characters may not join the echo alphabet; `@`,
    # `W`, `A`, `I`, `T` and the digits would be silently subtracted from what
    # the machine printed.
    typed = (set("".join(l for l in lines if not omsx_repl.is_wait(l)))
             | set("".join(margin_lines)))
    out = []
    # The last row is not output: the references draw the function-key line
    # there (`color auto goto list run`) and zerobas draws nothing, so leaving
    # it in makes every row differ on furniture. Machine-agnostic and changes
    # no machine state, unlike `KEY OFF` (basic_probe_linemax.py `say`).
    for r in range(omsx_repl.ROWS - 1):
        row = raw[r * omsx_repl.COLS:(r + 1) * omsx_repl.COLS].strip()
        for p in omsx_repl.PROMPTS:
            if row.startswith(p):
                row = row[len(p):].strip()
        if row and set(row) - typed:
            out.append(row)
    return "|".join(out) if out else "<nothing printed>"


_TAPE = {}


def tape_paths():
    """Build (and cache) the two cassette images the `cld`/`csv` rows need.

    One read-only tape carries all three files a `cld` row can ask for: the
    ROM searches forward by name, so `LOAD"CAS:DOTD"` skips DOTA on its own
    and no per-row remount is needed. The recording tape is a single reused
    path: `cassetteplayer new` truncates it at every boot, and rows are
    delivered boot-per-case, so no two saves share one.

    The tapes are built by cas_encode (our own encoder), never copied from an
    artifact. The $EA ASCII layout is the one basic_probe_cas_ascii.py
    validates against a real third-party tape, so a mis-built image would fail
    there rather than silently mis-measure here."""
    if _TAPE:
        return _TAPE
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
    from cas_encode import CAS_SYNC, build_cas_basic          # noqa: E402
    prog = ["10 REM A", "20 REM B", "30 REM C", "40 REM D"]

    def ascii_cas(name, lines):
        body = b"".join(ln.encode() + b"\r\n" for ln in lines) + bytes([0x1A])
        body = body.ljust(((len(body) + 255) // 256) * 256, b"\x1A")
        buf = bytearray(CAS_SYNC + bytes([0xEA] * 10) + name[:6].ljust(6).encode())
        for off in range(0, len(body), 256):
            buf += CAS_SYNC + body[off:off + 256]
        return bytes(buf)

    def tok_image(pairs, base=0x8001):
        out, addr = b"", base
        for n, t in pairs:
            body = bytes([0x8F]) + t.encode() + b"\x00"   # $8F = REM, tail verbatim
            size = 4 + len(body)
            out += bytes([(addr + size) & 0xFF, (addr + size) >> 8,
                          n & 0xFF, n >> 8]) + body
            addr += size
        return out + b"\x00\x00"

    d = tempfile.mkdtemp(prefix="lnb_tape_")
    load = os.path.join(d, "dotgaps.cas")
    with open(load, "wb") as f:
        f.write(ascii_cas("DOTA", prog)
                + ascii_cas("DOTD", list(reversed(prog)))
                + build_cas_basic("DOTT", tok_image([(10, " A"), (20, " B"),
                                                     (30, " C"), (40, " D")])))
    _TAPE["tape-load"] = load
    _TAPE["tape-save"] = os.path.join(d, "record.wav")
    return _TAPE


def run_side(side, cases, repeat, echo, saymode=False, isolate=False):
    """Deliver `cases` to one machine and return a reading per case.

    Repeat is not optional on a reference pass, and the reason is asymmetric.
    A dropped keystroke changes the stored bytes and looks exactly like a
    semantic divergence. In the differential direction that is a false FAIL:
    loud, and safe. In the oracle-lock direction, where the reference's answer
    is written down as the oracle, it is a false PASS forever. So every
    reference pass runs twice on independent boots and any row whose two
    readings differ is UNSTABLE and fatal."""
    # A device requirement is a delivery group, not a row attribute. openMSX
    # takes one prologue per run, and a row that wants a mounted tape and one
    # that wants a recording tape cannot share it: a `SAVE"CAS:"` onto the
    # read-only image would measure the emulator's refusal, not the ROM. Same
    # split shape as the SAY/non-SAY one below.
    devs = {DEVICE.get(lb) for lb, _l in cases}
    if len(devs) > 1:
        by_label = {}
        for dev in sorted(devs, key=lambda d: (d is not None, d or "")):
            sub = [c for c in cases if DEVICE.get(c[0]) == dev]
            by_label.update(zip((c[0] for c in sub),
                                run_side(side, sub, repeat, echo, saymode, isolate)))
        return [by_label[lb] for lb, _l in cases]
    dev = next(iter(devs))

    cfg = dict(SIDES[side])
    diska = cfg.pop("diska")
    # A `dsk` row needs a disk on whichever side runs it. The CF-3300 always
    # has one; zerobas' zerobas machine carries the disk ROM but no image, and
    # giving it one per group rather than in SIDES keeps every other zb row in
    # the boot environment its value was pinned in.
    if dev == "disk" and not diska:
        diska = SRC_DSK
    prologue = ()
    if dev == "tape-load":
        prologue = (f"cassetteplayer insert {{{tape_paths()['tape-load']}}}",)
    elif dev == "tape-save":
        prologue = (f"cassetteplayer new {{{tape_paths()['tape-save']}}}",)
    tmp = None
    if diska:
        tmp = tempfile.NamedTemporaryFile(suffix=".dsk", prefix=f"lnb_{side}_",
                                          delete=False).name
        shutil.copy(diska, tmp)
    reset = cfg.pop("reset")
    if echo or saymode:
        # The echo/say passes read the screen, so every case must start from a
        # cleared one; otherwise 30+ cases scroll each other off a 24-row
        # display and a missing echo means nothing. `SCREEN 0` is explicit
        # because the CF-3300 boots Disk BASIC in SCREEN 1, whose name table
        # this scraper does not read. The memory pass deliberately does not
        # set it: a RAM reading is mode-independent, so it observes each
        # machine in its own boot mode and only the guard pass perturbs it.
        reset = reset + ("SCREEN 0", "CLS")
    capture = "screen" if (echo or saymode) else ("stored_line", TXTTAB)

    # The `err` rows must not share a boot. `reset` clears the program but not
    # ERRCODE, so batched, `err-ctl` read back the 2 that `err-over` had just
    # raised, on both references, and agreed while measuring nothing. A row
    # that reads leftover state cannot share a boot with the row that leaves
    # it (the trap basic_probe_linemax.py `_lnum_case` recorded for its `code`
    # battery).
    # Boot-per-case ignores `reset` entirely (omsx_repl.run_cases), which is
    # where the CF-3300's boot date-prompt CR and the say pass's `SCREEN 0`
    # live; without them the CF-3300 sat at its date prompt reading a SCREEN 1
    # name table through a 40-column scraper (`<none>`). So the reset lines
    # are prepended to the case itself.
    # `isolate` forces boot-per-case: the self-heal pass re-runs suspect rows
    # this way, so a batched delivery mangle cannot be reported as a finding.
    #
    # The batch decision is per group, not per run: `batch` is an `any()` over
    # the selection, so one SAY_ONLY row would force boot-per-case on every
    # row and make `python3 probes/basic/basic_probe_lnblank.py --echo --repeat 1` a boot-per-case run of everything.
    # Splitting gives the say rows their isolation and leaves the rest
    # batched.
    mixed = (not isolate) and 0 < sum(lb in SAY_ONLY for lb, _l in cases) < len(cases)
    if mixed:
        by_label = {}
        for want_say in (False, True):
            sub = [c for c in cases if (c[0] in SAY_ONLY) is want_say]
            by_label.update(zip((c[0] for c in sub),
                                run_side(side, sub, repeat, echo, saymode, isolate)))
        if tmp:
            os.unlink(tmp)
        return [by_label[lb] for lb, _l in cases]
    batch = (not isolate) and not any(lb in SAY_ONLY for lb, _l in cases)
    specs = [("direct", (list(reset) + lines) if not batch else lines)
             for _l, lines in cases]
    runs = []
    for _ in range(repeat):
        runs.append(omsx_repl.run_cases(
            cfg["machine"], specs, reset=reset, capture=capture,
            boot=cfg["boot"], step=cfg["step"], diska=tmp, batch=batch,
            prologue=prologue))
    if tmp:
        os.unlink(tmp)

    if saymode:
        out = []
        for i, (label, lines) in enumerate(cases):
            # SAY_ONLY rows must not use say(). say() drops any row built only
            # from characters the case typed, and `err-ctl`'s answer `[ 0 ]`
            # is exactly that (the reset line `SCREEN 0` puts '0' into the
            # alphabet), so the control read `<nothing printed>` whether ERR
            # was 0 or nothing printed at all. A sentinel that also means "no
            # reading" is not a measurement. These rows anchor on the echo of
            # their own last line instead and read what follows it. NOCAPTURE,
            # not None: `is_bad` treats it as fatal, and a None would crash
            # the printer rather than report an apparatus failure.
            # TAIL rows get their own "no reading" sentinel, and it is not the
            # empty string. screen_tail returns None when the echo row cannot
            # be found (an apparatus failure) and "" when the command printed
            # nothing between its echo and the prompt, which for `lst-above`
            # is the expected answer. Collapsing the two would make a machine
            # that listed nothing indistinguishable from a machine the scraper
            # lost. They are `<NO ECHO>` (fatal) and `<nothing listed>` (a
            # reading).
            rd = ((lambda raw: ("NOCAPTURE" if raw is None else
                                (lambda t: "<NO ECHO>" if t is None else
                                           (t or "<nothing listed>"))(
                                    omsx_repl.screen_tail(raw, lines[-1]))))
                  if label in TAIL_ONLY else
                  (lambda raw: say_span(raw, lines[-1]))
                  if label in SAY_ONLY else
                  (lambda raw: say(raw, lines, reset)))
            vals = [rd(r[i]) for r in runs]
            out.append(vals[0] if len(set(vals)) == 1
                       else f"UNSTABLE across {repeat} boots: {vals}")
        return out

    if echo:
        prompt = "ZB" if side == "zb" else "Ok"
        out = []
        for i, (label, lines) in enumerate(cases):
            miss = set()
            for r in runs:
                miss |= set(echo_missing(r[i], lines, prompt))
            out.append("ECHOED" if not miss else f"MANGLED not echoed: {sorted(miss)}")
        return out

    out = []
    for i, (label, _lines) in enumerate(cases):
        vals = [decode(r[i]) for r in runs]
        if len(set(vals)) != 1:
            out.append(f"UNSTABLE across {repeat} boots: {vals}")
        else:
            out.append(vals[0])
    return out


# The value a capability-locked row carries on a side that cannot run it. It
# is not a reading and not a failure: `is_bad` ignores it, the comparison
# drops it before counting, and the printer shows it verbatim so a table can
# never be read as "all three sides agreed" when only two were asked.
NOT_RUN = "<no device on this side>"


def read_vals(cols, sides, i) -> set:
    """The distinct readings of row `i`; NOT_RUN is not one of them."""
    return {cols[s][i] for s in sides if cols[s][i] != NOT_RUN}


def side_allows(label, side) -> bool:
    e = SIDE_LOCK.get(label)
    return True if e is None else side in e[0]


def run_on_side(side, cases, repeat, echo, saymode, isolate=False):
    """run_side, with the rows this side cannot answer removed before delivery
    and NOT_RUN spliced back in afterwards, so every column stays aligned with
    `cases`."""
    sub = [c for c in cases if side_allows(c[0], side)]
    if not sub:
        return [NOT_RUN] * len(cases)
    got = dict(zip((c[0] for c in sub),
                   run_side(side, sub, repeat, echo, saymode, isolate)))
    return [got.get(lb, NOT_RUN) for lb, _l in cases]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sides", default=",".join(REF_SIDES),
                    help="comma-separated: vg8020,cf3300,zb")
    ap.add_argument("--only", help="comma-separated label substrings")
    ap.add_argument("--repeat", type=int, default=2,
                    help="boots per side; 2 is mandatory for an ORACLE-LOCK pass")
    ap.add_argument("--echo", action="store_true",
                    help="run the ECHO GUARD pass (screen capture) instead of "
                         "the measurement: proves the cadence delivers these "
                         "payloads verbatim on this machine")
    ap.add_argument("--say", action="store_true",
                    help="report what each machine PRINTED (screen capture) "
                         "instead of the stored bytes: the only way to see the "
                         "error CLASS behind a `REFUSED (empty program)` row")
    ap.add_argument("--gate", action="store_true")
    args = ap.parse_args()

    sides = [s.strip() for s in args.sides.split(",") if s.strip()]
    for s in sides:
        if s not in SIDES:
            print(f"APPARATUS FAILURE: unknown side {s!r}")
            return 1
    want = [t.strip() for t in (args.only or "").split(",") if t.strip()]
    sel = [c for c in CASES if not want or any(t in c[0] for t in want)]
    # SAY_ONLY rows read the screen; they are invisible to the measurement
    # pass rather than silently reading the wrong capture. They are not
    # invisible to the echo pass: `--echo` must see them, or no SAY_ONLY row
    # is echo-guarded and "every gating payload typed verbatim on every side"
    # is claimed only of the rows the filter left. An echo guard that cannot
    # see a payload is the "delivery that cannot be verified may not gate"
    # shape. The echo pass reads its own typed lines back off the screen and
    # needs no measurement capture at all.
    sel = [c for c in sel if args.say or args.echo or c[0] not in SAY_ONLY]
    # The two flags may not be combined. `run_side` returns the say values
    # before it reaches the echo branch, so `--echo --say` would run the say
    # pass and let main report every row as "not echoed": an apparatus-failure
    # banner over a run that measured something else.
    if args.echo and args.say:
        print("APPARATUS FAILURE: --echo and --say are two different passes; "
              "--say wins inside run_side, so the combination reports echo "
              "verdicts over say readings. Run them separately.")
        return 1
    # A side-locked row is skipped loudly or refused, never run and never
    # silently dropped. Running it hangs the reference and kills the pass at
    # omsx_repl's 240 s cap; dropping it quietly would let `--sides
    # vg8020,cf3300,zb --only kwgz-` read as a clean run (the `dir-name`
    # shape: a row that never gated anything, reported as if it had). So a
    # broad run (`lnblank-echo` selects every row) skips them with a printed
    # notice naming the reason, and a run left with nothing after the skip
    # fails outright instead of reporting "no rows selected".
    # "hang" and "capability" are different instructions. A hang-locked row
    # may not be run on a machine it would wedge, so it leaves the run
    # entirely the moment such a side is selected. A capability-locked row is
    # safe to run (the other machine simply has no such device), so it runs on
    # the sides that have it and gates across those. Collapsing the two would
    # drop the ASCII-SAVE reading from the default three-side gate, making it
    # gate nothing, while running it on the VG-8020 would measure a machine
    # with no `A:` device.
    hang = [lb for lb, _l in sel
            if lb in SIDE_LOCK and SIDE_LOCK[lb][1] == "hang"
            and not set(sides) <= SIDE_LOCK[lb][0]]
    if hang:
        sel = [c for c in sel if c[0] not in set(hang)]
        why = SIDE_LOCK[hang[0]][2]
        print(f"SIDE-LOCKED (hang), NOT MEASURED on {sides}: {sorted(hang)} "
              f"-- {why}. They are measurable only on "
              f"{sorted(SIDE_LOCK[hang[0]][0])}, and they gate nothing.\n")
        if not sel:
            print("APPARATUS FAILURE: every selected row is side-locked away "
                  "from these sides -- this run would measure nothing.")
            return 1
    cap = {lb: SIDE_LOCK[lb] for lb, _l in sel
           if lb in SIDE_LOCK and SIDE_LOCK[lb][1] == "capability"
           and not set(sides) <= SIDE_LOCK[lb][0]}
    if cap:
        for lb, (allow, _k, why) in sorted(cap.items()):
            run_on = sorted(set(sides) & set(allow))
            print(f"CAPABILITY-LOCKED {lb}: measured on {run_on} only "
                  f"-- {why}."
                  + ("" if len(run_on) > 1 else
                     "  ⚠️ ONE SIDE LEFT: this row is measured but GATES "
                     "NOTHING in this run."))
        print()
    if not sel:
        print("APPARATUS FAILURE: no rows selected")
        return 1
    if args.repeat < 1:
        print("APPARATUS FAILURE: --repeat must be >= 1")
        return 1

    cols = {s: run_on_side(s, sel, args.repeat, args.echo, args.say)
            for s in sides}

    # --- SELF-HEAL: re-run every suspect row boot-per-case ---
    # A batched delivery mangle looks exactly like a divergence, and
    # `--repeat` cannot see it: openMSX is deterministic, so a harness race
    # reproduces identically on every boot. `cnm-lower` (`20 CALL abc`) read
    # `REFUSED (empty program)` on both boots of a `--repeat 2` batch and
    # `<CA> ABC` every time it was re-run alone
    # (docs/archive/cname-msx1-characterization.md §3). Repetition guards a flickering
    # fault; this guards a sticky one. It is omsx_repl.run_differential's
    # self-heal ported, since this probe drives run_cases per side.
    #
    # The heal is asymmetric. It re-runs only rows that already look wrong, so
    # it can turn a false FAIL into a pass and can never catch a false PASS.
    # In the differential direction that is right (a mangle fails loudly and
    # safely); in the oracle-lock direction a mangle is a false PASS forever
    # and `--repeat 2` remains the only guard.
    #
    # Informational rows are healed too, as the control. `lnrx-wait`,
    # `dec-eol` and `dec-eolctl` diverge for measured reasons and must still
    # diverge after the re-run; agreement would mean the heal manufactures
    # agreement instead of re-measuring.
    if not args.echo:
        suspect = [i for i, (label, _l) in enumerate(sel)
                   if any(is_bad(cols[s][i]) for s in sides)
                   or len(read_vals(cols, sides, i)) > 1]
        if suspect:
            # Reported in two groups on purpose. The informational rows heal
            # on every run by construction, so folding them in would make a
            # permanently non-empty list and drown the one line that matters:
            # a gating row needing the heal, which is either a delivery mangle
            # or a real divergence and either way should be seen by a human.
            exp = [i for i in suspect if sel[i][0] in INFORMATIONAL]
            unexp = [i for i in suspect if sel[i][0] not in INFORMATIONAL]
            print(f"SELF-HEAL: re-running {len(suspect)} suspect row(s) "
                  f"boot-per-case -- a batched mangle reads exactly like a "
                  f"divergence, and --repeat cannot tell them apart.")
            if unexp:
                print("  ⚠️ GATING rows needing the heal (a batched mangle, or a "
                      "real divergence -- read the healed value below):")
                for i in unexp:
                    print(f"      {sel[i][0]:13} batched: "
                          + " | ".join(f"{s}={cols[s][i]}" for s in sides))
            if exp:
                print("  informational rows (these heal every run BY DESIGN and "
                      "are the control: they must STILL diverge afterwards):")
                print("      " + ", ".join(sel[i][0] for i in exp))
            sub = [sel[i] for i in suspect]
            for s in sides:
                healed = run_on_side(s, sub, args.repeat, args.echo, args.say,
                                     isolate=True)
                for j, i in enumerate(suspect):
                    cols[s][i] = healed[j]
            laundered = [sel[i][0] for i in exp
                         if len(read_vals(cols, sides, i)) == 1]
            if laundered:
                print("\n🔴 SELF-HEAL FAILURE -- these rows diverge for measured "
                      "reasons and came back AGREEING, so the heal is "
                      "manufacturing agreement rather than re-measuring:")
                for lb in laundered:
                    print(f"      {lb}")
                return 1
            print()

    wide = max(len(v) for vs in cols.values() for v in vs)
    wide = min(wide, 60)
    print(f"{'label':13} {'battery':8} " + " ".join(f"{s:{wide}}" for s in sides))
    for i, (label, lines) in enumerate(sel):
        tag = label + ("*" if label in INFORMATIONAL else
                       "^" if label in CONTROLS else "")
        print(f"{tag:13} {battery(label):8} "
              + " ".join(f"{cols[s][i][:wide]:{wide}}" for s in sides))
        print(f"{'':13} typed    {lines!r}")
    print("\n^ = two-sided control (T and S predict the SAME bytes)"
          "   * = informational, non-gating")

    if args.echo:
        # An informational row may fail this guard as its measurement, not as
        # an apparatus fault. `num-tab`'s premise is that the line editor may
        # transform a TAB inside the input buffer; if it does, the echo cannot
        # match what was injected, and that is the row's finding rather than a
        # mangle. Reported loudly, but it does not condemn the run; a gating
        # row that fails still does.
        soft, hard = [], []
        for i, (label, _l) in enumerate(sel):
            for s in sides:
                if cols[s][i] not in ("ECHOED", NOT_RUN):
                    (soft if label in INFORMATIONAL else hard).append(
                        f"{label} on {s}: {cols[s][i]}")
        if soft:
            print("\nINFORMATIONAL rows whose echo does not match what was "
                  "injected (the machine transformed it -- a reading, not a "
                  "fault):")
            for m in soft:
                print(f"  {m}")
        if hard:
            print("\nAPPARATUS FAILURE -- the harness did not type these "
                  "verbatim; no row in this run is a finding:")
            for m in hard:
                print(f"  {m}")
            return 1
        print("\nECHO GUARD: every gating payload typed verbatim on every side.")
        return 0

    # --- guards, before any row is read as a finding ---
    bad = []
    for i, (label, _l) in enumerate(sel):
        for s in sides:
            if is_bad(cols[s][i]):
                bad.append(f"{label} on {s}: {cols[s][i]}")
    if bad:
        print("\nAPPARATUS FAILURE -- no row in this run is a finding:")
        for m in bad:
            print(f"  {m}")
        return 1

    if len(sides) < 2:
        return 0

    # --- the comparison ---
    # Every side must read identically. With two references that is "do the
    # two oracles agree with each other"; with zerobas in the list it is the
    # differential. Informational rows are reported but never gate.
    npass = ngate = 0
    diverge, stale, ungated, blindrows = [], [], [], []
    for i, (label, _l) in enumerate(sel):
        # A row measured on one side has nothing to agree with, and the
        # obvious test for it is wrong. Counting distinct values cannot tell
        # "one side answered" from "two sides answered the same thing" (both
        # are a set of size 1), and reported all 22 rows of a two-reference
        # walk as ungated. Count the sides that answered. This is the
        # `dir-name` shape (a row reported as if it had gated) reached through
        # the capability lock instead of a --only filter: counted nowhere,
        # printed by name.
        answered = [s for s in sides if cols[s][i] != NOT_RUN]
        if len(answered) < 2:
            ungated.append(label)
            continue
        vals = {cols[s][i] for s in answered}
        if blind(vals):
            blindrows.append(f"{label}: {sorted(vals)}")
            continue
        ok = len(vals) == 1
        # An allowlist that must keep matching is a control; one that only
        # suppresses is rot. A KNOWN_DIVERGE row passes only if it still
        # diverges and zerobas still reads the exact value recorded when it
        # was filed. Fix the behaviour and the entry stops matching, so the
        # gate goes red and the entry has to be retired. The references must
        # still agree with each other either way.
        if label in KNOWN_DIVERGE and "zb" in sides:
            ngate += 1
            refs = {cols[s][i] for s in sides
                    if s != "zb" and cols[s][i] != NOT_RUN}
            want = KNOWN_DIVERGE[label]
            if ok:
                stale.append(f"{label}: allowlisted as divergent but the row now "
                             f"AGREES -- retire the entry")
            elif len(refs) > 1:
                stale.append(f"{label}: the REFERENCES disagree -- {refs}")
            elif cols["zb"][i] != want:
                stale.append(f"{label}: zerobas now reads {cols['zb'][i]!r}, "
                             f"filed as {want!r} -- the allowlist no longer "
                             f"describes the defect")
            else:
                npass += 1
            continue
        if label not in INFORMATIONAL:
            ngate += 1
            npass += 1 if ok else 0
        if not ok:
            diverge.append((label, {s: cols[s][i] for s in sides}))
    if stale:
        print("\nALLOWLIST FAILURE -- KNOWN_DIVERGE no longer describes zerobas:")
        for m in stale:
            print(f"  {m}")

    if blindrows:
        print("\nBLIND -- no side has a reading, so these rows would have "
              "compared EQUAL and reported agreement (D-SAYBLIND):")
        for m in blindrows:
            print(f"  {m}")
        return 1

    if ungated:
        print("\nMEASURED BUT NOT GATING -- fewer than two sides could answer "
              "(capability-locked; run with the side that has the device):")
        for lb in ungated:
            print(f"  {lb}")

    print(f"\n{npass}/{ngate} gating rows agree across {sides} "
          f"({len([l for l in KNOWN_DIVERGE if any(c[0] == l for c in sel)])} "
          f"of them allowlisted as KNOWN_DIVERGE, pinned to their exact value)")
    if diverge:
        print("\nDIVERGENT:")
        for label, d in diverge:
            note = "  (informational)" if label in INFORMATIONAL else ""
            print(f"  {label}{note}")
            for s, v in d.items():
                print(f"      {s:8} {v}")

    if stale:
        return 1
    # 0/0 is not a pass. A `--gate` run in which every selected row gates
    # nothing (all capability-locked away, or filtered to a single side) would
    # exit 0 with `0/0 gating rows agree`: a gate green while measuring
    # nothing. It is an apparatus failure.
    if args.gate and ngate == 0:
        print("\nAPPARATUS FAILURE: this gate run measured NOTHING -- 0 gating "
              f"rows out of {len(sel)} selected. Check --only and --sides.")
        return 1
    return 1 if (args.gate and npass != ngate) else 0


if __name__ == "__main__":
    sys.exit(main())
