#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""LINE's SCREEN-mode refusal is the last thing it does, not the first.

`make stmtpend-acceptance` carried one deferred `graphics.asm` row, `c.line.tm`:

    LINE (0,0)-((Q$<5),1)      zerobas ERR 5   both references ERR 13

diagnosed as "LINE raises its own Illegal function call EAGERLY FROM INSIDE ITS
COORDINATE PARSE". That diagnosis is wrong. There is no ERR 5 in `parse_coord`;
`ex_line_gfx` opens with

    ld a,(SCRMOD) / cp 2 / jp nz,gfx_err5

before the first coordinate byte is looked at, and the filed row runs in the
boot default SCREEN 0 (its `CLS` does not change the mode). So zerobas answers
ERR 5 to a statement whose coordinates it never evaluated, and the references
answer ERR 13. The question is where in the statement the mode refusal happens,
which is the ordering question SCREEN already had, one verb over.

LINE's error surface had never been measured: `make graphics-acceptance` covers
what LINE draws (docs/archive/spec-basic-graphics-g3.md), not what it refuses. One row
is not a rule, so this probe sweeps the whole surface.

Instrument: `[ E , X , Y ]`, not a screen scrape. LINE only draws in SCREEN 2,
so every row changes the mode and a scrape is blind to its own subject. The
probe asks instead:

    E = ERR                                   the error code, 0 if it completed
    X = PEEK(&HFCB7)+256*PEEK(&HFCB8)         GRPACX -- the LAST-REFERENCED
    Y = PEEK(&HFCB9)+256*PEEK(&HFCBA)         GRPACY -- POINT

captured in the handler, before line 50 forces SCREEN 0 so the PRINT is readable
whatever mode line 30 left behind. (Published MSX system-variable addresses; the
identical read ships in `basic_probe_graphics.py` phases D/F, so it is proven on
both references.)

GRPAC says how far the statement got. Every program seeds `PSET(7,4)`, so (7,4)
means LINE moved nothing; the LINE rows draw `(11,12)-(20,21)`, so (11,12) means
the first endpoint was staged and the statement then died, and (20,21) means it
ran to completion. Staging p1 before parsing p2 is what makes STEP chain
(spec-basic-graphics-g3.md §3.3), so both sides must have it, and it is the only
window onto the statement's interior that needs no debugger. The seed is part of
the measurement: without it a row that moved nothing is indistinguishable from
one that ended at (0,0).

Row classes:

  m.*  mode ordering. The same LINE in SCREEN 0/1/3, with the fault walked from
       the first coordinate to the colour to the box keyword. If a fault after
       both coordinates still outranks the mode refusal, the refusal is at the
       draw and not at the entry.
  t.*  a type fault in each of the four coordinate slots, in a colour, through
       STEP, and through the '-' continuation form. SCREEN 2, so only the
       position varies.
  o.*  a deferred numeric fault in each slot, in all three distinct codes
       (11/6/5), plus rows for a value that both faults and overflows the int16
       coercion: the routine consulted first reports. 70000+0*SQR(-1) -> 5
       rather than 11 shows the rule is "the expression's fault wins", not
       "division by zero is special".
  c.*  the coordinate domain: int16 and byte edges, off-screen (legal, a silent
       no-op per spec §11.4), and the fractional boundary.
  k.*  the colour domain. zerobas masks with `and $0F` and raises nothing;
       CIRCLE/PAINT use a stricter 0..15 test. Which does LINE use?
  a.*  the argument-list shape: every place the grammar can end where a value
       was required (all four of SCREEN's are ERR 24), every missing delimiter,
       and the ,B/,BF suffixes as accepting controls.
  p.*  PAINT's off-screen seed versus its wrong-mode refusal (the residual in
       spec-basic-lineerr.md §8.2). Both raise ERR 5, so the code cannot say
       which fired; only the work area can, because the fix writes it between
       the two. See the block above CASES.
  d.*  DRAW's gate. `v.draw0` is `DRAW"U10"`, a string literal whose evaluation
       can raise nothing, so it reads ERR 5 whether the gate sits above the
       string expression or below it. `ex_draw` opens with the same
       three-instruction `cp 2` that was deleted from `ex_line_gfx`. DRAW's
       mandatory argument is a string, so only the gate half of the rule
       transfers; there is no point to move the work area to.
  n.*  negative controls, each agreeing for a reason independent of the claim.
  u.*  the untrapped face: message text, its line, printed once, and whether the
       following line ran.

Positive control for the (X,Y) instrument: `m.s2.ok`. A clean
`LINE (11,12)-(20,21)` in SCREEN 2 must read ` 0 , 20 , 21 `: the GRPAC pair
tracks the statement and a completing LINE overwrites the PSET(7,4) seed. It
contains no reject, so it cannot fail because the ordering claim is wrong.

Every row is a stored program driven by `RUN`; in direct mode an abort on one
line does not stop the next.

Clean-room: observed screen output only; both reference ROMs are black boxes.
GRPACX/GRPACY and SCRMOD are published MSX system-variable addresses, not a
disassembly.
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
import probe_signal                                              # noqa: E402

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE",
                            "zerobas_MSX1_EU_DISK")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
TEST_DSK = os.path.join(REPO, "disk", "test720.dsk")

SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW", "CLS"), diska=False),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "SCREEN 0", "NEW", "CLS"), diska=True),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5,
                   reset=("NEW", "CLS"), diska=True),
}

# The seed gives GRPAC a value no row's own coordinates can produce, so "the
# statement moved the last-referenced point" and "it did not" are different
# readings. `SCREEN 2` is needed for the PSET itself; rows that want another mode
# append their own `:SCREEN n` after it, which is why the seed is a per-row
# string and not a constant. Q$ holds a string so the t.* rows are a type fault
# and not an empty-variable one.
#
# Line 50's `SCREEN 0` makes the PRINT readable after a row that left the machine
# in SCREEN 2 or 3, and it clears the screen, so the only '[' the reader can find
# is the printed one. X and Y are captured before it, on both paths.
TRAP_PROG = [
    "10 ON ERROR GOTO 100",
    '20 Q${seed}',
    "30 {stmt}",
    "40 E=0:X=PEEK({x0})+256*PEEK({x1}):Y=PEEK({y0})+256*PEEK({y1})",
    '50 SCREEN 0:PRINT"[";E;",";X;",";Y;"]":END',
    "100 E=ERR:X=PEEK({x0})+256*PEEK({x1}):"
    "Y=PEEK({y0})+256*PEEK({y1}):RESUME 50",
]

# The two halves of the graphics work area, both published MSX system-variable
# addresses (basic/sysvars.inc cites them for zerobas's own use; the identical
# reads ship in basic_probe_graphics.py phases D/F).
#   GRPACX/GRPACY  the last-referenced point -- what STEP and a bare `LINE -(x,y)`
#                  resolve against, i.e. the one with BASIC-visible consequences
#   GXPOS/GYPOS    the pending pixel target
# spec-basic-graphics-g3.md §11.5 says a LINE sets both to p2. Every row reads
# GRPAC unless listed in GXPOS_ROWS (the w.* class): a fix that moves one half
# and not the other would be invisible to a GRPAC-only reading.
GRPAC_RD = dict(x0="&HFCB7", x1="&HFCB8", y0="&HFCB9", y1="&HFCBA")
GXPOS_RD = dict(x0="&HFCB3", x1="&HFCB4", y0="&HFCB5", y1="&HFCB6")
# No screen seed in the untrapped template. `screen_tail` anchors on the echoed
# `RUN`, and any mode change clears it, so a seed would blind every untrapped row
# on every side, the references included. SCREEN 0 is the boot mode, so the
# untrapped rows are exactly the wrong-mode rows.
UNTRAP_PROG = [
    '10 Q$="A"',
    "20 {stmt}",
    '30 PRINT"[RANON]"',
]

# The per-row seed tails. S2 is the plain one; the others select a mode after
# the PSET, so GRPAC is seeded in every row regardless of the mode under test.
S2 = '="A":SCREEN 2:PSET(7,4)'
S0 = '="A":SCREEN 2:PSET(7,4):SCREEN 0'
S1 = '="A":SCREEN 2:PSET(7,4):SCREEN 1'
S3 = '="A":SCREEN 2:PSET(7,4):SCREEN 3'

DZ = "0*(1/0)"          # -> 11 division by zero
S5 = "0*SQR(-1)"        # ->  5 illegal function call
OV = "0*(1E38*1E38)"    # ->  6 overflow
TM = "(Q$<5)"           # -> 13 type mismatch  (ers_rhs_mismatch site)
MT = "(5<Q$)"           # -> 13 type mismatch  (evr_mismatch, the OTHER site)

