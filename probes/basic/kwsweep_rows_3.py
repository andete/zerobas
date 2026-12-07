# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 3 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # -------------------------------------------------- suspected MISSING words
    # Console / cursor. All three fail the same way if absent: the word parses as
    # a numeric variable (0) or an array, so the probe must make 0 the WRONG
    # answer rather than a plausible one.
    # COLUMN ONLY, not `LOCATE 10,0`. The first design used row 0 — and on the
    # reference the feature under test then MOVED THE CURSOR ONTO THE ECHOED
    # COMMAND and overprinted it, so screen_tail could not find the echo and the
    # reference row came back ?noecho/UNREADABLE. The probe was destroying its own
    # anchor. `LOCATE 10` keeps output on the current row, just indented.
    ("locate",  "locate 10,0",
     'LOCATE 10:PRINT"[X]"',                         "direct",
     "FORM:column absent => `LOCATE 10` is a bare word + juxtaposition => syntax "
     "error; real => `[X]` indented to column 10"),
    # 🌾 D-KWBREADTH batch 5: the row above uses the ONE-argument form and reads the
    # marker's INDENTATION. The ROW argument is untouched, and CSRLIN reads it back
    # EXPLICITLY rather than by column-counting -- the form already recorded as
    # decisive beside the `csrlin` row, because a SET row admits no scroll history.
    # 🔴 AND IT MUST BE ANCHORED WITH `CLS`, WHICH THE `csrlin` ROW BELOW ALREADY
    # SAYS IN SO MANY WORDS. Written without it this row came back DIVERGENT on its
    # FIRST sweep -- and the VALUES AGREED: ref `|||[ 5 ]` vs zb `||||[ 5 ]`, three
    # wrap pipes against four. `LOCATE` MOVES THE CURSOR, so the blank lines ahead
    # of the output depend on ambient screen state and the row measures SCREEN
    # GEOMETRY rather than the keyword. `csrlin`'s note carries both the diagnosis
    # ("the VALUE is ambient scroll state") and the remedy ("Anchored with CLS all
    # three agree everywhere") -- a warning sitting two rows away that this row
    # walked straight into.
    # ⚠️ AND THE `CLS` THEN COSTS THE ECHO, WHICH IS THE NEXT TRAP IN THE SAME
    # CORNER: anchored but untagged, the row came back UNREADABLE `?noecho` on BOTH
    # sides, because CLS erases the echoed command the capture keys on. `NOECHO:`
    # exists for exactly that and the row is captured by its own unique marker.
    ("locate_b", "locate 0,5",   'CLS:LOCATE 0,5:PRINT"[N";CSRLIN;"]"',       "stored",
     "NOECHO:[N " "FORM:row the ROW argument, read back through CSRLIN -- `[N 5 ]`. The "
     "`locate` row sets only a COLUMN and scores the marker's indentation; CLS "
     "anchors the cursor so this reads the ROW and not the scroll history."),
    # 🌾 D-KWBATCH1: THE OMITTED POSITION, WHICH IS THE COLOR SHAPE AGAIN. An
    # omitted LOCATE axis KEEPS its current value (basic/missing.asm `mot_go` records the
    # measurement), so `LOCATE ,7` after `LOCATE 9,3` must move the ROW to 7 and
    # LEAVE the column at 9. A parser that shifted the argument left would put 7 in
    # the COLUMN -- and neither `locate` nor `locate_b` could see that, because each
    # supplies its axis in the position the shift would read anyway.
    ("locate_c", "locate ,7",
     'CLS:LOCATE 9,3:LOCATE ,7:A=CSRLIN:B=POS(0):PRINT"[0b";A;B;"]"', "stored",
     "NOECHO:[0b FORM:omitted-column `[0b 7  9 ]` -- the ROW moved and the COLUMN "
     "did not. CLS anchors the cursor first, because LOCATE moves it and an "
     "unanchored row measures scroll history (the trap `locate_b`'s note records)."),
    # 🔪 D-LOCCSR: the FOURTH form, which basic/missing.asm's O-3 declined as
    # "a write nobody reads". That was a claim about THIS TREE; the reference
    # writes CSRSW ($FCA9) and a row can read it. The sentinel is the control --
    # a cell reading 0 after `LOCATE ,,0` proves nothing unless it held 99 first.
    # ⚠️ `,,2` IS IN THE ROW BECAUSE THE VALUE IS FOLDED: both references store 1
    # for it, where SCREEN's neighbouring switch stores its byte RAW (screenkw_d,
    # `,,2` -> 2). Two adjacent work-area switches, two different rules -- so this
    # row would pass on an implementation copied from that one, and does not.
    ("locate_d", "locate ,,1",
     'C=PEEK(&HFCA9):POKE&HFCA9,99:LOCATE,,0:A=PEEK(&HFCA9):LOCATE,,1:B=PEEK(&HFCA9):LOCATE,,2:D=PEEK(&HFCA9):POKE&HFCA9,C:PRINT"[0e";A;B;D;"]"',
     "stored",
     "NOECHO:[0e FORM:cursor-switch the CURSOR-SWITCH argument, read back through "
     "CSRSW ($FCA9) against a POKEd sentinel. `[0e 0  1  1 ]` -- the third value "
     "is what says the byte is FOLDED to 0/1 rather than stored raw. "
     "🔴 IT SAVES AND RESTORES CSRSW, AND THAT IS NOT TIDINESS: this row is the "
     "first thing in the tree that makes the cell LIVE, and leaving the cursor "
     "enabled changed what the harness typed and read -- 60 keywords went MISSING "
     "in the batch, every one of them printing its CORRECT value and then `Type "
     "mismatch` from the NEXT typed line. In isolation they all passed. A row that "
     "moves global machine state has to put it back, or it measures its "
     "successors."),
    ("csrlin",  "a=csrlin",
     # ⚠️ THIS ROW'S "DIVERGENT" IS A PROBE ARTIFACT, NOT A FAITHFULNESS BUG,
     # and it cannot be pinned here. CSRLIN is a POSITION, so with no leading
     # CLS the row reports wherever the boot banner and the batch's own
     # scrolling left the cursor. Measured: unpinned it reads ref 4 vs zb 3 in
     # this batch and ref 9 vs zb 7 in a differently scrolled one -- the
     # REFERENCE disagreeing with itself is the proof that the row is reading
     # ambient state. Prefix `CLS:` and both machines answer 2, with or without
     # a WIDTH pin.
     #
     # But CLS cannot be used HERE: this probe's readout anchors on the typed
     # ECHO, and CLS erases it -- the row then reads '' on both sides and
     # classifies UNREADABLE, which is strictly worse than a divergence you can
     # explain (tried, 2026-07-27). The two requirements are incompatible for
     # this one row, so it stays unpinned and stays explained.
     #
     # CSRLIN itself is CORRECT and properly gated elsewhere: cursor-acceptance
     # 67/67 covers it at a pinned WIDTH 40 + CLS across six cases
     # (docs/cursor-vg8020-characterization.md §2). Treat this row as evidence
     # that CSRLIN is PRESENT, never as evidence about its value.
     #
     # 🟢 SO IT IS NOW SCORED **WEAK**, WHICH IS WHAT THE PARAGRAPH ABOVE HAS
     # BEEN ARGUING FOR WITHOUT USING THE WORD (D-WAITGAP, 2026-09-07). A row
     # that is evidence of PRESENCE and never of VALUE is this probe's own
     # definition of WEAK, and `time` already uses it. The cost of leaving it
     # DIVERGENT was not cosmetic: the sweep read `DIVERGENT=1` permanently, so
     # the headline could not move if CSRLIN ever really broke, and a count that
     # is always 1 teaches its readers to skip it.
     'PRINT:PRINT:PRINT"[";CSRLIN;"]"',              "direct",
     "WEAK: absent => variable CSRLIN reads 0; real => the (non-zero) cursor "
     "row -- but the VALUE is ambient scroll state, so only the non-zero-ness "
     "is a reading. Scored WEAK for the reason the block above gives, and "
     "measured 2026-09-07 (D-WAITGAP, scratchpad/csrlin_probe.py): on THIS row "
     "the two REFERENCES disagree with EACH OTHER -- vg8020 11, cf3300 8, zb 10 "
     "-- in one batch, so it cannot score anything by construction. Anchored "
     "with CLS all three agree everywhere (CLS 0/0/0, CLS:PRINT 1/1/1, "
     "CLS:PRINT:PRINT 2/2/2) and CSRLIN is correct: LOCATE 0,5 -> 5, 0,10 -> 10, "
     "0,0 -> 0 on all three, which is the decisive form because a set row admits "
     "no scroll history."),
    ("pos",     "a=pos(0)",
     'PRINT"    ";:PRINT"[";POS(0);"]"',             "direct",
     "FORM:column-read absent => array POS(0) auto-dims to 0; real => the "
     "(non-zero) column"),

    # The two PRINT-item pseudo-functions. THE `TAB(` TRAP: with TAB absent,
    # `PRINT TAB(5);"X"` prints ` 0 X` (array element 0 then X) instead of
    # padding to column 5 — so compare the TEXT, and never a bare error code.
    ("tab",     'print tab(5);"x"',
     'PRINT"[";TAB(5);"X]"',                         "direct",
     "FORM:tab-item absent => array TAB(5)=0 prints ` 0 `; real => pad to column 5"),
    ("spc",     'print spc(5);"x"',
     'PRINT"[";SPC(5);"X]"',                         "direct",
     "FORM:spc-item absent => array SPC(5)=0 prints ` 0 `; real => 5 spaces"),
    # D-KWPARTIAL: BARE PRINT'S SEPARATORS HAD NO ROW. Its only two rows are the
    # PRINT ITEMS, and PRINT is the apparatus of almost every row in this sweep --
    # constantly exercised, almost never the SUBJECT. Being used is not being
    # measured. Each row below reads a POSITION back rather than looking at the
    # text, so the reading is a number both machines must agree on.
    ("printkw_b", 'print "a","b"',
     'CLS:PRINT"A","B";:A=POS(0):PRINT"[0t";A;"]"',   "stored",
     "NOECHO:[0t FORM:comma-zone the COMMA advances to the next 14-column zone, so "
     "the cursor lands at 15 after `A`,`B`. `[0t 15 ]` -- a comma treated as a "
     "plain separator leaves it at 2."),
    ("printkw_c", 'print "ab";"cd"',
     'CLS:PRINT"AB";"CD";:A=POS(0):PRINT"[0u";A;"]"', "stored",
     "NOECHO:[0u FORM:semicolon the SEMICOLON concatenates with no gap, so four "
     "characters put the cursor at 4. `[0u 4 ]` -- a semicolon that ended the line "
     "would leave 2."),
    ("printkw_d", 'print "ab";',
     'CLS:PRINT"AB";:A=CSRLIN:PRINT"[0v";A;"]"',      "stored",
     "NOECHO:[0v FORM:trailing-suppress a TRAILING separator suppresses the "
     "newline, so the cursor is still on row 0. `[0v 0 ]` -- without the "
     "suppression it has moved to row 1."),

    # Program / editor management.
    ("swap",    "swap a,b",
     'A=1:B=2:SWAP A,B:PRINT"[";A;B;"]"',            "direct",
     "FORM:exchange absent => syntax error; real => ` 2  1 `"),
    ("fre",     "a=fre(0)",
     'PRINT"[";FRE(0)>1000;"]"',                     "direct",
     "absent => array FRE(0)=0 => `0` (false); real => -1 (true)"),
    # 🌾 D-KWBREADTH batch 8: `FRE(0)>1000` is a half-plane, and the ABSOLUTE figure
    # legitimately differs (the CF-3300's disk ROM steals RAM the diskless VG-8020
    # keeps). The COST of an allocation is a delta and agrees on all three: 99 bytes
    # for a 10-element array. Measured before the row was written.
    ("fre_b",   'a=fre(0)',
     'A=FRE(0):DIM Z(9):B=FRE(0):PRINT"[";A-B;"]"',                           "stored",
     "D-KWDRAIN: FRE tracking an ALLOCATION -- 99 bytes for DIM Z(9). A delta, so "
     "FORM:free-ram the machine-dependent absolute free figure cancels."),
    # D-KWFRESTR: `FRE("")` REPORTS THE STRING POOL, A DIFFERENT POOL FROM
    # `FRE(0)`'s free RAM -- not a second input to one behaviour. The row measures
    # a DELTA across a 50-character allocation for the same reason `fre_b` does:
    # the absolute figure is machine-dependent and the delta is not.
    ("fre_c",    'a=fre("")',
     'A=FRE(""):B$=STRING$(50,"X"):C=FRE(""):PRINT"[";A-C;"]"',   "stored",
     "FORM:free-string-space the STRING pool, which `FRE(0)` does not report. A "
     "50-character allocation, read as a DELTA."),
    ("tron",    "tron",
     "TRON:TROFF:PRINT\"[ok]\"",                     "direct",
     "FORM:toggle absent => syntax error; real => accepted (trace toggled off "
     "again)"),
    ("troff",   "troff",
     'TROFF:PRINT"[ok]"',                            "direct",
     "FORM:toggle absent => syntax error"),
    # 🌾 D-KWBATCH3: BOTH ROWS ABOVE PRINT A CONSTANT `[ok]`, which is the THIRD
    # screening axis -- a constant marker cannot see the EFFECT. A TRON that
    # parsed and did nothing prints `[ok]` just as happily. The effect IS
    # scrapeable: MSX TRON prints each line number in brackets as it executes, the
    # way `listkw` scores the listing itself.
    # 🔴 AND THE FIRST CUT OF THIS ROW COULD NOT DISCRIMINATE, WHILE SCORING
    # SUPPORTED. Written as `TRON:A=1:B=2:PRINT"[0k]"` it packed onto ONE numbered
    # line, and TRON switches the trace on DURING line 10 -- whose number has
    # already been printed or not printed -- so with no line 20 there was nothing
    # left to trace. It read `[0k]`, which is exactly what a dead TRON reads, and
    # both machines agreed on it. 🎯 THE REM IS NOT PADDING FOR LENGTH, IT IS THE
    # SECOND LINE the trace has to reach.
    ("tron_b",  "tron",
     'TRON:A=1:REM ZZZZZZZZZZZZZZZZZZZZZZZZZ:B=2:PRINT"[0k]"',   "stored",
     "NOECHO:[0k FORM:toggle the TRACE ITSELF: with TRON live each line number is "
     "printed before that line runs, so the capture reads the traced numbers ahead "
     "of the marker where a TRON that parsed and did nothing reads `[0k]` alone. "
     "Line 10 is never traced -- TRON turns on inside it."),
    # 🎯 AND TROFF NEEDS A LINE **AFTER** THE TROFF, or the row cannot see it: the
    # trace prints the number BEFORE executing the line, so the line carrying TROFF
    # is traced either way. The REMs are padding that forces `as_stored` to split
    # the statements across numbered lines -- it packs greedily into <=34-char
    # bodies, so without them TROFF and the PRINT land on one line and there is
    # nothing left to leave untraced.
    ("troff_b", "troff",
     'TRON:A=1:REM ZZZZZZZZZZZZZZZZZZZZZZZZZ:TROFF:B=2:REM QQQQQQQQQQQQQQQQQQQQQQ:PRINT"[0g]"',
     "stored",
     "NOECHO:[0g FORM:toggle the trace STOPPING. MEASURED `[20][30][0g]`: line 10 "
     "is not traced because TRON turns on inside it, line 30 IS traced because the "
     "number is printed BEFORE the TROFF on it runs, and lines 40-50 are not -- "
     "where a TROFF that parsed and did nothing reads `[20][30][40][50][0g]`."),
    # 🔴 D-KWFOOT2 (2026-09-13): FOUR CRUNCH-ONLY ROWS WERE REMOVED FROM THIS FILE,
    # AND THE REASON IS THE FOOTER THEY DISTORTED. `lprint` `lpos` `delete` `wait`
    # each gained an EXECUTED twin (`lprintkw` `lposkw` `deletekw` `waitkw`) as the
    # D-KWDRAIN batches went in, and the crunch-only originals stayed beside them.
    # Layer 1 lost nothing: `lprint` and `lpos` had crunch bodies BYTE-IDENTICAL to
    # their twins', and `delete 10` / `wait 0,0` differ from `delete 99` / `wait 0,1`
    # only in a numeric literal, which tokenises to the same keyword byte.
    # ⚠️ WHAT THEY COST WAS THE PROBE'S OWN HONESTY. The footer counts crunch-only
    # ROWS, and a reader reads that as "keywords with no support evidence". Those
    # are different numbers -- only `tier_table --keywords` computes the second --
    # and the gap between them grew by one every time a batch added a twin without
    # retiring its original [[readout-blind-to-its-own-subject]].
    # 🎯 WHAT IS LEFT HERE IS GENUINELY UNEXECUTED, each for a measured reason.
    # 🟢 D-KWINP (2026-09-13): `RENUM` EXECUTES. Its filed reason — "renumbers the
    # stored program; harmless but needs a program to be visible" — was true and
    # not the only route: `RENUM 100` on a one-line program answers
    # `Undefined line 100 in 10` on zerobas AND the CF-3300, byte for byte, while
    # an ABSENT `RENUM` parses `RENUM 100` as a name followed by a number and
    # answers `Syntax error` (scratchpad/kwdrain_inputauto2.out).
    # ⚠️ WHAT THE ROW CANNOT SEE, said out loud: it does NOT prove the renumbering
    # itself. It proves the verb parsed its argument and went LOOKING for a line —
    # which a do-nothing RENUM would not do — and no more. A positive read-back
    # needs a `LIST` after it, and RENUM stops the program, so nothing after it
    # runs in the same case.
    ("renum",   "renum 100",   'RENUM 100:PRINT"[R1]"',   "stored",
     "D-KWINP: `Undefined line 100 in 10` on both machines; absent => Syntax error"),
    # 🟢 D-KWEDIT: `RENUM` in DIRECT MODE -- see the DELETE block above for why the
    # filed closure was about the mode and not the verb.
    # 🔴 THE PROGRAM STARTS AT 5/7/9 AND NOT 10/20/30 ON PURPOSE. Bare `RENUM`
    # renumbers from 10 by 10, so on a program that is ALREADY 10/20/30 it is a
    # no-op and the row would agree on a constant -- the reading has to be able to
    # tell a renumbering from nothing happening.
    ("ren_bare",  "renum",
     "RENUM",                                                "direct",
     "NEEDS-LOG: PROGRAM:5_REM_Z1|7_REM_Z2|9_REM_Z3 RESPOND:LLIST "
     "FORM:renumber-all 5/7/9 becomes 10/20/30 -- the defaults, start 10 step 10"),
    ("ren_start", "renum 100",
     "RENUM 100",                                            "direct",
     "NEEDS-LOG: PROGRAM:5_REM_Z1|7_REM_Z2|9_REM_Z3 RESPOND:LLIST "
     "FORM:renumber-from a new START, 100/110/120 -- the step stays 10"),
    ("ren_old",   "renum 100,7",
     "RENUM 100,7",                                          "direct",
     "NEEDS-LOG: PROGRAM:5_REM_Z1|7_REM_Z2|9_REM_Z3 RESPOND:LLIST "
     "FORM:renumber-partial renumber only from OLD line 7 on -- 5 stays 5 and 7/9 "
     "become 100/110, which no other form can produce"),
    ("ren_step",  "renum 100,,20",
     "RENUM 100,,20",                                        "direct",
     "NEEDS-LOG: PROGRAM:5_REM_Z1|7_REM_Z2|9_REM_Z3 RESPOND:LLIST "
     "FORM:renumber-increment the third argument, 100/120/140 -- the OMITTED middle "
     "argument is the part a parser can shift left"),

    # D-DEFTYPETOK (2026-08-19): DEFSNG/DEFDBL/DEFSTR now have whole-word
    # kwtable.inc rows and single-byte tokens of their own ($AD/$AE/$AB, beside
    # DEFINT's $AC from D-DEFINTTOK), so they TOKENISE and reach ex_deftype
    # (basic/usr.asm) as one byte each. The DEF_TOKEN + literal ASCII mechanism
    # they used to arrive by is gone, and so is ex_def_type (merged into
    # ex_deftype). Until then they were the one family where "absent from the
    # keyword table" was expected AND support was expected — the INTERVAL
    # shape, in-tree, flagged by this probe's own coverage audit as a blind spot.
    # They are ordinary tokenising rows now; the three cases below are kept
    # because they gate the BEHAVIOUR, which is what they always gated.
    ("defsng",  "defsng a",
     'DEFSNG A:A=1.5:PRINT"[";A;"]"',                "direct", "FORM:single-letter control"),
    # ⚠️ DEFSNG's range row must make the default WRONG first: single precision is
    # already the default, so `DEFSNG A-C` alone proves nothing. DEFINT first.
    ("defsng_b", 'defsng a-c',
     'DEFINT A-C:DEFSNG A-C:C=1.5:PRINT"[";C;"]"',    "stored",
     "FORM:letter-range the RANGE form, measured against a DEFINT that made C an "
     "integer first: `[ 1.5 ]` where an unexpanded range leaves C integer and "
     "prints 1."),
    ("defdbl",  "defdbl a",
     'DEFDBL A:A=1.5:PRINT"[";A;"]"',                "direct", "FORM:single-letter control"),
    ("defdbl_b", 'defdbl a-c',
     'DEFDBL A-C:C=1/3:PRINT"[";C;"]"',               "direct",
     "FORM:letter-range the RANGE form. 1/3 is the discriminator, not 1.5: it "
     "prints with SINGLE precision's digits unless C really became double, and "
     "1.5 is exact in both."),
    ("defstr",  "defstr a",
     'DEFSTR A:A="x":PRINT"[";A;"]"',                "direct", "FORM:single-letter control"),
    ("defstr_b", 'defstr a-c',
     'DEFSTR A-C:C="x":PRINT"[";C;"]"',               "direct",
     "FORM:letter-range the RANGE form -- without it `C=\"x\"` is a Type mismatch, "
     "so the reading is `x` against an ERROR and not against another value."),

    # User-defined functions.
    # STORED, not direct: the reference answers `Illegal direct` to a direct-mode
    # DEF FN — measured, first run of this sweep. So the direct form tests the
    # direct-mode restriction, not the feature.
    ("deffn",   "def fna(x)=x+1",
     'DEF FNA(X)=X+1:PRINT"[";FNA(2);"]"',           "stored",
     "SUBJECT:DEF_FN FORM:numeric absent => syntax error; real => 3"),
    # D-KWPARTIAL: the RESULT TYPE is DEF FN's second form and not a detail -- a
    # string-valued FN needs a GC root the numeric one does not.
    # 🌾 D-KWBARS: `FN` is the CALL side and `DEF FN` is the definition side; the
    # two rows below the anchor define AND call, but their subject is the DEF FN
    # statement, so cutting the FN dispatch in the evaluator is a cut neither can
    # speak for. Two forms, mirroring DEF FN's own: a numeric function and a
    # string-valued one, which return through different paths.
    ("fnkw",   'a=fnb(5)',
     'DEF FNB(X)=X*X:PRINT"[";FNB(5);"]"',                    "stored",
     "SUBJECT:FN FORM:numeric 25: the ARGUMENT reached the body. A call that passed "
     "0 reads 0, and one that returned the argument reads 5. "
     "\U0001f534 STORED THOUGH IT FITS DIRECT, AND THE FIRST CUT PROVES WHY: `DEF FN` "
     "is ILLEGAL DIRECT, so the direct form scored SUPPORTED on `Illegal direct` "
     "from BOTH machines -- an agreement about nothing "
     "[[a-case-that-agrees-can-agree-for-the-wrong-reason]]."),
    ("fnkw_b", 'a$=fnt$("z")',
     'DEF FNT$(X$)=X$+"?":PRINT"[";FNT$("Z");"]"',            "stored",
     "SUBJECT:FN FORM:string-valued `Z?`: the string return path, which is a "
     "different one from the numeric"),
    ("deffn_b", 'def fns$(x$)=x$+"!"',
     'DEF FNS$(X$)=X$+"!":PRINT"[";FNS$("A");"]"',    "stored",
     "SUBJECT:DEF_FN FORM:string-valued the STRING-valued definition, whose result "
     "lives in the string pool where the numeric one is a float. `[A!]`."),

    # The two missing logical operators.
    ("eqv",     "a=5 eqv 3",
     'PRINT"[";5 EQV 3;"]"',                         "direct",
     "FORM:equivalence absent => juxtaposition syntax error; real => -7"),
    ("imp",     "a=5 imp 3",
     'PRINT"[";5 IMP 3;"]"',                         "direct",
     "FORM:implication absent => juxtaposition syntax error; real => -5"),

    # Printer surface. The LPTOUT device layer ships (zerobas-tape page-0 patch),
    # so a divergence here is statement-surface only. Printer is UNPLUGGED in the
    # harness by default and LSTOUT is NOT hang-safe unplugged (openmsx-printer-
    # pluggable), so these are crunch-only — executing LPRINT could wedge the run.
    # 🟢 D-KWLOG (2026-09-13): `LLIST` EXECUTES AT LAST, and the blocker was a
    # CAPTURE rather than a hazard. The LSTOUT hazard is real and is what the plug
    # answers; what kept the verb unscored is that its ONLY output is the printer,
    # and the program STOPS at it on both machines so nothing reaches the screen
    # (direct mode has no program to list at all -- an empty log, for the opposite
    # reason). Measured on both: the log reads `10 LLIST:REM ZQ8\r\n`, byte for
    # byte (scratchpad/kwdrain_llistchk.out).
    # 🎯 THE PROGRAM BEING LISTED IS THE ROW'S OWN, which is what makes the
    # expected text something chosen rather than hoped for -- and `:REM ZQ8` is in
    # it on purpose: a listing that printed only the line number, or mangled the
    # token spacing, fails a row that asserted the verb's own name alone.
    # 🔴 THE BLIND SHAPE WAS MEASURED: the same program WITHOUT the `LLIST`
    # (`10 REM ZQ8`) leaves the log EMPTY on both machines, so the reading exists
    # only because the verb ran.
    ("llist",   "llist",       "LLIST:REM ZQ8",  "stored",
     "NEEDS-LOG: " "FORM:list-to-printer the listing itself, off the printer log -- the row's own "
     "stored program. Absent => Syntax error on the SCREEN and an empty log, which "
     "is why the CLASS comes from the screen and only the TEXT from the log."),

    # Cassette / misc statements.
    # 🌾 D-KWMOTOR: the cassette motor is READABLE, and this row used to print a
    # CONSTANT. `MOTOR OFF:PRINT"[ok]"` scored absence and nothing else -- a MOTOR
    # that parsed and did nothing passed it. Bit 4 of PPI port C is the motor line:
    # `INP(&HAA)AND16` is 16 with the motor OFF and 0 with it ON.
    # 🔴 THE MASK IS LOAD-BEARING, NOT TIDINESS. The WHOLE port reads 90/74 on the
    # VG-8020 and 87/71 on zerobas (scratchpad/mdr_probe.py, which also settled
    # that DELETE and RENUM have no happy-path reading in a sweep row at all):
    # the other bits differ between the machines and a raw `INP(&HAA)` row would
    # report a DIVERGENCE that is not one. Masked to bit 4 both machines agree
    # exactly, and the 16 -> 0 step is the motor line moving.
    ("motor",   "motor off",
     'MOTOR OFF:A=INP(&HAA)AND16:PRINT"[2n";A;"]"',   "stored",
     "FORM:off 16: the motor line is HIGH (idle)"),
    ("motor_b", "motor on",
     'MOTOR ON:A=INP(&HAA)AND16:MOTOR OFF:PRINT"[2m";A;"]"', "stored",
     "FORM:on 0: the motor line is PULLED DOWN -- the motor is running. The row "
     "puts it back before it prints, so the machine is left as it was found"),
    ("motor_c", "motor",
     'MOTOR OFF:MOTOR:A=INP(&HAA)AND16:MOTOR OFF:PRINT"[2o";A;"]"', "stored",
     "FORM:toggle the BARE form TOGGLES: started from OFF it reads 0, the same as "
     "`MOTOR ON` -- so the row proves the operand-less form is not a no-op"),
    # KEPT DELIBERATELY, AND KEPT WEAK. This row is the TAB( mistake reproduced
    # on purpose: `TIME>=T` is `0>=0` on a machine with no TIME at all, so BOTH
    # sides answer -1 and the row reports SUPPORTED for a feature that does not
    # exist. It is the in-tree demonstration that a passing differential case
    # proves nothing unless the absent-feature parse gives a DIFFERENT answer.
    # WEAK: rows are excluded from the tally and flagged in the report.
    ("time",    "time=0",
     'T=TIME:PRINT"[";TIME>=T;"]"',                  "direct",
     "WEAK: absent => variable TI, always 0, and `0>=0` is STILL true, so this "
     "row passes on a machine with no TIME. The `timetick` row is the real test."),
    # STORED mode, not direct: the line is 46 chars, so its prompt echo wraps
    # across two 40-column rows and screen_tail's echo match fails -> ?noecho ->
    # UNREADABLE. In stored mode the echoed command is just "RUN". (Caught by the
    # MAX_DIRECT_ECHO guard below, which exists so this cannot recur silently.)
    # 🐌 D-FORFLOAT (2026-09-27): THIS ROW'S DELAY LOOP IS AN `%` LOOP, AND THE
    # REASON IS THE CAPTURE WINDOW, NOT THE SUBJECT. A default-type FOR became
    # BCD arithmetic (faithful; `nextkw` 1.64x -> 2.37x the VG-8020, D-FORFAST),
    # and the 200/400-pass delay then outran the batch window on zerobas only:
    # vdp_d / timetick printed NOTHING and playkw_g's note had FINISHED. An `%`
    # loop runs the int16 path on both machines; the loop was always a delay.
    ("timetick", "a=time",
     'T=TIME:FOR I%=1 TO 400:NEXT:PRINT"[";TIME>T;"]"', "stored",
     "FORM:read THE discriminator: a real TIME advances across a delay loop; the "
     "variable `TI` does not. This is the row that catches the silent gap."),
    # 🌾 D-KWBATCH2: `TIME = <expr>` is the WRITE half (ex_time_assign,
    # basic/time.asm@8ca6f6c:43), a different handler from the `$CB` read selector.
    # 🎯 AND IT IS ALSO WHERE TIME'S **VALUE** GETS SCORED. `timetick` above can
    # only ask `TIME>T`, a BOOLEAN, and it has to: zerobas is 2.5-3.8x slower than
    # the reference (the open on-par-speed item), so a delay loop's TIME VALUE would
    # diverge on INTERPRETER SPEED and report it as a TIME defect. Writing a known
    # value and reading it back has no such dependence.
    # ⚠️ `INT(TIME/100)`, NOT `TIME`: the clock ticks at 50/60 Hz between the write
    # and the read, so the raw value is not reproducible. Divided by 100 it is
    # stable for ~100 ticks, and both readings sit exactly on a multiple.
    ("time_c",  "time=30000",
     'TIME=30000:A=INT(TIME/100):TIME=10000:B=INT(TIME/100):PRINT"[0e";A;B;"]"',
     "stored",
     "NOECHO:[0e FORM:write the ASSIGNMENT form. `[0e 300  100 ]` -- two different "
     "written values read back, so a TIME= that parsed and dropped the value shows "
     "up, and the reading is a VALUE rather than the boolean `timetick` is forced "
     "into by the interpreter-speed difference."),

    # INTERVAL — the retraction case. It is NOT a keyword on either side (it is
    # INT+"ER"+VAL), so CRUNCH is expected to MATCH while SUPPORT is expected to
    # differ. Any probe design that reports this row as "fine" is broken.
    ("interval", "interval on",
     None,                                           "direct",
     "needs a stored ON INTERVAL=n GOSUB program + a timed window; covered by "
     "probes/basic/basic_probe_interval_trap.py (T5 slice), not duplicated here"),

    # Random-access float conversions (the MKI$/CVI integer pair ships).
    # MKI$ is the FAMILY CONTROL: the first run had the reference answering
    # `Illegal function call` to `LEN(MKS$(1))`, which could mean either "MKS$
    # needs Disk BASIC on this diskless VG-8020" or "my expression is wrong".
    # MKI$ is implemented on BOTH sides, so it separates those two readings.
    ("mki",     'a$=mki$(1)',   'PRINT"[";LEN(MKI$(1));"]"',  "direct",
     "NEEDS-DISK: " "control for the MK/CV family — MKI$ ships in zerobas"),
    # 🌾 D-KWBATCH5: same axis. `mki` reads `LEN(MKI$(1))` = 2, which an MKI$
    # returning two arbitrary bytes passes. 258 is $0102, so the two bytes are
    # DIFFERENT and the row sees the VALUE **and the byte order**: little-endian is
    # `[ 2  1 ]` and a big-endian store reads `[ 1  2 ]`.
    # ⏱ D-KWTLONG (2026-09-24): SPLIT SO EVERY STATEMENT TYPES IN 38 COLUMNS --
    # kwtime types explicitly numbered lines and cannot deliver one longer, so
    # this row's keyword had no T2 reading. The READING is unchanged: `B$` holds
    # the same RIGHT$ the PRINT used to compute inline.
    ("mki_c",   'a$=mki$(258)',
     'A$=MKI$(258):B$=RIGHT$(A$,1):PRINT"[";ASC(A$);ASC(B$);"]"',        "stored",
     "NEEDS-DISK: " "FORM:int-to-string the BYTES and their ORDER -- 258 = $0102 "
     "stored low byte "
     "first, so `[ 2  1 ]`. `mki` reads only the LENGTH, which any two bytes pass, "
     "and `mki_b` further down reads only the FIRST byte, so neither can see the "
     "byte ORDER: a big-endian store reads `[ 1  2 ]` here and `[ 1 ]` there."),
    ("mks",     'a$=mks$(1)',   'PRINT"[";LEN(MKS$(1));"]"',  "direct",
     "NEEDS-DISK: " "FORM:single-to-string absent => syntax error; real => 4"),
    # D-KWBATCH7: same axis as `mki` -- a LENGTH cannot see CONTENT, and 4 is what
    # any four bytes read. The single-precision byte layout is not predicted here:
    # the row prints the length AND the first byte, and what makes it a reading is
    # that BOTH MACHINES MUST AGREE on the byte. A stub returning four zeros reads
    # a different first byte from the real encoder.
    ("mks_b",   'a=asc(mks$(1.5))', 'PRINT"[";ASC(MKS$(1.5));"]"', "direct",
     "NEEDS-DISK: " "SUBJECT:MKS$ FORM:single-to-string MKS$'s CONTENT, where its "
     "own row scores only LENGTH -- and "
     "`LEN(MKS$(1))=4` is passed by a stub returning four ZERO bytes. 1.5 packs "
     "as 65 21 0 0, MEASURED on the CF-3300 and equal to PEEK(VARPTR(A!)) for "
     "A!=1.5 (basic/str-engine.asm), so the exponent byte reads 65."),
    ("mkd",     'a$=mkd$(1)',   'PRINT"[";LEN(MKD$(1));"]"',  "direct",
     "NEEDS-DISK: " "FORM:double-to-string absent => syntax error; real => 8"),
    ("mkd_b",   'a=asc(mkd$(1.5))', 'PRINT"[";ASC(MKD$(1.5));"]"', "direct",
     "NEEDS-DISK: " "SUBJECT:MKD$ FORM:double-to-string the same content reading "
     "on the 8-byte DOUBLE pack, whose row likewise scores only LENGTH."),
    ("cvs",     'a=cvs("abcd")', 'PRINT"[";CVS(MKS$(1));"]"', "direct",
     "NEEDS-DISK: " "FORM:string-to-single absent => syntax error; real => 1"),
    ("cvd",     'a=cvd("abcdefgh")', 'PRINT"[";CVD(MKD$(1));"]"', "direct",
     "NEEDS-DISK: " "FORM:string-to-double absent => syntax error; real => 1"),

    # 🌱 D-KWBREADTH batch 2 (2026-09-13) — THE MK/CV FAMILY IS THE THINNEST
    # COVERAGE IN THE TREE, AND THAT IS MEASURED, NOT GUESSED. `make kwcover`
    # over a full 83-suite / 46 969-line capture reports CVD at 2 suites and
    # MKI$/MKS$/MKD$/CVS at 3 — and the only non-kwsweep suite that types any of
    # them is `lnblank-acceptance`, which types them as TOKENISER subjects
    # (`20 CALL X`, `20 CALLX5`) and never EXECUTES one. So each of these words
    # has exactly ONE scoring row, and these rows add the forms it cannot reach.
    ("cvi_b",   'a=cvi(mki$(-1))',
     'A=CVI(MKI$(-1)):B=CVI(MKI$(32767)):PRINT"[";A;B;"]"', "stored",
     "NEEDS-DISK: " "THE SIGN AND THE 16-BIT EXTREME. The `cvi` row round-trips "
     "7, whose high byte is 0 and whose sign bit is clear — neither a byte swap "
     "nor a sign error can show there. -1 and 32767 separate both. STORED "
     "because the direct form is 43 columns, and 37 was already too many."),
    ("cvs_b",   'a=cvs(mks$(1.5))',
     'PRINT"[";CVS(MKS$(1.5));"]"', "direct",
     "NEEDS-DISK: " "A FRACTION. The `cvs` row round-trips 1, which survives "
     "almost any mantissa packing; 1.5 needs a real one."),
    ("cvd_b",   'a=cvd(mkd$(.1))',
     'PRINT"[";CVD(MKD$(.1));"]"', "direct",
     "NEEDS-DISK: " "a fraction with NO exact binary form, on the DOUBLE path — "
     "the 8-byte pack, not the 4-byte one."),
    ("mki_b",   'a=asc(mki$(258))',
     'PRINT"[";ASC(MKI$(258));"]"', "direct",
     "NEEDS-DISK: " "SUBJECT:MKI$ FORM:int-to-string MKI$'s CONTENT, NOT ITS "
     "LENGTH. The `mki` row scores "
     "LEN(MKI$(1))=2 — which a stub returning two zero bytes passes. 258 is "
     "$0102, so both of its bytes are non-zero and ASC reads whichever end the "
     "pack puts first; a disagreement here is a real finding, not a blind row."),

    # -------------------------------------------- D-KWRIG (2026-09-12)
    # FOUR WORDS WHOSE FILED BLOCKER WAS A CONSTANT OR A MODE, and all four were
    # stale. Re-verified before being believed, which is now five sessions running
    # (scratchpad/kwdrain_misc3.py, both machines).
    # 🔴 `SCREEN` was filed as *"its only discriminating value is a MODE CHANGE,
    # and SCREEN 1 is 32 columns while this capture parses a 40-column screen --
    # the row would break the reader it depends on."* True, and beside the point:
    # nothing makes the row STAY in the mode. `SCRMOD` ($FCAF) IS declared in
    # basic/sysvars.inc, so the row switches, reads, comes back and prints from
    # SCREEN 0 -- the shape the graphics rows have used since step 4c.
    # 🔴 `KEY` was filed as blocked because FNKSTR is NOT in basic/sysvars.inc and
    # guessing $F87F would build on an unverified constant. That reasoning stands;
    # what it missed is that `KEY LIST` puts the definitions ON THE SCREEN, which
    # needs no constant at all. Measured: the ten defaults agree on both machines,
    # so the only difference the row can see is the one it makes.
    # 🔴 `USR` was filed as needing "machine code to call". One POKEd $C9 is
    # machine code: a bare RET leaves DAC alone, so USR returns its argument.
    ("usrkw",    "a=usr(0)",
     'POKE-8192,&HC9:DEFUSR=-8192:A=USR(7):PRINT"[U";A;"]"',   "stored",
     "D-KWRIG: the POKEd byte is a RET, so USR(7) returns 7 -- and the stub shape "
     "measures 0 (an undefined array subscripted by 7), so the row separates on a "
     "FORM:default VALUE. $E000 is the cell `pokekw` already uses."),
    # 🌾 D-KWUSRN: MSX has TEN user-routine vectors and `USR<n>` selects which, so
    # the numbered form reaches a DIFFERENT ADDRESS -- not a second input to the
    # same behaviour. `DEFUSR1` must be set for it, which is the point: a USR that
    # ignored the digit would read vector 0 and answer whatever THAT holds.
    # 🌾 D-KWONTRAP: `DEF USR` is a STATEMENT and the two rows above are `USR`'s --
    # their subject is the function that READS the vector, so cutting `DEF`'s
    # stmt_table entry is a cut neither of them can speak for. These two carry the
    # same bodies under their own subject for exactly that reason: the reading is
    # the same 7, and what it proves here is that the DEF USR STATEMENT is what put
    # the address in the cell.
    ("defusr",   'def usr=-8192',
     'POKE-8192,&HC9:DEFUSR=-8192:A=USR(7):PRINT"[1u";A;"]"',   "stored",
     "FORM:default the DEFAULT vector: the POKEd byte is a RET, so USR(7) returns 7 "
     "only if DEF USR stored -8192 in vector 0"),
    ("defusr_b", 'def usr1=-8192',
     'POKE-8192,&HC9:DEFUSR1=-8192:A=USR1(7):PRINT"[1v";A;"]"', "stored",
     "FORM:numbered the NUMBERED vector -- a DIFFERENT CELL. A DEF USR that ignored "
     "the digit would write vector 0 and leave vector 1 undefined, which `USR1` "
     "cannot then call"),
    ("usrkw_b",  'a=usr1(7)',
     'POKE-8192,&HC9:DEFUSR1=-8192:A=USR1(7):PRINT"[";A;"]"',  "stored",
     "FORM:numbered the NUMBERED vector: `DEFUSR1` points at an `ret` and `USR1(7)` "
     "returns its argument, so `[ 7 ]`. A USR that ignored the digit reads vector "
     "0, which this row never sets."),
    ("screenkw", "screen 2",
     'SCREEN2:A=PEEK(&HFCAF):SCREEN0:PRINT"[G";A;"]"',          "stored",
     "NOECHO:[G SCRMOD ($FCAF, DECLARED in basic/sysvars.inc) reads 2 inside "
     "SCREEN 2 and 0 in text mode, on both machines -- so the row sees the MODE "
     "and not merely that the statement parsed, and it reads the mode BEFORE "
     "returning to SCREEN 0 because a graphics screen cannot be scraped as text. "
     "FORM:mode"),
    # 🌾 D-KWBATCH1: SCREEN'S SECOND ARGUMENT IS REAL HERE (G7_RESIDENT=1,
    # basic/sysvars.inc `G7_RESIDENT`) and no row ever read it. RG1SAV ($F3E0, DECLARED) is
    # the VDP register 1 mirror whose bits 1..0 ARE the sprite size, so the row
    # prints the mirror at size 3 and again at size 0: the two readings must differ
    # by exactly 3 and agree in every other bit.
    # 🔴 AND THE HISTORY SAYS WHY THIS IS WORTH A ROW: `SCREEN 1,,99` once applied
    # 99 AS THE SPRITE SIZE (basic/screen.asm@25b10e0:121) and NO row could see it -- the
    # old `and $03` turned it into size 3, and a wrong sprite size does not show up
    # in SCRMOD, which is the only cell `screenkw` reads.
    ("screenkw_c", "screen 2,3",
     'SCREEN2,3:A=PEEK(&HF3E0):SCREEN2,0:B=PEEK(&HF3E0):SCREEN0:PRINT"[0c";A;B;"]"',
     "stored",
     "NOECHO:[0c FORM:sprite-size the SPRITE-SIZE argument, read back through "
     "RG1SAV ($F3E0). A and B must differ by exactly 3 (bits 1..0) and match "
     "everywhere else -- a handler that wrote the whole register, or the wrong "
     "one, moves the other bits too."),
    # 🔪 D-SCRCLICK: the THIRD form, which TODO.md filed as unmeasurable -- "the
    # key click has no cell any row here can read". CLIKSW $F3DB is a published
    # work-area cell and both references move it, so the claim was an INSTRUMENT
    # assumption rather than a fact about the machine.
    # 🎯 THE SENTINEL IS THE CONTROL. Reading 0 after `SCREEN ,,0` proves nothing
    # on its own -- the cell may have been 0 already, or always be 0. POKEing 99
    # first means a row that reads 0 has WATCHED SCREEN write it.
    # ⚠️ AND `,,2` IS IN THE ROW ON PURPOSE: both references store the byte RAW, so
    # an implementation that normalised to 0/1 would look right on the first two
    # values and be wrong on the first one anyone varies.
    ("screenkw_d", "screen ,,1",
     'POKE&HF3DB,99:SCREEN,,0:A=PEEK(&HF3DB):SCREEN,,1:B=PEEK(&HF3DB):SCREEN,,2:PRINT"[0d";A;B;PEEK(&HF3DB);"]"',
     "stored",
     "NOECHO:[0d FORM:key-click the KEY-CLICK argument, read back through CLIKSW "
     "($F3DB) against a POKEd sentinel. `[0d 0  1  2 ]` -- the third value is what "
     "says the byte is stored RAW rather than folded to 0/1."),
    ("keykw",    'key 1,"x"',
     'KEY 1,"ZZQ":KEY LIST',                                    "stored",
     "FORM:list D-KWRIG: `KEY LIST` prints all ten definitions and the row compares the "
     "WHOLE listing: the ten defaults are identical on both machines, so the only "
     "difference either side can show is `ZZQ` in slot 1 -- which is there only if "
     "the assignment happened. No FNKSTR constant is needed or guessed."),
    # 🔴 D-KEYRIG (2026-09-15): THE ROW ABOVE *PERFORMS* THE ASSIGNMENT AND
    # CANNOT SCORE IT. Its own note says the listing differs "only if the
    # assignment happened" -- but a row declares ONE `FORM:`, and that one is
    # `list`. So `assign` was uncovered by a row that exercises it.
    # 🎯 THIS ROW READS THE ASSIGNMENT AS THE BEHAVIOUR IT ACTUALLY IS: a
    # function-key MACRO TYPES ITS STRING into the keyboard buffer when the key is
    # pressed, and the key-matrix rig can press it (`NEEDS-HOLD:6,0x20` is F1, the
    # same hold the `onkey` rows use). `INKEY$` then reads back what the macro
    # typed -- an effect, not a listing.
    # 🔴 ITS CONTROL IS THE DEFAULT MACRO AND IT CAN FAIL: F1 defaults to
    # `color `, so holding F1 with NO assignment reads `co` on both machines
    # (scratchpad/keyassign_probe.py). If that ever read `ZQ`, or nothing, the rig
    # would not be reaching the key and this row would mean nothing. The DIFFERENCE
    # between `co` and `ZQ` is the assignment, and neither is a constant.
    # ⚠️ `KEY 1,""` BEFORE THE PRINT IS LOAD-BEARING. The macro AUTO-REPEATS for
    # as long as the key is held -- the same flood that made the `onkey` rows read
    # `?noecho` on the faster reference -- and the control's first cut, which did
    # not disarm, came back as an unparseable screen of `color color color...`.
    # It still proved the rig reached F1, but an unreadable cell is not a verdict.
    ("keykw_b",  'key 1,"x"',
     '''KEY 1,"ZQ":A$="":T=TIME:W$="WWWWWWWWWWWWWWWWWW":A$=A$+INKEY$:V$="VVVVVVVVVVVVVVVVVV":IF LEN(A$)<2 AND TIME-T<99 THEN 30:KEY 1,"":PRINT"[3r";LEFT$(A$,2);"]"''',
     "stored",
     "NEEDS-HOLD:6,0x20 FORM:assign `ZQ` typed BY THE MACRO with F1 held -- the "
     "assigned string coming back through `INKEY$`. Unassigned, the same hold "
     "reads `co` from F1's default `color `, so the reading is the assignment and "
     "not the rig"),
    # 🚫 D-KWOSK: `KEY ON` / `KEY OFF` HAVE NO ROW, AND THE REASON IS MEASURED.
    # The obvious instrument is the FUNCTION-KEY LINE in VRAM -- `KEY OFF` blanks
    # it -- but its layout is NOT the same on the two machines:
    # `PEEK(&HF3B0)` (LINLEN) reads **37 on the VG-8020 and 39 on zerobas**, and
    # the reference's assigned string lands at name-table offset 922 while a fixed
    # offset reads a space on the other side. The first cut of these rows scored
    # SUPPORTED on `32` from BOTH machines -- an agreement about a blank cell
    # [[a-case-that-agrees-can-agree-for-the-wrong-reason]] -- and the scan that
    # found the real offset (scratchpad/keyline_probe.py) is what
    # said why. The display forms stay UNCOVERED rather than measured wrongly.
    # 🟢 D-AKCM (2026-09-17): THEY HAVE AN INSTRUMENT NOW, AND IT IS NOT A VRAM
    # CELL. `KEY ON` reserves the bottom line for the function-key display, so the
    # TEXT WINDOW is one row shorter -- and a ROW INDEX is machine-independent
    # where a name-table offset is not. `LOCATE 0,23` then `CSRLIN` reads:
    #     KEY OFF   23 on the VG-8020 and 23 here      -- agree
    #     KEY ON    22 on the VG-8020 and 23 here      -- 🔴 DIVERGENT
    # 🔴 SO `KEY ON` DOES NOT RESERVE THE LINE HERE. That is a TIER 1 defect, not
    # an evidence gap, and it is filed as one; only the form that AGREES is
    # authored below. ⚠️ THE `display-on` ROW IS OWED, not written off: it belongs
    # with the fix, and the item says so
    # [[a-row-written-off-as-out-of-scope-leaves-the-bookkeeping]].
    # ⚠️ `CRTCNT` ($F3B1) IS NOT THE OBSERVABLE and was the obvious guess: it reads
    # **24 on both machines in BOTH states**, delta 0. A row on it would have
    # agreed on a constant -- the same mistake as the blank VRAM cell, in a new
    # cell (scratchpad/akcm_probe.py).
    # 🟢 D-FNKLINE + D-SCROLLBOUND (2026-09-17): THE ROW THAT WAS OWED. With the
    # line painted and the row RESERVED (`key_on` decrements `CRTCNT`), `KEY ON`
    # takes row 23 and `LOCATE 0,23` clamps to **22** -- which is what the
    # reference has always done and what this tree did not.
    # ⚠️ Same `CLS`-then-print shape as `keykw_off` below, and the same NOECHO:
    # anchor for the same reason: the CLS that normalises the scroll geometry
    # takes the echoed command with it.
    ("keykw_on",  'key on',
     'KEY ON:LOCATE 0,23:A=CSRLIN:CLS:PRINT"[K5";A;"]"',        "stored",
     "NOECHO:[K5 "
     "FORM:display-on with the function-key line shown, row 23 belongs to it and "
     "`LOCATE 0,23` clamps to 22. Its twin `keykw_off` reads 23 from the same "
     "spelling, so the PAIR is the reading and neither cell is a constant"),
    ("keykw_off", 'key off',
     'KEY OFF:LOCATE 0,23:A=CSRLIN:CLS:PRINT"[K4";A;"]"',        "stored",
     "NOECHO:[K4 "
     "FORM:display-off \u26a0\ufe0f THE `CLS` IS LOAD-BEARING: the first cut printed "
     "from wherever `LOCATE 0,23` left the cursor and scored DIVERGENT on the "
     "SCREEN FURNITURE -- 19 line separators against 20 -- while BOTH machines "
     "read 23. The value is the reading; the scroll geometry is not, and the two "
     "boot screens do not agree on it. Snapshot CSRLIN, clear, then print. "
     "\u26a0\ufe0f AND THE `CLS` TAKES THE ECHOED COMMAND WITH IT, so the row is "
     "anchored on its own `[K4` marker (NOECHO:) instead -- the second cut scored "
     "UNREADABLE on both sides for exactly that reason. "
     "With the function-key line given back, row 23 is inside the "
     "text window and CSRLIN reads 23 on both machines. Its twin `KEY ON` reads 22 "
     "there and 23 here, which is the filed TIER 1 divergence -- so this row is "
     "the half that agrees, and it is a ROW INDEX rather than a VRAM offset "
     "because the two machines' name tables do not line up"),
    # 🔴 `WAIT` IS BACK, AND THE ROW THAT BLOCKED FOR EVER IS WHY IT LOOKS LIKE
    # THIS. Batch 3 wrote `WAIT &HA9,0`, read mask 0 as "already true", and the
    # row never returned. `WAIT p,m` returns when `INP(p) AND m` is non-zero, so
    # the mask has to be chosen from a MEASURED port: INP(&HA8) reads 240 on
    # zerobas AND on the VG-8020 (scratchpad/kwdrain_misc3.out), and &HFF is
    # satisfied by any non-zero read. PROVED TO RETURN before this row existed
    # (scratchpad/kwdrain_waitchk.py), with batch 3's own mask-0 form as the
    # control -- it still returns NOTHING, which is what says the machine really
    # blocks and this WAIT is not a no-op.
    # ⚠️ WHAT THE ROW CANNOT SEE, said out loud: a WAIT that parsed and returned
    # immediately passes it. WAIT has no observable but blocking, so the row scores
    # ABSENCE (a missing WAIT makes `WAIT &HA8,&HFF` a Syntax error) and the
    # blocking itself is scored by that control, which can never be a sweep row
    # because it does not come back [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
    ("waitkw",   "wait 0,1",
     'WAIT &HA8,&HFF:PRINT"[Y1]"',                              "stored",
     "FORM:port-mask D-KWRIG: mask &HFF against a port measured at 240 on both machines"),
    # 🌾 D-KWRETRES: the THIRD operand, which INVERTS the sense of the test. The
    # same measured port carries it: INP(&HA8) is 240 on both machines, so its LOW
    # NIBBLE is zero -- `WAIT &HA8,&H0F` alone would spin FOR EVER, and
    # `WAIT &HA8,&H0F,&H0F` returns at once because the xor turns those four zero
    # bits into ones. That is the whole discrimination: a WAIT that PARSED the xor
    # and dropped it does not come back, so the `[1m]` is the xor being APPLIED and
    # not merely accepted. `ex_wait` (basic/vdpio.asm `ex_wait`) does apply it, which is
    # why this row is safe to run at all -- the row above scores absence, this one
    # scores the operand.
    ("waitkw_b", "wait 0,1,1",
     'WAIT &HA8,&H0F,&H0F:PRINT"[1m]"',                         "stored",
     "FORM:port-mask-xor the low nibble of 240 is 0, so only the xor can satisfy the mask"),

    # --- the printer pair. They need a PLUGGED printer (NEEDS-PRINTER:), and that
    # tag is not decoration: with nothing on the port both rows produce NO OUTPUT
    # AT ALL on both machines -- the LSTOUT hang, measured
    # (scratchpad/kwdrain_lptchk.out).
    ("lposkw",   "a=lpos(0)",
     'LPRINT"ABC";:PRINT"[P";LPOS(0);"]"',                      "stored",
     "NEEDS-PRINTER: " "FORM:column-read the head COLUMN, which reaches the screen "
     "even though the "
     "printed text does not: 0 at rest, 3 after three bytes, 7 after seven, the "
     "same on both machines. 🔴 THE `LPRINT` IS THE ROW: batch 4g measured bare "
     "`LPOS(0)` as 0 against a stub's 0 and left the word unattributed for exactly "
     "that reason -- the readback had to be MOVED before it could be read."),
    ("lprintkw", 'lprint"x"',
     'LPRINT"ABC";:PRINT"[P";LPOS(0);"]"',                      "stored",
     "NEEDS-PRINTER: " "FORM:print-to-printer the same measurement from the other end, and deliberately "
     "the SAME exec line: `LPOS` is the only readback either word has from the "
     "screen, so the pair is coupled exactly as `pset`/`point` are. It moves if "
     "EITHER breaks, and 3 is a byte COUNT -- an LPRINT that emitted nothing "
     "leaves the head at 0. `LLIST` and `LFILES` are NOT here: their subject is "
     "the printed TEXT, which needs the log capture."),
]
