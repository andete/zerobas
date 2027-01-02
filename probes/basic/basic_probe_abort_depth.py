#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CUR-D untrapped-abort acceptance (docs/archive/spec-basic-abort-depth.md).

Also home to the two RUN-LOOP-EXIT slices, which are the same class and share
this file's readout: D-CONTD (`cont_*`, docs/archive/spec-basic-cont-depth.md — CONT
re-enters at the wrong stack depth) and D-CONTR (`cont2_*`,
docs/archive/spec-basic-cont-record.md — the run loop records a CONT resume point at
EVERY run stop). 49 rows total.

VG-8020 differential over the UNTRAPPED abort path: raise an error from BELOW
statement-handler depth with NO handler armed, and compare what the user
actually sees on screen.

⚠️ NOT ONE ROW MAY ARM `ON ERROR`. That is the entire point of this probe and
it is why it exists as a separate gate from `basic_probe_intarg.py`.
`raise_error` has two branches: the TRAP branch resets SP (`ld sp,(SAVSTK)`)
and jumps to the handler, and the ABORT branch prints and returns. Arming a
handler selects the trap branch -- the one that was always correct. The 36
asserted rows of the intarg gate all arm `ON ERROR GOTO` and read `ERR`, and
they were ALL PASS on the same build where `WIDTH 99999` typed at the prompt
printed no error at all and left the screen unusable. An `ON ERROR` added to
this file would silently turn it into a second copy of that gate.

⚠️ EVERY VALUE ROW IS BRACKET-DELIMITED (`PRINT "[";...;"]"`). The junk an
aborted statement leaves behind can be WHITESPACE -- `SPACE$(-1)` returned into
`fn_space` with A=5 and built a five-space string -- and a right-stripped
screen scrape reads that as clean. The brackets are load-bearing, not cosmetic.

READOUT. The comparison is the echo-anchored tail (the rows between the echoed
command and the closing prompt), because the RAW scrape can never match across
the two machines -- they carry different prompts and the reference paints a
function-key row. The raw scrape is captured anyway and printed on failure,
because it is the only readout that shows the severe symptom: when `WIDTH 300`
returns into `ex_width` with A=5 the screen is re-inited to width 5, and the
tail readout reports `<no echo>` because the echo it anchors on is gone.

Boot-per-case throughout: the WIDTH rows leave the machine unusable by
construction, so they cannot share a boot with anything.