P1 = "(11,12)"          # the first endpoint every LINE row uses
P2 = "(20,21)"          # the second

# (label, kind, seed, statement)   kind: "t" trapped / "u" untrapped
CASES = [
    # === m.* mode ordering: where does the wrong-mode refusal happen? ===
    # the instrument's own control first: a clean LINE in the right mode.
    ("m.s2.ok",   "t", S2, f"LINE {P1}-{P2}"),
    # the base rule: the same statement in each mode LINE does not draw in.
    ("m.s0",      "t", S0, f"LINE {P1}-{P2}"),
    ("m.s1",      "t", S1, f"LINE {P1}-{P2}"),
    ("m.s3",      "t", S3, f"LINE {P1}-{P2}"),
    # The filed row, in this probe's grammar. The rest of m.* says whether it is
    # one row or a class.
    ("m.s0.tm",   "t", S0, f"LINE {P1}-({TM},21)"),
    # ...and the same fault walked backwards to the first slot the statement
    # reads. If the mode refusal were merely "late", these two would differ.
    ("m.s0.tm1",  "t", S0, f"LINE ({TM},12)-{P2}"),
    ("m.s0.dz",   "t", S0, f"LINE {P1}-({DZ},21)"),
    ("m.s0.ov",   "t", S0, f"LINE {P1}-(70000,21)"),
    # ...and forwards, past both coordinates. A fault in the colour or in the box
    # keyword comes after everything the statement parses; if the references
    # still report it over the mode, the mode refusal is at the draw.
    ("m.s0.col",  "t", S0, f"LINE {P1}-{P2},{DZ}"),
    ("m.s0.colt", "t", S0, f"LINE {P1}-{P2},{TM}"),
    ("m.s0.box",  "t", S0, f"LINE {P1}-{P2},,Z"),
    # a grammar fault (no value anywhere) in the wrong mode: which verdict?
    ("m.s0.syn",  "t", S0, f"LINE {P1}"),
    ("m.s0.dash", "t", S0, f"LINE {P1}-"),
    ("m.s0.bare", "t", S0, "LINE"),
    # the continuation form in the wrong mode: p1 comes from GRPAC, so this is the
    # one wrong-mode row whose first endpoint is not parsed at all.
    ("m.s0.cont", "t", S0, f"LINE -{P2}"),
    # a fully valid box statement in the wrong mode -- the plain refusal.
    ("m.s0.bf",   "t", S0, f"LINE {P1}-{P2},1,BF"),
    # does the answer depend on WHICH wrong mode? (SCREEN 1 has sprites and a
    # name table; SCREEN 0 has neither.)
    ("m.s1.tm",   "t", S1, f"LINE {P1}-({TM},21)"),
    ("m.s1.dz",   "t", S1, f"LINE {P1}-({DZ},21)"),

    # === t.* a type fault in each slot (SCREEN 2: mode question out of the way)
    ("t.x1",      "t", S2, f"LINE ({TM},12)-{P2}"),
    ("t.y1",      "t", S2, f"LINE (11,{TM})-{P2}"),
    ("t.x2",      "t", S2, f"LINE {P1}-({TM},21)"),
    ("t.y2",      "t", S2, f"LINE {P1}-(20,{TM})"),
    # the OTHER mismatch site (evr_mismatch), and a bare string variable, which
    # reaches the type fault without a relational at all.
    ("t.mt",      "t", S2, f"LINE {P1}-({MT},21)"),
    ("t.strv",    "t", S2, f"LINE {P1}-(Q$,21)"),
    ("t.col",     "t", S2, f"LINE {P1}-{P2},Q$"),
    # through STEP, and through the '-'-continuation form (p1 = last point).
    ("t.step",    "t", S2, f"LINE STEP({TM},12)-{P2}"),
    ("t.cont",    "t", S2, f"LINE -({TM},21)"),

    # === o.* a deferred numeric fault in each slot =========================
    ("o.x1.dz",   "t", S2, f"LINE ({DZ},12)-{P2}"),
    ("o.y1.dz",   "t", S2, f"LINE (11,{DZ})-{P2}"),
    ("o.x2.dz",   "t", S2, f"LINE {P1}-({DZ},21)"),
    ("o.y2.dz",   "t", S2, f"LINE {P1}-(20,{DZ})"),
    ("o.x2.s5",   "t", S2, f"LINE {P1}-({S5},21)"),
    ("o.x2.ov",   "t", S2, f"LINE {P1}-({OV},21)"),
    ("o.col.dz",  "t", S2, f"LINE {P1}-{P2},{DZ}"),
    # The rows that pick the routine. A value that both faulted and overflows the
    # int16 coercion reports whichever is consulted first. o.ov5 shows the rule
    # is "a fault that already happened outranks the coercion" and not "division
    # by zero is special": a different code, 5.
    ("o.ovdz",    "t", S2, f"LINE {P1}-(70000+{DZ},21)"),
    ("o.ov5",     "t", S2, f"LINE {P1}-(70000+{S5},21)"),
    ("o.x1.ovdz", "t", S2, f"LINE (70000+{DZ},12)-{P2}"),
    ("o.col.ovdz","t", S2, f"LINE {P1}-{P2},70000+{DZ}"),

    # === c.* the coordinate domain =========================================
    # Off-screen is legal and a silent no-op (spec §11.4): these rows show the
    # domain rule is about int16 and not about the screen.
    ("c.300",     "t", S2, f"LINE {P1}-(300,21)"),
    ("c.neg",     "t", S2, f"LINE {P1}-(-1,21)"),
    ("c.32767",   "t", S2, f"LINE {P1}-(32767,21)"),
    ("c.32768",   "t", S2, f"LINE {P1}-(32768,21)"),
    ("c.m32768",  "t", S2, f"LINE {P1}-(-32768,21)"),
    ("c.m32769",  "t", S2, f"LINE {P1}-(-32769,21)"),
    ("c.70000",   "t", S2, f"LINE {P1}-(70000,21)"),
    ("c.ovy2",    "t", S2, f"LINE {P1}-(20,70000)"),
    ("c.ovx1",    "t", S2, f"LINE (70000,12)-{P2}"),
    ("c.ovy1",    "t", S2, f"LINE (11,70000)-{P2}"),
    # truncate or round? GRPAC answers it: 20.6 lands on 20 or on 21.
    ("c.frac",    "t", S2, f"LINE {P1}-(20.6,21.6)"),

    # === k.* the colour domain =============================================
    # zerobas masked (`and $0F`, so 16 became 0 silently) at LINE and at PSET;
    # CIRCLE and PAINT use a strict 0..15 (gfx_store_colour_checked).
    ("k.15",      "t", S2, f"LINE {P1}-{P2},15"),
    ("k.16",      "t", S2, f"LINE {P1}-{P2},16"),
    ("k.neg",     "t", S2, f"LINE {P1}-{P2},-1"),
    ("k.255",     "t", S2, f"LINE {P1}-{P2},255"),
    ("k.big",     "t", S2, f"LINE {P1}-{P2},70000"),
    ("k.frac",    "t", S2, f"LINE {P1}-{P2},1.6"),
    ("k.b16",     "t", S2, f"LINE {P1}-{P2},16,B"),
    # Keeps the colour fix honest. zerobas masks PSET's colour too, where
    # CIRCLE/PAINT range-check 0..15. If LINE range-checks, that is an asymmetry
    # between siblings, and this row shows it is the reference's and not
    # something introduced by "fixing" LINE into agreement with the wrong
    # sibling. The mask is own design, not a measurement: spec-basic-graphics-g2.md
    # has no §11.9 and no "G2 gate note" exists. A citation that does not resolve
    # must not be promoted to a measurement; `k.pset16` asks the machine. See
    # docs/archive/spec-basic-lineerr.md §5.1.
    ("k.pset16",  "t", S2, "PSET(20,21),16"),

    # === a.* the argument-list shape =======================================
    # Every SCREEN slot that ends where a value was required is ERR 24 (Missing
    # operand), not ERR 2. Does LINE agree?
    ("a.bare",    "t", S2, "LINE"),
    ("a.p1",      "t", S2, f"LINE {P1}"),
    ("a.dash",    "t", S2, f"LINE {P1}-"),
    ("a.dashc",   "t", S2, f"LINE {P1}-:V=1"),
    ("a.nox",     "t", S2, f"LINE (,12)-{P2}"),
    ("a.noy",     "t", S2, f"LINE (11,)-{P2}"),
    ("a.nocomma", "t", S2, f"LINE (11 12)-{P2}"),
    ("a.noclose", "t", S2, f"LINE (11,12-{P2}"),
    ("a.noparen", "t", S2, f"LINE 11,12-{P2}"),
    ("a.trailc",  "t", S2, f"LINE {P1}-{P2},"),
    # a.trailc is ERR 24 on both references: the Missing-operand rule at a second
    # verb. These two say how wide the rule is -- whether a `:` counts as "the
    # list ended" the way end-of-line does, at the colour slot and at the box
    # slot. Without them the guard's `cp ':'` arm would be an assumption copied
    # from ex_screen's shape.
    ("a.trailcolon", "t", S2, f"LINE {P1}-{P2},:V=1"),
    ("a.boxcolon", "t", S2, f"LINE {P1}-{P2},1,:V=1"),
    ("a.badbox",  "t", S2, f"LINE {P1}-{P2},,Z"),
    ("a.boxc",    "t", S2, f"LINE {P1}-{P2},1,"),
    # the accepting controls for the same grammar: without them the a.* class only
    # says what is refused, never that the form is reachable.
    ("a.b",       "t", S2, f"LINE {P1}-{P2},,B"),
    ("a.bf",      "t", S2, f"LINE {P1}-{P2},,BF"),
    ("a.cb",      "t", S2, f"LINE {P1}-{P2},1,B"),
    ("a.cont",    "t", S2, f"LINE -{P2}"),
    ("a.step",    "t", S2, "LINE STEP(1,1)-STEP(2,2)"),
    ("a.colon",   "t", S2, f"LINE {P1}-{P2}:V=1"),

    # === v.* the same ordering question at the sibling verbs ================
    # `n.pset0` was written as a control for "the wrong-mode rule at a different
    # verb" and diverged exactly as LINE does (' 5 , 20 , 21 ' / ' 5 , 7 , 4 ').
    # So the mode precheck belongs to `gfx_err5`'s callers, not to LINE, and a fix
    # that moves LINE alone would ship a partial rule. Every resident graphics
    # verb with a SCRMOD precheck is measured here, in the wrong mode, plain and
    # with a fault.
    ("v.pset0",   "t", S0, "PSET(20,21)"),
    ("v.preset0", "t", S0, "PRESET(20,21)"),
    ("v.pset0.tm", "t", S0, f"PSET({TM},21)"),
    ("v.pset0.col", "t", S0, f"PSET(20,21),{DZ}"),
    ("v.circ0",   "t", S0, "CIRCLE(20,21),5"),
    ("v.circ0.tm", "t", S0, f"CIRCLE({TM},21),5"),
    ("v.circ0.r", "t", S0, f"CIRCLE(20,21),{DZ}"),
    ("v.paint0",  "t", S0, "PAINT(20,21)"),
    ("v.paint0.tm", "t", S0, f"PAINT({TM},21)"),
    # The rows that site each verb's gate exactly. For LINE and PSET the gate is
    # between the mandatory arguments and the optional ones (a coordinate fault
    # wins, a colour fault does not). CIRCLE has two mandatory arguments (centre
    # and radius) and PAINT has one, so "after the mandatory ones" and "after
    # everything" are different sites there and only these rows tell them apart
    # -- the difference between a pure move and a coroutine rewrite.
    ("v.circ0.c", "t", S0, f"CIRCLE(20,21),5,{DZ}"),
    ("v.circ0.rt", "t", S0, f"CIRCLE(20,21),{TM}"),
    ("v.paint0.c", "t", S0, f"PAINT(20,21),{DZ}"),
    # ...and their SCREEN-2 twins, which say where the work area stands when the
    # option list faults in the mode where the statement is legal.
    ("v.pset2.col", "t", S2, f"PSET(20,21),{DZ}"),
    ("v.circ2.c", "t", S2, f"CIRCLE(20,21),5,{DZ}"),
    ("v.paint2.c", "t", S2, f"PAINT(20,21),{DZ}"),
    # the SCREEN-3 face of the same gap m.s3 shows for LINE.
    ("v.pset3",   "t", S3, "PSET(20,21)"),
    ("v.draw0",   "t", S0, 'DRAW"U10"'),
    # POINT has no mode precheck by construction (spec §11.8 / G2-e: it works in
    # any mode), so it is the control that says the v.* divergences are about the
    # precheck and not about "graphics in SCREEN 0" generally.
    ("v.point0",  "t", S0, "V=POINT(20,21)"),

    # === p.* PAINT's off-screen seed versus its wrong-mode refusal =========
    # The residual filed in spec-basic-lineerr.md §8.2. `PAINT` answers ERR 5 to
    # an off-screen seed and to a wrong SCREEN mode, so the code is blind to which
    # one fired. Name the three events:
    #
    #     A = the work-area write   B = the mode gate   C = the seed range test
    #
    # `v.paint0.c` (`PAINT(20,21),0*(1/0)` in SCREEN 0 is ERR 5 with GRPAC already
    # on (20,21)) pins A < B. C was never sited against either: `ex_paint` tests
    # the seed first, and docs/archive/spec-basic-graphics-g5.md §5's off-screen rule is a
    # VG-8020 pin of the error code only (§11 C6).
    #
    # What these rows can decide. C-vs-A is observable: a seed that never reaches
    # A leaves GRPAC on the (7,4) seed, one that passes it leaves GRPAC on the raw
    # unclipped coordinate (§4.4 of the notebook: LINE already stores 300 as 300
    # and -1 as 65535). C-vs-B is not observable through this instrument and no
    # row claims it: a seed both off-screen and in the wrong mode raises the same
    # code with the same work area whichever runs first. So the measurable
    # question is whether the work area moves before the off-screen refusal; the
    # answer puts C below A, and since A and B are one `call gfx_point_gate`,
    # below the gate.
    #
    # Not added, deliberately: the SCREEN-3 face. Both references draw in SCREEN 3
    # (rows m.s3 / v.pset3) but an off-screen seed refuses there too, so
    # `PAINT(300,100)` in SCREEN 3 would be ERR 5 on all three sides, agreeing
    # for the wrong reason (zerobas's `cp 2`, the references' seed test).
    ("p.off0",    "t", S0, "PAINT(300,100)"),
    # ...and the same statement in the mode where PAINT is legal, so only C can
    # fire. This row sites C against A with no mode confound.
    ("p.off2",    "t", S2, "PAINT(300,100)"),
    ("p.off1",    "t", S1, "PAINT(300,100)"),
    # the domain, so the class is not one coordinate: y past 191 but still a legal
    # byte, and the negative face (§4.4: reads back as 65535).
    ("p.oy0",     "t", S0, "PAINT(20,200)"),
    ("p.oy2",     "t", S2, "PAINT(20,200)"),
    ("p.neg0",    "t", S0, "PAINT(-1,100)"),
    ("p.neg2",    "t", S2, "PAINT(-1,100)"),
    ("p.negy2",   "t", S2, "PAINT(20,-1)"),
    # The edge, pinned from both sides. p.edge2 is the last on-screen point and
    # must be accepted; these two are its off-by-one neighbours in each axis.
    # Without p.edge2 the domain is claimed from outside only, and "everything
    # refuses" would score green.
    ("p.x256",    "t", S2, "PAINT(256,191)"),
    ("p.y192",    "t", S2, "PAINT(255,192)"),
    # the coercion still outranks both: past int16 is ERR 6 with the work area
    # unmoved, as at LINE's `c.70000` / `k.big`.
    ("p.ov0",     "t", S0, "PAINT(70000,100)"),
    # the work area takes the resolved point, not the literal: STEP off (7,4).
    ("p.step0",   "t", S0, "PAINT STEP(300,100)"),
    # The accepting controls. Both draw their own bounded box first and leave
    # GRPAC on the box's second endpoint, so the reading can only be the seed if
    # PAINT itself wrote it. Neither contains a reject, so no ordering claim can
    # make them fail; without them every p.* row is a refusal, which a machine
    # where PAINT does nothing would also pass.
    ("p.ok2",     "t", S2, "LINE(30,30)-(10,10),15,B:PAINT(20,20)"),
    ("p.edge2",   "t", S2, "LINE(255,191)-(250,186),15,B:PAINT(255,191)"),

    # === g.* `gfx_in_range`'s domain at its silent callers =================
    # The 0..255 x 0..191 domain is pinned at `ex_paint`, the one caller that
    # raises. The same leaf decides a silent outcome at the other two:
    #
    #   gfx_plot_go (PSET/PRESET)  off-screen -> no plot, work area already moved
    #   ev_f_point  (POINT)        off-screen -> -1
    #
    # POINT's return value is read through the existing instrument as
    # `PSET(V+1,V+1)`: -1 lands the work area on (0,0), a colour c on (c+1,c+1).
    # The +1 keeps it on the accepted PSET path, so the encoding does not lean on
    # the clip rule the g.ps.* rows test.
    ("g.ps.off",  "t", S2, "PSET(300,100)"),
    ("g.ps.x256", "t", S2, "PSET(256,191)"),
    ("g.ps.y192", "t", S2, "PSET(255,192)"),
    ("g.ps.edge", "t", S2, "PSET(255,191)"),
    ("g.ps.neg",  "t", S2, "PSET(-1,100)"),
    ("g.pr.off",  "t", S2, "PRESET(300,100)"),
    ("g.pt.off",  "t", S2, "V=POINT(300,100):PSET(V+1,V+1)"),
    ("g.pt.x256", "t", S2, "V=POINT(256,191):PSET(V+1,V+1)"),
    ("g.pt.y192", "t", S2, "V=POINT(255,192):PSET(V+1,V+1)"),
    ("g.pt.neg",  "t", S2, "V=POINT(-1,100):PSET(V+1,V+1)"),
    # ...and the two rows that say POINT returns a real colour and not just
    # -1-or-0; without them every row above agrees with a POINT that is broken in
    # the same direction.
    ("g.pt.edge", "t", S2, "PSET(255,191):V=POINT(255,191):PSET(V+1,V+1)"),
    ("g.pt.clear", "t", S2, "V=POINT(100,100):PSET(V+1,V+1)"),
    # POINT does not move the last-referenced point, plain or through STEP.
    ("g.pt.on",   "t", S2, "V=POINT(20,21)"),
    ("g.pt.step", "t", S2, "V=POINT STEP(1,1)"),

    # === d.* DRAW's mode gate: the sixth verb, and its rule is different ===
    # `v.draw0` is `DRAW"U10"`, a string literal whose evaluation can raise
    # nothing, so it reads ERR 5 whether the mode gate sits above the string
    # expression or below it. `ex_draw` opens with `ld a,(SCRMOD) / cp 2 / jp
    # nz,gfx_err5`, the form deleted from `ex_line_gfx`, above its `call
    # str_eval`. A filed row is a guess about which reading carries the evidence.
    #
    # The three events differ from the five verbs':
    #
    #     A = the string expression is evaluated   (can raise 13 / 11 / 6)
    #     B = the mode gate                        (ERR 5)
    #     C = the tenant's walk of the string      (ERR 5, moves the work area)
    #
    # B < C is already pinned by `v.draw0`: if C ran in SCREEN 0 the work area
    # would have moved, and it reads (7,4) on all three sides. A vs B is the open
    # question and the error code is what sees it.
    #
    # The work-area half of the rule is vacuous here: DRAW's mandatory argument is
    # a string, not a point, so there is nothing to move the work area to. Only
    # the gate half transfers.
    ("d.tm0",     "t", S0, "DRAW 5"),
    ("d.tm1",     "t", S1, "DRAW 5"),
    ("d.tmx0",    "t", S0, f"DRAW {TM}"),
    ("d.mt0",     "t", S0, f"DRAW {MT}"),
    # The risky pair. These test DRAW's ordering only if the deferred fault
    # survives `STR$` and is surfaced by `ex_draw`'s own `check_expr_errors`. If
    # `STR$` consults the pending cell itself, the fault is raised before
    # `ex_draw` is entered and both rows read 11 / 6 on all three sides, agreeing
    # while measuring nothing. That is blindness, not a refutation, and is
    # recorded as blindness.
    ("d.dz0",     "t", S0, f"DRAW STR$({DZ})"),
    ("d.ov0",     "t", S0, f"DRAW STR$({OV})"),
    # ...and the SCREEN-2 controls that say the fault class exists at all. Without
    # them a divergence above is equally explained by "the references never
    # answer 13 to a DRAW".
    ("d.tm2",     "t", S2, "DRAW 5"),
    ("d.dz2",     "t", S2, f"DRAW STR$({DZ})"),
    ("d.ov2",     "t", S2, f"DRAW STR$({OV})"),
    # Positive control for the whole class: a DRAW that completes moves the work
    # area. Without it every row above is a refusal, and a machine where DRAW does
    # nothing would pass the lot.
    ("d.ok2",     "t", S2, 'DRAW"R10"'),
    # The prefixes, the only shapes where the two halves of the work area
    # disagree (see the w.d.* twins). B = move without drawing, N = draw then
    # restore the position (spec-basic-graphics-g6.md §3).
    ("d.b2",      "t", S2, 'DRAW"BR10"'),
    ("d.n2",      "t", S2, 'DRAW"NR10"'),
    ("d.up2",     "t", S2, 'DRAW"D20U10"'),
    # The string domain, in SCREEN 2 so only C can fire. `d.part2` says the walk
    # is incremental: the R10 takes effect and only then does the Z fail, so a
    # DRAW string is not validated before it is executed.
    ("d.bad2",    "t", S2, 'DRAW"Z"'),
    ("d.part2",   "t", S2, 'DRAW"R10Z"'),
    ("d.marg2",   "t", S2, 'DRAW"M53"'),
    ("d.empty2",  "t", S2, 'DRAW""'),
    # ...and the empty string in the wrong mode: the control that the fix does not
    # move the gate too far down. An empty string has no command that could fail,
    # so if this stops being ERR 5 the gate has fallen past C. It also says the
    # gate is not per-command.
    ("d.empty0",  "t", S0, 'DRAW""'),
    # One DRAW count, two domains. The literal path (`sub/graphics.asm
    # mcl_digits`) accumulates unsigned and refuses only past 65535; the
    # substitution path leaves the tenant for the resident `gdw_want_int` ->
    # `gfx_eval_int16` -> `get_int16_checked`, whose domain is -32768..32767
    # (basic/interp.asm `get_int16_checked`). So `DRAW"BU40000"` and
    # `V=40000:DRAW"BU=V;"` should be the same statement and are not.
    # A sibling question, not this slice's rule: if it diverges it is filed with
    # the row behind it. `d.lit2` makes `d.sub2` mean "the substitution path is
    # narrower" and not "40000 is refused" (the p.edge2 shape: a domain pinned
    # from inside).
    ("d.lit2",    "t", S2, 'DRAW"BU40000"'),
    ("d.sub2",    "t", S2, 'V=40000:DRAW"BU=V;"'),
    # `d.lit2` diverged although written as a control. Both references move the
    # full 40000 (GRPACY 25540); zerobas moves 7232 (58308). 7232 is exactly
    # `signed16(40000*4 mod 65536)/4`, the SCALE model evidence/g6_draw_notes.md
    # §3 fitted, and that notebook's row `40000 -> up 7232` was measured at an
    # explicit `S4`. Nothing asked the boot default.
    # `S4` and "the default" are distinguishable only through the wrap: the
    # multiply is the identity for every n where n*4 does not exceed 65535, so a
    # large count is the only observable that separates them.
    ("d.s8.10",   "t", S2, 'DRAW"S8BU10"'),
    ("d.s2.10",   "t", S2, 'DRAW"S2BU10"'),
    ("d.s4.32k",  "t", S2, 'DRAW"S4BU32767"'),
    ("d.s4.40k",  "t", S2, 'DRAW"S4BU40000"'),
    ("d.def32k",  "t", S2, 'DRAW"BU32767"'),
    # === the boot-default scale state, swept ===============================
    # the control that explains why five correct measurements supported a wrong
    # rule: at a small count the two states are indistinguishable, because the
    # multiply is the identity for every n where n*4 stays inside 16 bits. If
    # `d.def10` diverges, the default is something else entirely.
    ("d.def10",   "t", S2, 'DRAW"BU10"'),
    # ...and the smallest count that separates them: 8192*4 = 32768 is the first
    # product to reach bit 15, so this is the exact edge of the blindness above.
    # Its explicit-S4 twin says the divergence is about the state and not about
    # large counts being mishandled generally.
    ("d.def8k",   "t", S2, 'DRAW"BU8192"'),
    ("d.s4.8k",   "t", S2, 'DRAW"S4BU8192"'),
    # ...and the same default state in the other axis sign and the other axis.
    # `dr_up` negates and `dr_down` does not; a sentinel that only worked
    # through the negating path would be green on every row above.
    ("d.defd40k", "t", S2, 'DRAW"BD40000"'),
    ("d.defr40k", "t", S2, 'DRAW"BR40000"'),
    # === where the boot state lives: the fork the fix's shape depends on ===
    # `DRWANG` is initialised at the same cold-boot hook and `A0` is writable
    # explicitly. The angle cannot be asked directly (its domain is a checked
    # 0..3 and rotate-by-zero is the identity), so these rows borrow the scale's
    # wrap as the readout: if an `A0` (or a `C1`) reads 5 where `d.def32k` reads
    # the full count, the boot state is a shared "no transform yet" flag that any
    # command arms, the sentinel must be written by gdo_a and gdo_c too, and a
    # scale-cell-only fix is wrong. If they read the full count, the two cells
    # are independent.
    ("d.a0.32k",  "t", S2, 'DRAW"A0BU32767"'),
    ("d.c1.32k",  "t", S2, 'DRAW"C1BU32767"'),
    # ...with the two angle rows that say the readout above is honest: A0 is
    # accepted and does nothing, A1 turns U into L (measured, notes §1). Without
    # them `d.a0.32k` agreeing is equally explained by `A0` being ignored.
    ("d.a0.10",   "t", S2, 'DRAW"A0BU10"'),
    ("d.a1.10",   "t", S2, 'DRAW"A1BU10"'),
    # When the state is consulted, in both directions. `d.prev32k` is §4's
    # persistence claim asked at the wrap, the only place it is observable, and it
    # forbids a fix that re-arms per statement. `d.post32k` puts the `S4` after
    # the move: the state is read at the command, so a trailing S must not reach
    # back over the U.
    ("d.prev32k", "t", S2, 'DRAW"S4":DRAW"BU32767"'),
    ("d.post32k", "t", S2, 'DRAW"BU32767S4"'),
    # === `d.s4.8k` diverged although written as the control ================
    # It was there to say the divergence is about the state, not about large
    # counts. At an explicit S4 both references move the full 8192 and zerobas
    # moves -8192. Decomposing the three S4 readings into their 16-bit products
    # ($8000 -> +8192, $FFFC -> -1, $7100 -> +7232) says the product is signed
    # ($FFFC reads as -4) but the sign boundary is at $8001: `$8000` is +32768 on
    # both references. It is the one 16-bit value that is its own two's-complement
    # negation, and `dr_scale`'s `bit 7,h` puts it on the wrong side.
    # A separate defect from the boot default, in the explicit-S arithmetic.
    # These four reach the same product from four different (n,S) pairs, so a
    # green run cannot be "8192 is special".
    ("d.p8.s2",   "t", S2, 'DRAW"S2BU16384"'),
    ("d.p8.s8",   "t", S2, 'DRAW"S8BU4096"'),
    ("d.p8.s1",   "t", S2, 'DRAW"S1BU32768"'),
    ("d.p8.s4b",  "t", S2, 'DRAW"S4BU24576"'),
    # ...and the same product reached through a negative count: the count's sign
    # is already gone by the time the product is judged.
    ("d.p8.neg",  "t", S2, 'DRAW"S4BU-8192"'),
    # The two rows that make it a boundary and not a special case: one step below
    # $8000 is positive on both sides, one step above is negative on both sides.
    # Without them "the references treat $8000 as positive" is equally explained
    # by "the references do not wrap at all up here".
    ("d.p7ffc",   "t", S2, 'DRAW"S4BU8191"'),
    ("d.p8004",   "t", S2, 'DRAW"S4BU8193"'),
    # ...and the product that wraps to zero, with an R5 after it so "the U moved
    # nothing" is distinguishable from "the statement died".
    ("d.p0",      "t", S2, 'DRAW"S4BU16384R5"'),
    # The true minimal discriminator is 8193, not 8192: at S4 the product for 8192
    # is exactly $8000, so `d.def8k` landed on the one count where the two scale
    # states coincide. 8193 is the first count past the boundary. `d.defneg` is
    # its negative-count control: the default state passes a negative count
    # straight through, with no sign question.
    ("d.def8193", "t", S2, 'DRAW"BU8193"'),
    ("d.defneg",  "t", S2, 'DRAW"BU-8192"'),
    # ...and the control that says STR$ reaches a DRAW argument at all, so the
    # d.dz2/d.ov2 divergence is about the pending fault and not about STR$.
    ("d.str2",    "t", S2, 'DRAW"R"+STR$(10)'),
    # `d.str2` diverged too, in a third direction (refs ` 0 , 17 , 4 `, zb
    # ` 5 , 8 , 4 `: the R moves one pixel and then the walk refuses). These four
    # separate the candidate causes: concat in a DRAW argument at all, the leading
    # blank STR$ emits, the concat itself, and a temp descriptor specifically.
    ("d.cat2",    "t", S2, 'DRAW"R"+"10"'),
    ("d.spc2",    "t", S2, 'DRAW"R 10"'),
    ("d.avar2",   "t", S2, 'A$="R"+STR$(10):DRAW A$'),
    ("d.strv2",   "t", S2, 'A$=STR$(10):DRAW"R"+A$'),
    # === the two scale states through the other two argument paths ==========
    # Every scale-state row above reaches `dr_scale` with a literal count.
    # `DRAW"XA$;"` and `DRAW"BU=V;"` do not.
    #
    # The `=V;` path cannot say 40000 (`d.sub2` above): the substitution path
    # leaves the tenant for `gfx_eval_int16`, domain -32768..32767, so `V=40000`
    # is ERR 6 while the literal is fine. `d.eq40k` uses `V=-25536` (40000's
    # int16 face) but carries a second question (does a negative count reach the
    # multiply as $9C40?), so it cannot be the primary discriminator.
    # `d.eq8193` is: 8193 is `d.def8193`'s minimal discriminator, it is positive
    # and fits int16, so it separates never-set from S4 through the substitution
    # path with no domain or sign question attached.
    ("d.eq40k",   "t", S2, 'V=-25536:DRAW"BU=V;"'),
    ("d.eqs4",    "t", S2, 'V=-25536:DRAW"S4BU=V;"'),
    ("d.eqs8",    "t", S2, 'V=-25536:DRAW"S8BU=V;"'),
    ("d.eq8193",  "t", S2, 'V=8193:DRAW"BU=V;"'),
    ("d.eqs48193","t", S2, 'V=8193:DRAW"S4BU=V;"'),
    # The `X` path asks about scope, not domain. The count inside a substring is
    # still literal text, so these cannot move the domain; they ask whether the
    # scale state crosses the substring boundary, in each direction. `d.xs40k` /
    # `d.xss4` set it outside (or not at all) and spend it inside; `d.xsin` sets
    # it inside; `d.xspost` sets it inside and spends it outside, after the
    # substring returns.
    # `d.xspost` has the real fork: if an `S` inside a substring does not persist,
    # the substring has its own state and §4's persistence claim is scoped in a
    # way no row has said. A large count is the only observable (the multiply is
    # the identity below the wrap).
    ("d.xs40k",   "t", S2, 'A$="BU40000":DRAW"XA$;"'),
    ("d.xss4",    "t", S2, 'A$="BU40000":DRAW"S4XA$;"'),
    ("d.xsin",    "t", S2, 'A$="S4BU40000":DRAW"XA$;"'),
    ("d.xspost",  "t", S2, 'A$="S4":DRAW"XA$;BU40000"'),

    # === w.* the other half of the work area ===============================
    # Identical statements to rows above, read through GXPOS/GYPOS instead of
    # GRPACX/GRPACY. spec-basic-graphics-g3.md §11.5 claims a LINE sets both to
    # p2; if a wrong-mode LINE moves one and not the other, a GRPAC-only row set
    # cannot see it, and a fix sited at either half would be scored by rows that
    # never look at the other.
    ("w.s2",      "t", S2, f"LINE {P1}-{P2}"),
    ("w.s0",      "t", S0, f"LINE {P1}-{P2}"),
    ("w.s0.tm",   "t", S0, f"LINE {P1}-({TM},21)"),
    ("w.s2.col",  "t", S2, f"LINE {P1}-{P2},{DZ}"),
    # ...and the p.* rows' GXPOS twins. `gfx_work_area` writes both halves
    # together, so zerobas cannot split them, but that is the claim, not the
    # evidence: LINE's p1 staging once wrote only GRPAC on a row whose GRPAC twin
    # was already green. The references are black boxes and get the same
    # two-halves reading.
    ("w.paint0.off", "t", S0, "PAINT(300,100)"),
    ("w.paint2.off", "t", S2, "PAINT(300,100)"),
    # ...and the half `v.point0` cannot see. `ev_f_point`'s own comment says
    # "POINT is READ-ONLY: it resolves STEP against the last point but does NOT
    # move it", yet three lines below it writes GXPOS/GYPOS as the tenant's
    # marshal target, on the on-screen path only. `v.point0` reads GRPAC, which
    # POINT does not touch on either side, so it is blind to that claim. If a
    # reference's coordinate scan writes GXPOS before the range test (as `PAINT`
    # was measured doing), `w.pt.off` diverges and zerobas's write is on the wrong
    # side of the test.
    ("w.pt.on",   "t", S2, "V=POINT(20,21)"),
    ("w.pt.off",  "t", S2, "V=POINT(300,100)"),
    ("w.pt.step", "t", S2, "V=POINT STEP(1,1)"),
    ("w.ps.off",  "t", S2, "PSET(300,100)"),
    # ...and the twin `v.draw0` never had: a control is honest about the cell it
    # reads, so the GRPAC row gets its GXPOS face here.
    ("w.draw0",   "t", S0, 'DRAW"U10"'),
    # The only shapes where the two halves disagree, so the rows worth spending.
    # `basic/circle.asm gr_c_line` is an own-design match of a quirk recorded
    # only in a scratchpad notebook ("the pending-target cells end at whichever
    # endpoint has the greater y, ties going to the target"), and no gate has
    # asked a reference about it. An upward move is the only shape that separates
    # the two arms:
    #   d.ok2 / w.d.ok2   a plain move   -> both halves take the target
    #   d.b2  / w.d.b2    B (blank)      -> GRPAC moves, GXPOS does not
    #   d.n2  / w.d.n2    N (restore)    -> GXPOS moves, GRPAC does not
    #   d.up2 / w.d.up2   an UP segment  -> GRPAC = target, GXPOS = the START
    # Each half is thus pinned on a statement where the other stays put.
    ("w.d.ok2",   "t", S2, 'DRAW"R10"'),
    ("w.d.b2",    "t", S2, 'DRAW"BR10"'),
    ("w.d.n2",    "t", S2, 'DRAW"NR10"'),
    ("w.d.up2",   "t", S2, 'DRAW"D20U10"'),

    # === n.* negative controls =============================================
    ("n.zork",    "t", S2, "ZORK 1,2"),
    ("n.dzw",     "t", S2, f"WIDTH {DZ}+1"),
    ("n.tmw",     "t", S2, "WIDTH Q$"),
    # The rows that take DRAW out of the picture. `d.dz2`/`d.ov2` showed zerobas
    # answering 13 where both references answer the deferred numeric fault
    # (11 / 6). `ex_draw` can only reach ERR 13 through `jp nc,gfx_typeerr`, i.e.
    # `str_eval` reporting "not a string operand", which a well-formed `STR$(...)`
    # cannot be. So the 13 is predicted to come from upstream, and these two rows
    # carry the same expression with no graphics statement near it. If they
    # diverge, the defect is the string engine's and DRAW is only where it
    # surfaced.
    ("n.strdz",   "t", S2, f"A$=STR$({DZ})"),
    ("n.strov",   "t", S2, f"A$=STR$({OV})"),
    # ...and they agreed, so every ordinary checking reader reports the pending
    # fault correctly and `ex_draw` is the only one that does not. The sibling
    # site decides whether the fix is one edit or a shared rule: `SPRITE$(n)=`
    # (basic/graphics.asm `spr_off`) has the identical order, `jp nc,gfx_typeerr`
    # with `call check_expr_errors` only after it.
    ("n.sprdz",   "t", S2, f"SPRITE$(0)=STR$({DZ})"),
    # `n.sprdz` agreed, so the pending-fault defect is DRAW's alone. But `d.avar2`
    # came back ERR 13 on a statement whose DRAW never runs, so the concat is a
    # separate finding and needs a row with no graphics statement in it.
    ("n.cat13",   "t", S2, 'A$="R"+STR$(10):V=1'),
    ("n.catl",    "t", S2, 'A$="R"+"10":V=1'),
    # The LET is green, so `d.avar2`'s ERR 13 is neither the concat nor (per
    # d.spc2) the space. These two ask whether a bare string variable reaches DRAW
    # at all, and whether one holding a space behaves like the literal that does.
    ("n.drawvar", "t", S2, 'A$="R10":DRAW A$'),
    ("n.drawsp",  "t", S2, 'A$="R 10":DRAW A$'),
    # How far the tenant's "ignorable anywhere" goes. These four bound the
    # whitespace rule a fix has to match: inside a number, between a letter and a
    # sign, before an M operand, and before M's comma (the one site `gdo_m`
    # already skips at).
    ("d.sp.num",  "t", S2, 'DRAW"R1 0"'),
    ("d.sp.sgn",  "t", S2, 'DRAW"R -5"'),
    ("d.sp.m1",   "t", S2, 'DRAW"M 53,37"'),
    ("d.sp.m2",   "t", S2, 'DRAW"M53 ,37"'),

    # === u.* the untrapped face ============================================
    # No seed, so these run in the boot mode, SCREEN 0: the wrong-mode class, for
    # free.
    ("u.s0",      "u", "", f"LINE {P1}-{P2}"),
    ("u.s0.tm",   "u", "", f"LINE {P1}-({TM},21)"),
    ("u.s0.dz",   "u", "", f"LINE {P1}-({DZ},21)"),
    ("u.s0.col",  "u", "", f"LINE {P1}-{P2},{DZ}"),
    ("u.bare",    "u", "", "LINE"),
    ("u.draw0",   "u", "", "DRAW 5"),
    ("u.zork",    "u", "", "ZORK 1,2"),
]

