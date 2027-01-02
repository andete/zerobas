# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 3 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # -------------------------------------------------- suspected MISSING words
    # Console / cursor. If absent, the word parses as a numeric variable (0) or an
    # array, so the probe must make 0 the wrong answer rather than a plausible one.
    # Column only, not `LOCATE 10,0`: with row 0 the feature moved the cursor onto the
    # echoed command and overprinted it, so screen_tail found no echo and the
    # reference row came back ?noecho/UNREADABLE. `LOCATE 10` keeps output on the
    # current row, just indented.
    ("locate",  "locate 10,0",
     'LOCATE 10:PRINT"[X]"',                         "direct",
     "FORM:column absent => `LOCATE 10` is a bare word + juxtaposition => syntax "
     "error; real => `[X]` indented to column 10"),
    # The row above uses the one-argument form and reads the marker's indentation.
    # This row exercises the ROW argument, read back explicitly through CSRLIN rather
    # than by column-counting; a SET row admits no scroll history (see the `csrlin`
    # row).
    # It is anchored with `CLS`: LOCATE moves the cursor, so unanchored the blank
    # lines ahead of the output depend on ambient screen state and the row measures
    # screen geometry rather than the keyword (measured: ref `|||[ 5 ]` vs zb
    # `||||[ 5 ]`, same values, three wrap pipes against four).
    # CLS erases the echoed command the capture keys on, so the row is tagged
    # `NOECHO:` and captured by its own unique marker.
    ("locate_b", "locate 0,5",   'CLS:LOCATE 0,5:PRINT"[N";CSRLIN;"]"',       "stored",
     "NOECHO:[N " "FORM:row the ROW argument, read back through CSRLIN -- `[N 5 ]`. The "
     "`locate` row sets only a COLUMN and scores the marker's indentation; CLS "
     "anchors the cursor so this reads the ROW and not the scroll history."),
    # The omitted position. An omitted LOCATE axis keeps its current value
    # (basic/missing.asm `mot_go` records the measurement), so `LOCATE ,7` after
    # `LOCATE 9,3` must move the row to 7 and leave the column at 9. A parser that
    # shifted the argument left would put 7 in the column, and neither `locate` nor
    # `locate_b` can see that: each supplies its axis in the position the shift reads
    # anyway.
    ("locate_c", "locate ,7",
     'CLS:LOCATE 9,3:LOCATE ,7:A=CSRLIN:B=POS(0):PRINT"[0b";A;B;"]"', "stored",
     "NOECHO:[0b FORM:omitted-column `[0b 7  9 ]` -- the ROW moved and the COLUMN "
     "did not. CLS anchors the cursor first, because LOCATE moves it and an "
     "unanchored row measures scroll history (the trap `locate_b`'s note records)."),
    # The fourth form, which basic/missing.asm's O-3 declined as "a write nobody
    # reads". The reference writes CSRSW ($FCA9) and a row can read it. The sentinel
    # is the control: a cell reading 0 after `LOCATE ,,0` proves nothing unless it
    # held 99 first.
    # `,,2` is in the row because the value is folded: both references store 1 for
    # it, where SCREEN's neighbouring switch stores its byte raw (screenkw_d, `,,2`
    # -> 2). An implementation copied from that one would pass without it.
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
     # This row's "DIVERGENT" is a probe artifact, not a faithfulness bug, and it
     # cannot be pinned here. CSRLIN is a position, so with no leading CLS the row
     # reports wherever the boot banner and the batch's own scrolling left the cursor.
     # Measured: unpinned it reads ref 4 vs zb 3 in this batch and ref 9 vs zb 7 in a
     # differently scrolled one; the reference disagreeing with itself shows the row
     # reads ambient state. Prefix `CLS:` and both machines answer 2, with or without
     # a WIDTH pin.
     #
     # CLS cannot be used here: the readout anchors on the typed echo and CLS erases
     # it, so the row reads '' on both sides and classifies UNREADABLE. The two
     # requirements are incompatible for this row, so it stays unpinned.
     #
     # CSRLIN itself is correct and gated elsewhere: cursor-acceptance 67/67 covers
     # it at a pinned WIDTH 40 + CLS across six cases
     # (docs/archive/cursor-vg8020-characterization.md §2). Treat this row as evidence that
     # CSRLIN is present, never as evidence about its value.
     #
     # It is scored WEAK: a row that is evidence of presence and never of value is
     # this probe's definition of WEAK, and `time` already uses it. Left DIVERGENT, the
     # sweep would read `DIVERGENT=1` permanently, so the headline could not move if
     # CSRLIN ever broke.
     'PRINT:PRINT:PRINT"[";CSRLIN;"]"',              "direct",
     "WEAK: absent => variable CSRLIN reads 0; real => the (non-zero) cursor "
     "row -- but the VALUE is ambient scroll state, so only the non-zero-ness "
     "is a reading. Scored WEAK for the reason the block above gives, and "
     "measured 2026-09-07 (D-WAITGAP, evidence/csrlin_probe.py@3934b4f4d): on THIS row "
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

    # The two PRINT-item pseudo-functions. With TAB absent, `PRINT TAB(5);"X"` prints
    # ` 0 X` (array element 0 then X) instead of padding to column 5, so compare the
    # text, never a bare error code.
    ("tab",     'print tab(5);"x"',
     'PRINT"[";TAB(5);"X]"',                         "direct",
     "FORM:tab-item absent => array TAB(5)=0 prints ` 0 `; real => pad to column 5"),
    ("spc",     'print spc(5);"x"',
     'PRINT"[";SPC(5);"X]"',                         "direct",
     "FORM:spc-item absent => array SPC(5)=0 prints ` 0 `; real => 5 spaces"),
    # Bare PRINT's separators. PRINT is the apparatus of almost every row in this
    # sweep but almost never the subject, and its only two rows are the PRINT items.
    # Each row below reads a position back rather than looking at the text, so the
    # reading is a number both machines must agree on.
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
    # `FRE(0)>1000` is a half-plane, and the absolute figure legitimately differs (the
    # CF-3300's disk ROM takes RAM the diskless VG-8020 keeps). The cost of an
    # allocation is a delta and agrees on all three: 99 bytes for a 10-element array
    # (measured).
    ("fre_b",   'a=fre(0)',
     'A=FRE(0):DIM Z(9):B=FRE(0):PRINT"[";A-B;"]"',                           "stored",
     "D-KWDRAIN: FRE tracking an ALLOCATION -- 99 bytes for DIM Z(9). A delta, so "
     "FORM:free-ram the machine-dependent absolute free figure cancels."),
    # `FRE("")` reports the string pool, a different pool from `FRE(0)`'s free RAM.
    # The row measures a delta across a 50-character allocation for the same reason
    # as `fre_b`: the absolute figure is machine-dependent and the delta is not.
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
    # Both rows above print a constant `[ok]`, which cannot see the effect: a TRON
    # that parsed and did nothing prints it just as well. The effect is scrapeable:
    # MSX TRON prints each line number in brackets as it executes, the way `listkw`
    # scores the listing itself.
    # Written as `TRON:A=1:B=2:PRINT"[0k]"` the row packed onto one numbered line, and
    # TRON switches the trace on during line 10, whose number is already printed or
    # not, so nothing was left to trace and a dead TRON read the same. The REM is not
    # padding for length: it is the second line the trace has to reach.
    ("tron_b",  "tron",
     'TRON:A=1:REM ZZZZZZZZZZZZZZZZZZZZZZZZZ:B=2:PRINT"[0k]"',   "stored",
     "NOECHO:[0k FORM:toggle the TRACE ITSELF: with TRON live each line number is "
     "printed before that line runs, so the capture reads the traced numbers ahead "
     "of the marker where a TRON that parsed and did nothing reads `[0k]` alone. "
     "Line 10 is never traced -- TRON turns on inside it."),
    # TROFF needs a line after the TROFF or the row cannot see it: the trace prints
    # the number before executing the line, so the line carrying TROFF is traced
    # either way. The REMs force `as_stored` to split the statements across numbered
    # lines (it packs greedily into <=34-char bodies), so TROFF and the PRINT do not
    # land on one line.
    ("troff_b", "troff",
     'TRON:A=1:REM ZZZZZZZZZZZZZZZZZZZZZZZZZ:TROFF:B=2:REM QQQQQQQQQQQQQQQQQQQQQQ:PRINT"[0g]"',
     "stored",
     "NOECHO:[0g FORM:toggle the trace STOPPING. MEASURED `[20][30][0g]`: line 10 "
     "is not traced because TRON turns on inside it, line 30 IS traced because the "
     "number is printed BEFORE the TROFF on it runs, and lines 40-50 are not -- "
     "where a TROFF that parsed and did nothing reads `[20][30][40][50][0g]`."),
    # No crunch-only rows for `lprint` `lpos` `delete` `wait`: each has an executed
    # twin (`lprintkw` `lposkw` `deletekw` `waitkw`), and keeping the crunch-only
    # originals inflated the footer's crunch-only row count, which a reader takes as
    # "keywords with no support evidence". Only `tier_table --keywords` computes that.
    # Layer 1 lost nothing: `lprint` and `lpos` had crunch bodies byte-identical to
    # their twins', and `delete 10` / `wait 0,0` differ from `delete 99` / `wait 0,1`
    # only in a numeric literal, which tokenises to the same keyword byte.
    # What is left here is genuinely unexecuted, each for a measured reason.
    # `RENUM` executes: `RENUM 100` on a one-line program answers
    # `Undefined line 100 in 10` on zerobas and the CF-3300 byte for byte, while an
    # absent `RENUM` parses `RENUM 100` as a name followed by a number and answers
    # `Syntax error` (evidence/kwdrain_inputauto2.out@a5bdd1314).
    # The row does not prove the renumbering itself, only that the verb parsed its
    # argument and went looking for a line, which a do-nothing RENUM would not do. A
    # positive read-back needs a `LIST` after it, and RENUM stops the program.
    ("renum",   "renum 100",   'RENUM 100:PRINT"[R1]"',   "stored",
     "D-KWINP: `Undefined line 100 in 10` on both machines; absent => Syntax error"),
    # `RENUM` in direct mode; see the DELETE block above.
    # The program starts at 5/7/9, not 10/20/30, on purpose: bare `RENUM` renumbers
    # from 10 by 10, so on a program already at 10/20/30 it is a no-op and the row
    # would agree on a constant.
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

    # DEFSNG/DEFDBL/DEFSTR have whole-word kwtable.inc rows and single-byte tokens of
    # their own ($AD/$AE/$AB, beside DEFINT's $AC), so they tokenise and reach
    # ex_deftype (basic/usr.asm) as one byte each. They are ordinary tokenising rows;
    # the three cases below gate the behaviour.
    ("defsng",  "defsng a",
     'DEFSNG A:A=1.5:PRINT"[";A;"]"',                "direct", "FORM:single-letter control"),
    # DEFSNG's range row must make the default wrong first: the default type is
    # double, so `DEFSNG A-C` alone proves nothing. DEFINT first.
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
    # DEF FN (measured), so the direct form tests that restriction, not the feature.
    ("deffn",   "def fna(x)=x+1",
     'DEF FNA(X)=X+1:PRINT"[";FNA(2);"]"',           "stored",
     "SUBJECT:DEF_FN FORM:numeric absent => syntax error; real => 3"),
    # The result type is DEF FN's second form: a string-valued FN needs a GC root the
    # numeric one does not.
    # `FN` is the call side and `DEF FN` the definition side; the two rows below the
    # anchor define and call, but their subject is the DEF FN statement, so cutting
    # the FN dispatch in the evaluator is a cut neither can speak for. Two forms,
    # mirroring DEF FN's own: numeric and string-valued, which return through
    # different paths.
    ("fnkw",   'a=fnb(5)',
     'DEF FNB(X)=X*X:PRINT"[";FNB(5);"]"',                    "stored",
     "SUBJECT:FN FORM:numeric 25: the ARGUMENT reached the body. A call that passed "
     "0 reads 0, and one that returned the argument reads 5. "
     "\U0001f534 STORED THOUGH IT FITS DIRECT, AND THE FIRST CUT PROVES WHY: `DEF FN` "
     "is ILLEGAL DIRECT, so the direct form scored SUPPORTED on `Illegal direct` "
     "from BOTH machines -- an agreement about nothing."),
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

    # Printer surface. The LPTOUT device layer ships (zerobas-tape page-0 patch), so a
    # divergence here is statement-surface only. The printer is unplugged in the
    # harness by default and LSTOUT is not hang-safe unplugged (openmsx-printer-
    # pluggable), so these are crunch-only: executing LPRINT could wedge the run.
    # `LLIST` executes anyway: the hazard is real and is what the plug answers, but
    # the verb's only output is the printer, and the program stops at it on both
    # machines so nothing reaches the screen (direct mode has no program to list: an
    # empty log, for the opposite reason). Measured on both: the log reads
    # `10 LLIST:REM ZQ8\r\n`, byte for byte (evidence/kwdrain_llistchk.out@a5bdd1314).
    # The program being listed is the row's own, so the expected text is chosen, not
    # hoped for; `:REM ZQ8` is in it so that a listing that printed only the line
    # number, or mangled the token spacing, fails a row that asserted the verb's name
    # alone.
    # Measured blind shape: the same program without the `LLIST` (`10 REM ZQ8`) leaves
    # the log empty on both machines, so the reading exists only because the verb
    # ran.
    ("llist",   "llist",       "LLIST:REM ZQ8",  "stored",
     "NEEDS-LOG: " "FORM:list-to-printer the listing itself, off the printer log -- the row's own "
     "stored program. Absent => Syntax error on the SCREEN and an empty log, which "
     "is why the CLASS comes from the screen and only the TEXT from the log."),

    # Cassette / misc statements.
    # The cassette motor is readable: bit 4 of PPI port C is the motor line,
    # `INP(&HAA)AND16` is 16 with the motor OFF and 0 with it ON. A constant
    # `MOTOR OFF:PRINT"[ok]"` would score absence only.
    # The mask is load-bearing: the whole port reads 90/74 on the VG-8020 and 87/71 on
    # zerobas (evidence/mdr_probe.py@a5bdd1314, which also settled that DELETE and RENUM have
    # no happy-path reading in a sweep row at all). The other bits differ between the
    # machines, so a raw `INP(&HAA)` row would report a divergence that is not one.
    # Masked to bit 4 both machines agree exactly, and the 16 -> 0 step is the motor
    # line moving.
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
    # Kept deliberately, and weak. This row reproduces the TAB( mistake on purpose:
    # `TIME>=T` is `0>=0` on a machine with no TIME at all, so both sides answer -1
    # and the row reports SUPPORTED for a feature that does not exist. It shows that
    # a passing differential case proves nothing unless the absent-feature parse
    # gives a different answer.
    # WEAK rows are excluded from the tally and flagged in the report.
    ("time",    "time=0",
     'T=TIME:PRINT"[";TIME>=T;"]"',                  "direct",
     "WEAK: absent => variable TI, always 0, and `0>=0` is STILL true, so this "
     "row passes on a machine with no TIME. The `timetick` row is the real test."),
    # STORED mode, not direct: the line is 46 chars, so its prompt echo wraps across
    # two 40-column rows and screen_tail's echo match fails (?noecho, UNREADABLE). In
    # stored mode the echoed command is just "RUN". The MAX_DIRECT_ECHO guard below
    # catches this case.
    # The delay loop is an `%` loop because of the capture window, not the subject: a
    # default-type FOR is BCD arithmetic (faithful), and the 200/400-pass delay then
    # outran the batch window on zerobas only (vdp_d / timetick printed nothing). An
    # `%` loop runs the int16 path on both machines; the loop is only a delay.
    ("timetick", "a=time",
     'T=TIME:FOR I%=1 TO 400:NEXT:PRINT"[";TIME>T;"]"', "stored",
     "FORM:read THE discriminator: a real TIME advances across a delay loop; the "
     "variable `TI` does not. This is the row that catches the silent gap."),
    # `TIME = <expr>` is the write half (ex_time_assign, basic/time.asm@8ca6f6c:43), a
    # different handler from the `$CB` read selector.
    # It is also where TIME's value gets scored. `timetick` above can only ask
    # `TIME>T`, a boolean: zerobas is 2.5-3.8x slower than the reference, so a delay
    # loop's TIME value would diverge on interpreter speed and report it as a TIME
    # defect. Writing a known value and reading it back has no such dependence.
    # `INT(TIME/100)`, not `TIME`: the clock ticks at 50/60 Hz between the write and
    # the read, so the raw value is not reproducible. Divided by 100 it is stable for
    # ~100 ticks, and both readings sit exactly on a multiple.
    ("time_c",  "time=30000",
     'TIME=30000:A=INT(TIME/100):TIME=10000:B=INT(TIME/100):PRINT"[0e";A;B;"]"',
     "stored",
     "NOECHO:[0e FORM:write the ASSIGNMENT form. `[0e 300  100 ]` -- two different "
     "written values read back, so a TIME= that parsed and dropped the value shows "
     "up, and the reading is a VALUE rather than the boolean `timetick` is forced "
     "into by the interpreter-speed difference."),

    # INTERVAL, the retraction case. It is not a keyword on either side (it is
    # INT+"ER"+VAL), so CRUNCH is expected to match while SUPPORT is expected to
    # differ. A probe design that reports this row as "fine" is broken.
    ("interval", "interval on",
     None,                                           "direct",
     "needs a stored ON INTERVAL=n GOSUB program + a timed window; covered by "
     "probes/basic/basic_probe_interval_trap.py (T5 slice), not duplicated here"),

    # Random-access float conversions (the MKI$/CVI integer pair ships).
    # MKI$ is the family control: the reference answered `Illegal function call` to
    # `LEN(MKS$(1))`, which could mean either "MKS$ needs Disk BASIC on this diskless
    # VG-8020" or "my expression is wrong". MKI$ is implemented on both sides, so it
    # separates the two readings.
    ("mki",     'a$=mki$(1)',   'PRINT"[";LEN(MKI$(1));"]"',  "direct",
     "NEEDS-DISK: " "control for the MK/CV family — MKI$ ships in zerobas"),
    # Same axis: `mki` reads `LEN(MKI$(1))` = 2, which an MKI$ returning two
    # arbitrary bytes passes. 258 is $0102, so the two bytes differ and the row sees
    # the value and the byte order: little-endian is `[ 2  1 ]`, a big-endian store
    # reads `[ 1  2 ]`.
    # Split so every statement types in 38 columns: kwtime types explicitly numbered
    # lines and cannot deliver a longer one. `B$` holds the RIGHT$ the PRINT would
    # otherwise compute inline.
    ("mki_c",   'a$=mki$(258)',
     'A$=MKI$(258):B$=RIGHT$(A$,1):PRINT"[";ASC(A$);ASC(B$);"]"',        "stored",
     "NEEDS-DISK: " "FORM:int-to-string the BYTES and their ORDER -- 258 = $0102 "
     "stored low byte "
     "first, so `[ 2  1 ]`. `mki` reads only the LENGTH, which any two bytes pass, "
     "and `mki_b` further down reads only the FIRST byte, so neither can see the "
     "byte ORDER: a big-endian store reads `[ 1  2 ]` here and `[ 1 ]` there."),
    ("mks",     'a$=mks$(1)',   'PRINT"[";LEN(MKS$(1));"]"',  "direct",
     "NEEDS-DISK: " "FORM:single-to-string absent => syntax error; real => 4"),
    # Same axis as `mki`: a length cannot see content, and 4 is what any four bytes
    # read. The single-precision byte layout is not predicted here: the row prints
    # the first byte, and both machines must agree on it. A stub returning four zeros
    # reads a different first byte from the real encoder.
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

    # The MK/CV family is the thinnest coverage in the tree (measured): `make kwcover`
    # over a full 83-suite / 46 969-line capture reports CVD at 2 suites and
    # MKI$/MKS$/MKD$/CVS at 3, and the only non-kwsweep suite that types any of them
    # is `lnblank-acceptance`, as tokeniser subjects (`20 CALL X`, `20 CALLX5`),
    # never executed. So each word has one scoring row, and these rows add the forms
    # it cannot reach.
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

    # Four words whose filed blocker was a constant or a mode, all stale
    # (evidence/kwdrain_misc3.py@a5bdd1314, both machines).
    # `SCREEN` was filed as "its only discriminating value is a MODE CHANGE, and
    # SCREEN 1 is 32 columns while this capture parses a 40-column screen". Nothing
    # makes the row stay in the mode: `SCRMOD` ($FCAF) is declared in
    # basic/sysvars.inc, so the row switches, reads, comes back and prints from
    # SCREEN 0, the shape the graphics rows use.
    # `KEY` was filed as blocked because FNKSTR is not in basic/sysvars.inc and
    # guessing $F87F would build on an unverified constant. `KEY LIST` puts the
    # definitions on the screen, which needs no constant. Measured: the ten defaults
    # agree on both machines, so the only difference the row can see is the one it
    # makes.
    # `USR` was filed as needing "machine code to call". One POKEd $C9 is machine
    # code: a bare RET leaves DAC alone, so USR returns its argument.
    ("usrkw",    "a=usr(0)",
     'POKE-8192,&HC9:DEFUSR=-8192:A=USR(7):PRINT"[U";A;"]"',   "stored",
     "D-KWRIG: the POKEd byte is a RET, so USR(7) returns 7 -- and the stub shape "
     "measures 0 (an undefined array subscripted by 7), so the row separates on a "
     "FORM:default VALUE. $E000 is the cell `pokekw` already uses."),
    # MSX has ten user-routine vectors and `USR<n>` selects which, so the numbered
    # form reaches a different address. `DEFUSR1` must be set for it: a USR that
    # ignored the digit would read vector 0 and answer whatever that holds.
    # `DEF USR` is a statement and the two rows above are `USR`'s; their subject is
    # the function that reads the vector, so cutting `DEF`'s stmt_table entry is a cut
    # neither can speak for. These two carry the same bodies under their own subject:
    # the reading is the same 7, and here it proves the DEF USR statement put the
    # address in the cell.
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
    # SCREEN's second argument is real here. RG1SAV ($F3E0, declared) is the VDP register 1 mirror whose bits
    # 1..0 are the sprite size, so the row prints the mirror at size 3 and again at
    # size 0: the two readings must differ by exactly 3 and agree in every other bit.
    # `SCREEN 1,,99` once applied 99 as the sprite size (basic/screen.asm@25b10e0:121)
    # and no row could see it: the old `and $03` turned it into size 3, and a wrong
    # sprite size does not show in SCRMOD, the only cell `screenkw` reads.
    ("screenkw_c", "screen 2,3",
     'SCREEN2,3:A=PEEK(&HF3E0):SCREEN2,0:B=PEEK(&HF3E0):SCREEN0:PRINT"[0c";A;B;"]"',
     "stored",
     "NOECHO:[0c FORM:sprite-size the SPRITE-SIZE argument, read back through "
     "RG1SAV ($F3E0). A and B must differ by exactly 3 (bits 1..0) and match "
     "everywhere else -- a handler that wrote the whole register, or the wrong "
     "one, moves the other bits too."),
    # The third form, which TODO.md filed as unmeasurable ("the key click has no cell
    # any row here can read"). CLIKSW $F3DB is a published work-area cell and both
    # references move it.
    # The sentinel is the control: reading 0 after `SCREEN ,,0` proves nothing alone,
    # since the cell may have been 0 already. POKEing 99 first means a row that reads
    # 0 has watched SCREEN write it.
    # `,,2` is in the row on purpose: both references store the byte raw, so an
    # implementation that normalised to 0/1 would look right on the first two values
    # and be wrong on the first one anyone varies.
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
    # The row above performs the assignment and cannot score it: a row declares one
    # `FORM:`, and that one is `list`.
    # This row reads the assignment as the behaviour it is: a function-key macro
    # types its string into the keyboard buffer when the key is pressed, and the
    # key-matrix rig can press it (`NEEDS-HOLD:6,0x20` is F1, the same hold the
    # `onkey` rows use). `INKEY$` reads back what the macro typed.
    # Its control is the default macro: F1 defaults to `color `, so holding F1 with no
    # assignment reads `co` on both machines (evidence/keyassign_probe.py@a5bdd1314). If that
    # ever read `ZQ`, or nothing, the rig would not be reaching the key. The
    # difference between `co` and `ZQ` is the assignment, and neither is a constant.
    # `KEY 1,""` before the PRINT is load-bearing: the macro auto-repeats while the
    # key is held (the same flood that made the `onkey` rows read `?noecho` on the
    # faster reference), and without disarming the screen is an unparseable run of
    # `color color color...`.
    ("keykw_b",  'key 1,"x"',
     '''KEY 1,"ZQ":A$="":T=TIME:W$="WWWWWWWWWWWWWWWWWW":A$=A$+INKEY$:V$="VVVVVVVVVVVVVVVVVV":IF LEN(A$)<2 AND TIME-T<99 THEN 30:KEY 1,"":PRINT"[3r";LEFT$(A$,2);"]"''',
     "stored",
     "NEEDS-HOLD:6,0x20 FORM:assign `ZQ` typed BY THE MACRO with F1 held -- the "
     "assigned string coming back through `INKEY$`. Unassigned, the same hold "
     "reads `co` from F1's default `color `, so the reading is the assignment and "
     "not the rig"),
    # `KEY ON` / `KEY OFF`: the obvious instrument, the function-key line in VRAM
    # (`KEY OFF` blanks it), has a layout that differs between the machines:
    # `PEEK(&HF3B0)` (LINLEN) reads 37 on the VG-8020 and 39 on zerobas (measured),
    # and the reference's assigned string lands at name-table offset 922 while a
    # fixed offset reads a space on the other side. A row on it scored SUPPORTED on
    # `32` from both machines, an agreement about a blank cell
    # (evidence/keyline_probe.py@3934b4f4d found the real offset).
    # The instrument used instead is the text window: `KEY ON` reserves the bottom
    # line for the function-key display, so the window is one row shorter, and a row
    # index is machine-independent where a name-table offset is not. `LOCATE 0,23`
    # then `CSRLIN` reads:
    #     KEY OFF   23 on the VG-8020 and 23 here      -- agree
    #     KEY ON    22 on the VG-8020 and 23 here      -- DIVERGENT
    # Before the fix, `KEY ON` did not reserve the line here, a tier 1 defect.
    # `CRTCNT` ($F3B1) is not the observable: it reads 24 on both machines in both
    # states, delta 0, so a row on it would agree on a constant
    # (evidence/akcm_probe.py@a5bdd1314).
    # With the line painted and the row reserved (`key_on` decrements `CRTCNT`),
    # `KEY ON` takes row 23 and `LOCATE 0,23` clamps to 22, as the reference does.
    # Same `CLS`-then-print shape as `keykw_off` below, and the same NOECHO: anchor:
    # the CLS that normalises the scroll geometry takes the echoed command with it.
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
    # `WAIT p,m` returns when `INP(p) AND m` is non-zero, so a mask of 0 never
    # returns; the mask has to be chosen from a measured port: INP(&HA8) reads 240 on
    # zerobas and on the VG-8020 (evidence/kwdrain_misc3.out@a5bdd1314), and &HFF is satisfied
    # by any non-zero read. The row was shown to return before it was written
    # (evidence/kwdrain_waitchk.py@a5bdd1314), with the mask-0 form as the control: it
    # returns nothing, which says the machine really blocks and this WAIT is not a
    # no-op.
    # The row cannot see a WAIT that parsed and returned immediately. WAIT has no
    # observable but blocking, so the row scores absence (a missing WAIT makes
    # `WAIT &HA8,&HFF` a Syntax error) and the blocking itself is scored by that
    # control, which can never be a sweep row because it does not come back.
    ("waitkw",   "wait 0,1",
     'WAIT &HA8,&HFF:PRINT"[Y1]"',                              "stored",
     "FORM:port-mask D-KWRIG: mask &HFF against a port measured at 240 on both machines"),
    # The third operand inverts the sense of the test. The same measured port carries
    # it: INP(&HA8) is 240 on both machines, so its low nibble is zero. `WAIT
    # &HA8,&H0F` alone would spin forever, and `WAIT &HA8,&H0F,&H0F` returns at once
    # because the xor turns those four zero bits into ones. A WAIT that parsed the xor
    # and dropped it does not come back, so `[1m]` is the xor being applied and not
    # merely accepted. `ex_wait` (basic/vdpio.asm `ex_wait`) applies it, which is why
    # this row is safe to run; the row above scores absence, this one the operand.
    ("waitkw_b", "wait 0,1,1",
     'WAIT &HA8,&H0F,&H0F:PRINT"[1m]"',                         "stored",
     "FORM:port-mask-xor the low nibble of 240 is 0, so only the xor can satisfy the mask"),

    # --- the printer pair. They need a plugged printer (NEEDS-PRINTER:): with nothing
    # on the port both rows produce no output at all on both machines, the LSTOUT hang
    # (measured, evidence/kwdrain_lptchk.out@a5bdd1314).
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