Message CASE is folded before comparison. zerobas ships two spellings of the
same message on purpose -- lowercase house style, and the reference-verbatim
capitalised text on the arrays path (basic/arrays.asm@4d35b6d:44) -- so `overflow` vs
`Overflow` is a documented divergence, not this slice's subject.
"""
from __future__ import annotations
import argparse, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import omsx_repl  # noqa: E402

REF_MACHINE = "Philips_VG_8020"
ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")

COLS, ROWS = 40, 24

# (label, lines). The CONTROL rows come first and are read first: they prove
# the abort mechanism is reachable and the readout works before any other row
# is read as a finding.
CASES = [
    # --- controls -------------------------------------------------------------
    ("ctl_value",    ['CLS', 'PRINT "[";LEN("abc");"]"']),
    ("ctl_abort",    ['CLS', 'PRINT "[";ASC("");"]"']),
    # --- S-AD-2: the FIRST line after a cold boot, no CLS prologue ------------
    # SAVSTK is written by dl_cmd/run_prog immediately before the run loop is
    # entered and is NOT initialised at boot; this row is the measurement that
    # the anchor is live on the very first statement a machine ever runs.
    ("boot_first",   ['PRINT "[";ASC("");"]"']),
    # --- get_byte_arg callers (the four the roadmap knew about) ---------------
    ("width_ill",    ['CLS', 'WIDTH 300']),
    ("width_ovf",    ['CLS', 'WIDTH 99999']),
    ("space_neg",    ['CLS', 'PRINT "[";SPACE$(-1);"]"']),
    ("space_ovf",    ['CLS', 'PRINT "[";SPACE$(99999);"]"']),
    ("string_neg",   ['CLS', 'PRINT "[";STRING$(-1,65);"]"']),
    ("string_ovf",   ['CLS', 'PRINT "[";STRING$(99999,65);"]"']),
    ("string_chr",   ['CLS', 'PRINT "[";STRING$(5,256);"]"']),
    ("on_ill",       ['CLS', 'ON 256 GOTO 10']),
    ("on_ovf",       ['CLS', 'ON 99999 GOTO 10']),
    # --- ev_ff_arg leaves (the five the roadmap did NOT know about) ----------
    ("stick_ill",    ['CLS', 'PRINT "[";STICK(9);"]"']),
    ("strig_ill",    ['CLS', 'PRINT "[";STRIG(9);"]"']),
    ("vpeek_neg",    ['CLS', 'PRINT "[";VPEEK(-1);"]"']),
    ("vpeek_ill",    ['CLS', 'PRINT "[";VPEEK(16384);"]"']),
    ("peek_ovf",     ['CLS', 'PRINT "[";PEEK(99999);"]"']),
    ("inp_ovf",      ['CLS', 'PRINT "[";INP(99999);"]"']),
    ("vpoke_ill",    ['CLS', 'VPOKE 16384,0']),
    # --- S-AD-3: raised from inside a PAGE-0 overflow ROM TENANT ------------------
    # The string engine (overflow/strheap.asm) refuses when the string space is full;
    # `tenant_str` pins the message and `tenant_after` that the machine is still
    # usable. The array rows raise from main, two levels inside an expression.
    ("tenant_str",   ['CLS', 'CLEAR 10:PRINT "[";STRING$(50,"A");"]"']),
    ("tenant_after", ['CLS', '10 CLEAR 10:ON ERROR GOTO 40', '20 PRINT "[";STRING$(50,"A");"]"',
                      '40 PRINT "[";ERR;LEFT$("AB",1);"]":END', 'RUN']),
    ("ary_sub",      ['CLS', 'DIM Q(3):PRINT "[";Q(9);"]"']),
    ("ary_sub_run", ['CLS', '10 DIM Q(3)', '20 PRINT "[";Q(9);"]"',
                      '30 PRINT "[NOTREACHED]"', 'RUN']),
    # --- run mode: the " in <line>" suffix must survive the unwind -----------
    ("run_suffix",   ['CLS', '10 PRINT "[";ASC("");"]"', 'RUN']),
    ("run_below",    ['CLS', '10 PRINT "[";SPACE$(-1);"]"', 'RUN']),
    # --- D-CONTD: CONT re-enters the run loop (docs/archive/spec-basic-cont-depth.md) -
    # Same class as everything above -- a `ret` that only unwinds correctly at
    # ONE depth -- which is why these live here and not in the error-trap probe.
    # `ex_cont` used to re-enter with a bare `jp rp_lp` from STATEMENT depth
    # (it is reached from inside the loop's own `call exec`), leaving a stale
    # frame underneath; the loop's exit `ret` then landed back inside the loop
    # body. After an END that re-entry hit ENDFLAG=1 and ret'd again -- CLEAN BY
    # LUCK -- but off the $0000 link it advanced to a "next line" from an HL
    # still on the end marker: `[R1] | illegal function call in 3346`.
    #
    # ⚠️ THE READOUT IS WHY THIS IS GATEABLE AT ALL. The defect prints the RIGHT
    # ANSWER and derails AFTER it, so a marker-only comparison scores it as
    # agreement (it was found by a CONTROL row of the D-ONELIN battery, not by
    # anything aimed at CONT). The echo-anchored TAIL sees both the value and
    # the junk after it. Bracket-delimited like every other row here.
    #
    # ⚠️ Six of the eight are MUST-NOT-CHANGE rows, and that is deliberate: the
    # fix DISCARDS A STACK FRAME, so its risk is not "does the symptom go away"
    # but "what else was living on that frame".
    ("cont_falloff", ['CLS', '10 STOP', '20 B=1', '30 PRINT "[";1;"]"',
                      'RUN', 'CONT']),
    ("cont_end",     ['CLS', '10 STOP', '20 B=1', '30 PRINT "[";1;"]"',
                      '40 END', 'RUN', 'CONT']),
    # must NOT: END swallows the rest of its own line, before AND after the fix.
    # If the stray re-entry had resumed statement parsing at HL (the hypothesis
    # this row REFUTED), this would print [9] too.
    ("cont_after_end_stmt",
                     ['CLS', '10 STOP', '20 B=1', '30 PRINT "[";1;"]"',
                      '40 END:PRINT "[";9;"]"', 'RUN', 'CONT']),
    # must NOT break: GOSUB/FOR frames live in their own RAM stacks (GSP/FSP),
    # not the Z80 stack -- so resetting SP must leave them intact. Measured, not
    # assumed.
    ("cont_gosub_live",
                     ['CLS', '10 GOSUB 100', '20 PRINT "[";1;"]"', '30 END',
                      '100 STOP', '110 RETURN', 'RUN', 'CONT']),
    ("cont_for_live",
                     ['CLS', '10 FOR I=1 TO 2', '20 STOP', '30 NEXT',
                      '40 PRINT "[";1;"]"', 'RUN', 'CONT']),
    # must NOT: the fix discards exec's frame, so the rest of the typed line is
    # dropped -- which is what the REFERENCE does. Had the reference run it, the
    # fix would have been wrong.
    ("cont_rest_of_line",
                     ['CLS', '10 STOP', '20 B=1', '30 PRINT "[";1;"]"',
                      '40 END', 'RUN', 'CONT:PRINT "[";9;"]"']),
    # CONTROLS: the SAME exit reached by the two entries that were always at the
    # right depth. Without these the rows above could be measuring the $0000
    # link itself rather than how CONT enters.
    ("cont_ctl_run", ['CLS', '10 B=1', '20 PRINT "[";1;"]"', 'RUN']),
    ("cont_ctl_goto", ['CLS', '10 STOP', '20 B=1', '30 PRINT "[";1;"]"',
                       'RUN', 'GOTO 20']),
    # --- D-CONTR: the run loop records a resume point at EVERY run stop -------
    # docs/archive/spec-basic-cont-record.md. The sibling of D-CONTD above, and it lives
    # here for the same three reasons: the echo-anchored TAIL readout, boot-per-
    # case, and untrapped aborts are what this file exists for. NOT ONE OF THESE
    # ROWS MAY ARM `ON ERROR` either -- the cont2_err* rows raise UNTRAPPED.
    #
    # ⚠️ NINE OF THE EIGHTEEN ARE MUST-NOT-CHANGE ROWS, and they carry the risk:
    # the slice makes FOUR stops record and stops CONT consuming, so what can go
    # wrong is not "does END continue" but "what ELSE now leaves, keeps, or
    # destroys a resume point". Six of the nine were SAME before the fix.
    #
    # ⚠️ Every value is bracket-delimited and every row is a two-machine
    # differential; a row whose reference answer is a SILENT `Ok` compares as an
    # EMPTY tail, which is exactly why the raw scrape is printed on failure.
    #
    # --- which stops record, and WHERE the resume point points ---------------
    # END records, and CONT resumes at the next line.
    ("cont2_end_next",
                     ['CLS', '10 A=1', '20 END', '30 PRINT "[";3;"]"',
                      'RUN', 'CONT']),
    # THE DISCRIMINATOR for END's position: the point is MID-LINE, immediately
    # after the END token -- so the rest of END's OWN line runs first ([9]) and
    # only then the next line ([2]). "Resume at the next line" loses [9];
    # "resume at the END token itself" runs nothing at all.
    ("cont2_end_rest",
                     ['CLS', '10 END:PRINT "[";9;"]"', '20 PRINT "[";2;"]"',
                      'RUN', 'CONT']),
    # Falling off the $0000 link records too: CONT resumes there, re-detects
    # end-of-program and returns to Ok SILENTLY -- an EMPTY tail, not
    # "can't continue".
    ("cont2_falloff",
                     ['CLS', '10 A=1', '20 PRINT "[";2;"]"', 'RUN', 'CONT']),
    # ...and the point is never consumed, so the 2nd and 3rd CONT are silent too.
    ("cont2_twice",  ['CLS', '10 A=1', '20 END', '30 PRINT "[";3;"]"',
                      'RUN', 'CONT', 'CONT']),
    ("cont2_thrice", ['CLS', '10 A=1', '20 END', '30 PRINT "[";3;"]"',
                      'RUN', 'CONT', 'CONT', 'CONT']),
    # An UNTRAPPED ABORT is a run stop as well: CONT re-raises the same error.
    ("cont2_err",    ['CLS', '10 A=ASC("")', '20 PRINT "[";2;"]"',
                      'RUN', 'CONT']),
    # THE DISCRIMINATOR for the abort's position: SAVTXT, the FAILING STATEMENT'S
    # own start -- NOT the line start. If it were the line start, [7] would print
    # a SECOND time before the error. It must not.
    ("cont2_err_mid",
                     ['CLS', '10 PRINT "[";7;"]":B=ASC("")', '20 PRINT "[";2;"]"',
                      'RUN', 'CONT']),
    ("cont2_err_twice",
                     ['CLS', '10 A=ASC("")', '20 PRINT "[";2;"]"',
                      'RUN', 'CONT', 'CONT']),
    # RESUME without error (ERR 22) records too.
    ("cont2_err22",  ['CLS', '10 RESUME', '20 PRINT "[";2;"]"', 'RUN', 'CONT']),
    # --- must NOT: DIRECT mode records NOTHING and INVALIDATES NOTHING -------
    # cont2_typed_stop is the one that was RED before the fix: do_break's old
    # `xor 1` on DIRECTF INVALIDATED. The row that justified that gate was taken
    # with nothing live, where invalidate and do-nothing are indistinguishable.
    ("cont2_typed_stop",
                     ['CLS', '10 STOP', '20 PRINT "[";2;"]"', 'RUN',
                      'STOP', 'CONT']),
    ("cont2_typed_end",
                     ['CLS', '10 STOP', '20 PRINT "[";2;"]"', 'RUN',
                      'END', 'CONT']),
    ("cont2_typed_err",
                     ['CLS', '10 STOP', '20 PRINT "[";2;"]"', 'RUN',
                      'PRINT "[";ASC("");"]"', 'CONT']),
    ("cont2_typed_keep",
                     ['CLS', '10 STOP', '20 PRINT "[";2;"]"', 'RUN',
                      'PRINT "[";8;"]"', 'CONT']),
    # must NOT: the point MOVES to each new stop (Break in 10, then Break in 20).
    ("cont2_restop", ['CLS', '10 STOP', '20 STOP', '30 PRINT "[";3;"]"',
                      'RUN', 'CONT', 'CONT']),
    # --- must NOT: the three negatives that must STAY negative ---------------
    ("cont2_norun",  ['CLS', 'CONT']),
    ("cont2_new",    ['CLS', '10 STOP', '20 PRINT "[";2;"]"', 'RUN',
                      'NEW', 'CONT']),
    ("cont2_end_only", ['CLS', 'END', 'CONT']),
    # CONTROL: the ONE stop that already recorded before this slice, unchanged.
    ("cont2_ctl_stop",
                     ['CLS', '10 STOP', '20 PRINT "[";2;"]"', 'RUN', 'CONT']),
]


def capture(machine, lines, label=""):
    """-> (tail, raw). `tail` is the compared readout; `raw` is diagnostic.

    ONE retry on an apparatus timeout, and it announces itself. This matrix is
    46 boots and `omsx_repl.run_case` raises SystemExit on a timeout, so a
    single host-level flake (openMSX intermittently hanging at launch, seen
    2026-07-28) would otherwise discard the whole run. A retry that ALSO times
    out is left to propagate: a real hang must stay loud, and a silent retry
    loop would turn a wedged machine into a slow green."""
    try:
        scr = omsx_repl.run_case(machine, "direct", lines)
    except SystemExit as e:
        print(f"      APPARATUS: {e} on {label or lines[-1]!r} — retrying ONCE")
        sys.stdout.flush()
        scr = omsx_repl.run_case(machine, "direct", lines)
    if scr is None:
        return None, None
    rows = [scr[r * COLS:(r + 1) * COLS] for r in range(ROWS)]
    raw = "|".join(r.rstrip() for r in rows if r.strip())
    tail = omsx_repl.screen_tail(scr, lines[-1])
    return (tail if tail is not None else "<no echo>"), raw


def norm(s):
    """Fold message case (the documented two-spelling divergence, spec §7).
    Runs of spaces are COLLAPSED but never dropped, so whitespace-only junk
    still differs from no junk at all."""
    if s is None:
        return None
    return " ".join(s.casefold().replace("|", " | ").split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default=REF_MACHINE)
    ap.add_argument("--zb-machine", dest="zb_machine", default=ZB_MACHINE)
    ap.add_argument("--only")
    ap.add_argument("--gate", action="store_true",
                    help="fail on any divergence (the standing gate); without "
                         "it every row is reported as a straight differential")
    args = ap.parse_args()

    npass = ntot = 0
    for label, lines in CASES:
        if args.only and args.only not in label:
            continue
        ref_t, ref_r = capture(args.machine, lines, label)
        zb_t, zb_r = capture(args.zb_machine, lines, label)
        same = ref_t is not None and zb_t is not None and norm(ref_t) == norm(zb_t)
        ntot += 1
        npass += 1 if same else 0
        print(f"{'PASS' if same else 'FAIL':5} {label:19} {lines[-1][:32]:32} "
              f"{'SAME' if same else 'DIFF'}")
        if not same:
            print(f"        ref tail: {ref_t!r}")
            print(f"        zb  tail: {zb_t!r}")
            print(f"        zb  raw : {zb_r!r}")
        sys.stdout.flush()

    print(f"\n{npass}/{ntot} rows agree with the reference")
    if ntot == 0:
        print("APPARATUS FAILURE: no rows ran")
        return 1
    if args.gate and npass != ntot:
        print("SOME FAILED")
        return 1
    print("ALL PASS" if npass == ntot else "REPORTED (not gated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