# Positive controls, both readings covered. Each is fixed by something other
# than this slice's claim.
CONTROLS = ("m.s2.ok", "n.zork", "n.dzw", "u.zork")

CONTROL_WANT = {
    # the (X,Y) instrument itself: a clean LINE in SCREEN 2 over a PSET(7,4) seed.
    # No reject anywhere in the row, so no ordering claim can make it fail; if
    # GRPAC did not track the statement this reads (7,4).
    "m.s2.ok": " 0 , 20 , 21 ",
    # a genuine syntax error in a statement that is not LINE: ERR 2, and the
    # seeded last-referenced point is untouched.
    "n.zork":  " 2 , 7 , 4 ",
    # an ordinary numeric fault at a reader that checked long before this slice.
    "n.dzw":   " 11 , 7 , 4 ",
    # the untrapped reading: one message, naming its line, line 30 skipped.
    "u.zork":  "Syntax error in 20",
}

NEGATIVE = {
    "m.s2.ok": "NEGATIVE CONTROL — the (X,Y) instrument: a clean LINE completes",
    "k.15":    "NEGATIVE CONTROL — an in-domain colour is accepted",
    "c.300":   "NEGATIVE CONTROL — off-screen is LEGAL (a silent no-op)",
    "a.b":     "NEGATIVE CONTROL — the ,B form is reachable and accepted",
    "a.cont":  "NEGATIVE CONTROL — the '-' continuation form is accepted",
    "w.s2":    "NEGATIVE CONTROL — the GXPOS instrument: a drawn LINE moves it",
    "p.ok2":   "NEGATIVE CONTROL — a legal PAINT completes and the SEED is what "
               "lands in the work area (the box left it elsewhere)",
    "p.edge2": "NEGATIVE CONTROL — (255,191) is ON-screen: the domain edge from "
               "INSIDE, so p.x256/p.y192 are an edge and not 'all refuse'",
    "g.ps.edge": "NEGATIVE CONTROL — the same edge from inside at the SILENT "
                 "caller: (255,191) plots",
    "g.pt.edge": "NEGATIVE CONTROL — POINT returns a REAL COLOUR (15+1), not "
                 "just -1-or-0, so the g.pt.* readings mean something",
    "g.pt.clear": "NEGATIVE CONTROL — POINT reads the BACKGROUND (4+1) on an "
                  "untouched pixel",
    "d.ok2":   "NEGATIVE CONTROL — a DRAW that COMPLETES moves the work area, "
               "so the d.* refusals are not 'DRAW does nothing'",
    "d.tm2":   "NEGATIVE CONTROL — the references DO answer 13 to a numeric "
               "DRAW argument, in the mode where the gate is out of the way",
    "d.empty2": "NEGATIVE CONTROL — an empty DRAW string is ACCEPTED",
    "d.empty0": "NEGATIVE CONTROL — …and still refused in the wrong mode: the "
                "gate must not fall below the tenant walk",
    "n.zork":  "NEGATIVE CONTROL — a syntax error outside LINE stays ERR 2",
    "n.dzw":   "NEGATIVE CONTROL — one numeric fault at a checking reader",
    "n.tmw":   "NEGATIVE CONTROL — a type fault at a checking reader is 13",
    "v.point0": "NEGATIVE CONTROL — POINT has no precheck: not 'graphics in "
                "SCREEN 0' generally",
    "u.zork":  "NEGATIVE CONTROL — the untrapped reading itself",
}
LABEL_W = 12

# `m.s3` / `v.pset3` now read ` 0 , 20 , 21 ` on all three sides
# (docs/archive/spec-basic-screen3.md). SCREEN 3 draws on both references; it was once
# thought to need "a second rasteriser and a second address/clash model", but the
# BASIC coordinate space is 0..255 x 0..191 exactly as SCREEN 2 (64x48 is the
# hardware cell) and multicolour has no colour table, so there is no second clash
# model.
# PAINT no longer refuses in SCREEN 3 either (docs/archive/spec-basic-paintmc.md):
# adjacent logical pixels share one 4x4 cell, so with the default border B=C the
# first painted cell reads as a border to its own neighbours. Both references
# stop at an already-C cell, so the engine's own-design stop is faithful and only
# the walk's pitch had to change. No row here drives PAINT in SCREEN 3; that
# belongs to `make graphics-acceptance` PHASE H-MC, which owns what PAINT draws,
# as PHASE H does in SCREEN 2 (see this file's DENOMINATOR note).

DEFERRED: dict[str, str] = {
    # Measured, not scored, each with the reason it is out of this slice's reach.
    # `d.lit2` and `d.def32k` are scored (docs/archive/spec-basic-lineerr.md §12): they
    # are the rows the fix was written against, green from the same diff that
    # greens the d.p8.* set; §12 says why the two defects are separate.
}

SENTINELS = ("<NO CAPTURE>", "<NO ECHO>")


def clip_at_prompt(tail: str) -> str:
    """Drop everything from the first row that begins with a prompt token.

    zerobas emits `ZB` with no trailing newline, so the prompt shares a row with
    the next echoed line and `omsx_repl.screen_tail`'s own prompt terminator
    never fires on zb (docs/archive/onerr0-msx1-characterization.md §3.1)."""
    out = []
    for row in tail.split("|"):
        if any(row.startswith(p) for p in omsx_repl.PROMPTS):
            break
        out.append(row)
    return "|".join(out)


GXPOS_ROWS = frozenset(("w.s2", "w.s0", "w.s0.tm", "w.s2.col",
                        "w.paint0.off", "w.paint2.off",
                        "w.pt.on", "w.pt.off", "w.pt.step", "w.ps.off",
                        "w.draw0", "w.d.ok2", "w.d.b2", "w.d.n2", "w.d.up2"))

# A row that is merely slow reads as a divergence. `c.32767` and `c.m32768`
# came back `<NO CAPTURE>` on zb in a short window; at a longer one zerobas
# answers exactly what both references answer (` 0 , 32767 , 21 ` and
# ` 0 , 32768 , 21 `). The cause is a design choice, not a fault: the tenant
# rasterises over the true int16 endpoints and masks per pixel, that mask being
# the clip (spec-basic-graphics-g3.md §3.4/§4.4), so a 32767-pixel span is walked
# pixel by pixel where the references clip first and walk ~250. This probe
# measures error surfaces, so the window is widened for those two rows. Measured:
# 2.5 s no, 12 s yes, 40 s identical to 12 s.
#
# The widening is a `run_gap`, not a `step`. `step` is two knobs under one name:
# the inter-line KEYBUF spacing that guarantees the previous chunk was consumed,
# and the RUN..capture completion budget. Raising `step` charged the window to
# all twelve typing slots too, so each case scheduled 166.5 emulated seconds
# where an ordinary row schedules 43.0. The measurement is about what happens
# after `RUN`, which is what `run_gap` covers; with `step` at the side's default,
# `t = max(t, t_run + run_gap)` puts the capture at `RUN + 12 s`. Verified by
# byte-identical report rows across the 8 shards. These rows capture on signal,
# so a completion that outran 12 s would show up as a fallback in the tally.
SLOW_ROWS = {"c.32767": 12.0, "c.m32768": 12.0}


def program(label: str, kind: str, seed: str, stmt: str) -> list[str]:
    tpl = TRAP_PROG if kind == "t" else UNTRAP_PROG
    rd = GXPOS_RD if label in GXPOS_ROWS else GRPAC_RD
    lines = [ln.format(stmt=stmt, seed=seed, **rd) for ln in tpl]
    # only the trapped template has a terminal point every path reaches.
    return probe_signal.mark_ends(lines) if kind == "t" else lines


# --- capture-on-signal (probes/lib/probe_signal.py) ---------------------------
# Every case is its own boot (`batch=False`), so the scheduled RUN..capture
# budget is a guess (see run_side). The trapped template ends at a single `:END`
# that both paths reach (the handler `RESUME`s onto line 50), so the case
# announces completion itself and the budget becomes a pure failure detector.
#
# The untrapped rows are out of scope, twice over. They are built to abort (the
# statement raises and line 30 is the run-on detector), so control never reaches
# a POKE; and their readout is `screen_tail`, which terminates at the `Ok`/`ZB`
# prompt, exactly the 2 characters a signal-time capture has not printed yet.
# They pass no sentinel rather than being counted as fallbacks.
#
# The trapped rows read through `omsx_repl.result_span`, the text between the
# last `[` and the following `]`; neither prompt is a bracket, so the reading is
# prompt-independent by construction.
#
# The X/Y readings do not violate probe_signal's rule 3 (a mark moves VARTAB, so
# a readout that is an address moves with it): these rows PEEK fixed system
# variables (GRPACX/GRPACY, GXPOS/GYPOS) and report the graphics coordinates
# stored there, not where anything lives.
SIG = probe_signal.Tally()


def read_case(kind: str, raw: str | None) -> str:
    if raw is None:
        return "<NO CAPTURE>"
    if kind == "t":
        v = omsx_repl.result_span(raw)
        return "<NO CAPTURE>" if v is None else v
    t = omsx_repl.screen_tail(raw, "RUN")
    return "<NO ECHO>" if t is None else clip_at_prompt(t)


def run_side(side: str, only: list[str]) -> dict:
    """Run every selected case on one side, each in its own boot.

    Boot-per-case is load-bearing: batching leaks across cases (measured: 30 of
    220 rows move). `evidence/batchcheck.py@3934b4f4d`, batched vs boot-per-case:
        d.defd40k  ' 0 , 7 , 7236 '   vs  ' 0 , 7 , 40004 '
        d.a0.32k   ' 0 , 7 , 5 '      vs  ' 0 , 7 , 32773 '
        d.prev32k  ' 0 , 8 , 4 '      vs  ' 0 , 7 , 5 '
    The d.* rows PEEK system variables (GRPACX/GRPACY, GXPOS/GYPOS) whose values
    survive a case, so a shared boot reads the previous case's graphics
    accumulator instead of this case's seed. Every one of those rows still says
    `ok` in both modes, because all three sides agree on the polluted value too;
    cross-side agreement, which scores every row here, cannot see it, and only
    the both-ways diff can. Batching was the biggest prize in the battery (~210
    boots, 3.2x) and is not available."""
    cfg = SIDES[side]
    out = {}
    for label, kind, seed, stmt in CASES:
        if only and label not in only:
            continue
        kw = {}
        if cfg["diska"]:
            dsk = probe_tmp.tmp(f"zb_line_{side}_{label}.dsk")
            shutil.copy(TEST_DSK, dsk)
            kw["diska"] = dsk
        lines = list(cfg["reset"]) + program(label, kind, seed, stmt) + ["RUN"]
        # `run_gap`, not `step` -- see SLOW_ROWS. It is a minimum and never pulls a
        # capture earlier, so a row without an entry is untouched.
        gap = SLOW_ROWS.get(label)
        # A fresh `so` per call: each case is its own boot and every boot indexes
        # from 0, so one dict reused across the loop would hold a single entry and
        # the tally would silently under-count.
        so: dict = {}
        sn = probe_signal.kwargs(so) if kind == "t" else {}
        caps = omsx_repl.run_cases(
            cfg["machine"], [("direct", lines)],
            batch=False, reset=(), boot=cfg["boot"], step=cfg["step"], run_gap=gap,
            **kw, **sn)
        SIG.add(so, label=f"{side}:{label}")
        out[label] = read_case(kind, caps[0])
    return out


DENOMINATOR = (
    "(WHERE IN `LINE` A FAULT HAPPENS) x (WHAT KIND OF FAULT IT IS), crossed "
    "with the SCREEN MODE. The POSITION axis is swept structurally rather than "
    "sampled: LINE's grammar is `LINE [[STEP](x1,y1)] - [STEP](x2,y2) "
    "[,[c][,B|BF]]`, so every slot that reaches a VALUE is x1, y1, x2, y2 and "
    "c -- all five carry a type fault (t.*) and the first four plus c carry a "
    "deferred numeric one (o.*) -- and every slot that can END where a value "
    "was required is swept by a.* (bare, p1 only, a bare '-', an empty x or y, "
    "a trailing comma after the colour, and a box field with no keyword), which "
    "is every path through ex_line_gfx and parse_coord. The FAULT axis is the "
    "four distinct pending codes 11/6/5/13 (each contributing 0 so the row "
    "says WHICH fault survived), plus the coercion's own ERR 6 alone and "
    "TOGETHER with a pending code -- the pair that says which of the two is "
    "consulted first. The MODE axis is complete for an MSX1: 0, 1, 2, 3. The "
    "VALUE domain sweeps the int16 edges (32767/32768, -32768/-32769), past "
    "int16 (70000), off-screen-but-legal (300, -1), and the fractional "
    "boundary in a slot where truncate-vs-round is visible in GRPAC. NOT "
    "swept: what LINE DRAWS once it is accepted (`make graphics-acceptance` "
    "owns that, spec-basic-graphics-g3.md), the box tenant's clipping, and "
    "PAINT/CIRCLE's own colour domains (spec-basic-graphics-g4/g5). The d.* "
    "class extends the POSITION axis to the one verb whose mandatory argument "
    "is not a coordinate: DRAW's grammar is `DRAW <string expression>`, so the "
    "slots are the EXPRESSION (swept for all three fault kinds it can carry -- "
    "13 from a numeric literal and from both type-mismatch sites, 11 and 6 "
    "through STR$) and the STRING's own command language (an unknown letter, a "
    "command whose operand is missing, a partial walk that faults after a move "
    "has already taken effect, and the empty string), crossed with the modes "
    "DRAW is legal and illegal in. Its work area is swept through BOTH halves "
    "on the three shapes where they DISAGREE -- the B prefix, the N prefix and "
    "an upward segment. The SCALE STATE is swept across all three of DRAW's "
    "argument paths, not just the literal one: a large count reaches "
    "dr_scale as a literal (d.def*/d.s4.*), through `=V;` substitution "
    "(d.eq*, entered at 8193 so the count is positive and inside int16, and "
    "again at -25536 = 40000's int16 face) and through an `X` substring "
    "(d.xs*), with the S set OUTSIDE, INSIDE, and inside-then-spent-outside "
    "-- that last one being the only row that can say whether a substring has "
    "its own state. A large count is the only observable for any of it, since "
    "the multiply is the identity below the wrap. NOT swept: what DRAW DRAWS "
    "once accepted (spec-basic-graphics-g6.md and its notebook own that), the "
    "A/C/X commands' own ARGUMENT domains (S's is swept, by the rows above; "
    "X's is not -- these rows use X to carry the scale question, and never ask "
    "what X itself accepts), and the coroutine's second and later substitution "
    "round trips."
)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="D-LINERR: LINE's wrong-mode refusal, and its whole error "
                    "surface")
    ap.add_argument("--sides", default="vg8020,cf3300,zb")
    ap.add_argument("--only", default="")
    ap.add_argument("--gate", action="store_true",
                    help="exit 1 unless every row agrees across sides")
    a = ap.parse_args()

    sides = [s for s in a.sides.split(",") if s]
    only = [o for o in a.only.split(",") if o]
    for s in sides:
        if s not in SIDES:
            sys.stderr.write(f"unknown side {s!r}\n")
            return 2

    results = {s: run_side(s, only) for s in sides}
    print(SIG.line())
    present = [lab for lab, _, _, _ in CASES
               if any(lab in results[s] for s in sides)]

    print("D-LINERR — LINE's SCREEN-mode refusal is the LAST thing it does    "
          f"sides: {', '.join(sides)}")
    print("=" * 78)

    bad = []
    for ctl in CONTROLS:
        if ctl not in present:
            continue
        for s in sides:
            got = results[s].get(ctl)
            if got != CONTROL_WANT[ctl]:
                bad.append((ctl, s, got))
    if bad:
        for lab, s, got in bad:
            print(probe_report.row("FAIL", lab, LABEL_W, {s: got},
                                   "   [POSITIVE CONTROL]"))
            print(f"        wanted {CONTROL_WANT[lab]!r}")
        print("\n*** A POSITIVE CONTROL FAILED, so nothing below it was "
              "measured.\n"
              "    m.s2.ok = the (X,Y) INSTRUMENT — GRPACX/GRPACY track the "
              "statement, and\n"
              "              a LINE that COMPLETES overwrites the PSET(7,4) "
              "seed. If this\n"
              "              is red, every X,Y reading below it is "
              "meaningless.\n"
              "    n.zork  = a syntax error OUTSIDE LINE is still ERR 2, and "
              "the seed holds.\n"
              "    n.dzw   = an ordinary numeric fault reports its OWN code "
              "(11).\n"
              "    u.zork  = the UNTRAPPED reading — ONE message, naming its "
              "line.\n"
              "    🔴 None of the four can fail because this slice's claim is "
              "wrong: three\n"
              "    contain no reject at all, and the fourth is not a LINE.\n"
              "    🔴 CLASSIFY BY WHICH SIDE FAILED: red on a REFERENCE is a "
              "broken fixture\n"
              "    (report it, score nothing); red on zb is an ordinary "
              "divergence that\n"
              "    belongs in the row set, not in the control set.\n"
              "    Check build/*.rom, `make machines` and `make "
              "latch-check`, THEN\n"
              "    re-read the rows. Exit 2 (not 1) = the instrument was "
              "broken.")
        for lab in present:
            vals = {s: results[s][lab] for s in sides if lab in results[s]}
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   "   (not scored)"))
        print(probe_report.footer(len(bad) + len(present), 0,
                                  "NOT MEASURED (a positive control failed)"))
        return 2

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

    agree = dis = refsplit = deferred = 0
    for lab in present:
        vals = {s: results[s][lab] for s in sides if lab in results[s]}
        ok = len(set(vals.values())) == 1 and len(vals) > 1
        if any(v in SENTINELS for v in vals.values()):
            ok = False
        refs = {vals[s] for s in ("vg8020", "cf3300") if s in vals}
        if lab in DEFERRED:
            deferred += 1
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   f"   [{DEFERRED[lab]}]"))
            continue
        agree += ok
        dis += not ok
        note = "   [POSITIVE CONTROL]" if lab in CONTROLS else ""
        if lab in NEGATIVE:
            note = f"   [{NEGATIVE[lab]}]"
        if len(refs) > 1:
            refsplit += 1
            note += "   [REFERENCES DISAGREE — no oracle for this row]"
        print(probe_report.row("ok" if ok else "DIFF", lab, LABEL_W, vals, note))

    print(probe_report.footer(len(present), len(present) - deferred,
                              f"{agree} agree, {dis} diverge, "
                              f"{deferred} deferred (not scored)"))
    print("=" * 78)
    print(f"{agree}/{agree + dis} readings agree "
          f"({len(CASES)} cases, {len(CONTROLS)} positive controls, "
          f"{len(NEGATIVE)} negative controls, "
          f"{refsplit} row(s) with no oracle, "
          f"{len(DEFERRED)} DEFERRED row(s) measured but not scored)")
    print("READING: trapped rows are `[ ERR , GRPACX , GRPACY ]` — the error "
          "code and the LAST-REFERENCED POINT the statement left behind, "
          "captured in the handler over a `PSET(7,4)` seed. (7,4) = LINE moved "
          "nothing; (11,12) = the first endpoint was staged and it then died; "
          "(20,21) = it ran to completion. The w.* rows read GXPOS/GYPOS "
          "instead — the OTHER half of the work area, same statements. "
          "Untrapped rows are the clipped screen tail of `RUN`.")
    print("SIDES: vg8020,cf3300,zb — LINE, PSET, SCREEN, ON ERROR, ERR, RESUME "
          "and PEEK are core MSX-BASIC, present on every MSX1, so BOTH "
          "references are legitimate oracles for every row here")
    print("DENOMINATOR: " + DENOMINATOR)
    if a.gate and dis:
        sys.stderr.write(f"lineerr: {dis} reading(s) diverge\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
