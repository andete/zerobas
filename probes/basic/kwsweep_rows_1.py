# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 1 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # ---------------------------------------------------------------- controls
    # Known-shipped words. They are the CONTROL GROUP: if one of these comes back
    # anything but SUPPORTED, the apparatus is lying and no other row is
    # trustworthy. (The T3 KEY lesson: distrust a baseline that cannot produce a
    # non-zero answer.)
    ("abs",     "a=abs(-5)",          'PRINT"[";ABS(-5);"]"',            "direct", "FORM:magnitude control"),
    ("int",     "a=int(1.7)",         'PRINT"[";INT(1.7);"]"',           "direct", "FORM:floor control"),
    ("len",     'a=len("ab")',        'PRINT"[";LEN("ab");"]"',          "direct", "FORM:length control"),
    ("chr",     "a$=chr$(65)",        'PRINT"[";CHR$(65);"]"',           "direct", "FORM:code-to-char control"),
    ("mid",     'a$=mid$("hi",1,1)',  'PRINT"[";MID$("hi",2,1);"]"',     "direct", "FORM:substring-3arg control"),
    # 🌾 D-KWBATCH6: MID$ HAS THREE FORMS AND ONLY THE THREE-ARGUMENT READ HAD A ROW.
    # The two-argument read runs to the END of the string, which is a different
    # length computation, not a different input.
    ("mid_b",   'a$=mid$("hello",3)',
     'PRINT"[";MID$("hello",3);"]"',                  "direct",
     "FORM:substring-to-end the TWO-argument form, which runs to the end of the "
     "string -- `llo`. The three-argument row supplies the length, so it cannot "
     "see a handler that computes the default one wrongly."),
    # 🔴 AND MID$ IS ALSO A STATEMENT. `ex_mid_stmt` (basic/str-engine.asm `ex_mid_stmt`) is
    # a SEPARATE handler from the function selector, so no read row reaches it --
    # the same shape as VDP(n) and TIME.
    ("mid_c",   'mid$(a$,2,3)="xyz"',
     'A$="abcdef":MID$(A$,2,3)="XYZ":PRINT"[";A$;"]"',  "stored",
     "FORM:assign the ASSIGNMENT statement, which has its own handler. Reading the "
     "WHOLE string is the point: `aXYZef` shows the replaced span AND that the "
     "bytes either side are untouched, where a handler that rebuilt the string "
     "would pass a substring-only check."),
    ("instr",   'a=instr("ab","b")',  'PRINT"[";INSTR("ab","b");"]"',    "direct", "FORM:search control"),
    # 🌾 D-KWBREADTH batch 9: the row above uses the TWO-argument form, and the only
    # three-argument coverage is `instr_t3`, which passes an INVALID start of 0. The
    # VALID start form is untested: `INSTR(2,"ABA","A")` must skip the first "A" and
    # find the one at 3, where a start argument that is parsed and discarded says 1.
    ("instr_b", 'a=instr(2,"aba","a")', 'PRINT"[";INSTR(2,"ABA","A");"]"',  "direct",
     "D-KWDRAIN: the 3-argument START form -- 3, not 1. A start that parses and is "
     "FORM:search-from then ignored finds the FIRST A and reads 1."),
    ("hex",     "a$=hex$(255)",       'PRINT"[";HEX$(255);"]"',          "direct", "FORM:to-hex control"),
    ("sqr",     "a=sqr(9)",           'PRINT"[";SQR(9);"]"',             "direct", "FORM:square-root control"),
    ("peek",    "a=peek(0)",          'PRINT"[";PEEK(0)>=0;"]"',         "direct", "FORM:address-read control"),
    # D-KWBATCH7: `peek` reads `PEEK(0)>=0`, a BOOLEAN, which is the fourth
    # screening axis and PEEK's only evidence. The byte PEEK reads back is scored
    # by `pokekw` -- but that row's SUBJECT is POKE. This one's crunch body is
    # `a=peek(-8192)`, so the reading is scored for PEEK.
    ("peek_b",  'a=peek(-8192)',
     'POKE-8192,66:PRINT"[";PEEK(-8192);"]"',        "stored",
     "FORM:address-read the VALUE, not its non-negativity -- 66, the byte just "
     "POKEd. `peek` asks `PEEK(0)>=0`, which is true of every possible byte."),
    ("varptr",  "a=varptr(b)",        'B=1:PRINT"[";VARPTR(B)>0;"]"',    "direct", "control"),
    # 🌾 D-KWBREADTH batch 8: `VARPTR(B)>0` is a half-plane. The ABSOLUTE address is
    # machine-dependent (RAM layouts differ), but a DELTA cancels the base: the
    # element STRIDE of a numeric array is 8 on all three machines (MSX defaults to
    # DOUBLE), measured in scratchpad/boolaxis_probe.py before this row was written.
    # 🔴 AND `A=0:B=0` FIRST IS LOAD-BEARING, WHICH THE FIRST VERSION LEARNED THE
    # HARD WAY. MSX stores SIMPLE variables BEFORE arrays, so creating B after
    # taking A=VARPTR(Z(1)) MOVES THE ARRAY between the two reads: the row read
    # `[-3 ]` instead of `[ 8 ]`, agreed on both machines, and was scored SUPPORTED
    # with a note claiming a stride of 8 that its own reading contradicted. The
    # SPLIT was mine -- forced by the 34-char body limit -- so the apparatus changed
    # the thing it measured [[apparatus-is-part-of-the-measurement]]. Declaring both
    # variables up front pins the array in place.
    ("varptr_b", 'a=varptr(z(1))',
     'A=0:B=0:DIM Z(4):A=VARPTR(Z(1)):B=VARPTR(Z(0)):PRINT"[";A-B;"]"',       "stored",
     "D-KWDRAIN: VARPTR's arithmetic, not its non-zero-ness -- the array element "
     "stride, 8 (MSX defaults to DOUBLE). A delta, so the machine-dependent base "
     "FORM:variable cancels; A and B are created BEFORE the DIM so the array cannot move."),
    # 🟢 D-VARPTRCH (2026-09-30): the FILE-CHANNEL form. Its address is machine-
    # specific like the variable form's, so the row reads the DELTA -- the FCB
    # stride, 265 on both references and here since D-FCBSHAPE S1+S2
    # (scratchpad/varptrch_run.out). MAXFILES=1 goes back AFTER the PRINT: an
    # assignment to MAXFILES is an implicit CLEAR (the INPUT$ row's lesson).
    ("varptr_ch", 'a=varptr(#1)',
     'MAXFILES=2:A=VARPTR(#1):B=VARPTR(#2):PRINT"[";B-A;"]":MAXFILES=1', "stored",
     "FORM:file-channel D-VARPTRCH: the FCB stride, 265 -- 9 header + the 256 B "
     "record. It was Syntax error here; a 306 B block (before D-FCBSHAPE) reads 306."),
    ("stick",   "a=stick(0)",         'PRINT"[";STICK(0);"]"',           "direct", "control"),
    # 🌾 D-KWPLUG: `stick` below reads the idle 0 a stub also returns. This one holds
    # the CURSOR-UP key (matrix row 8, bit $20) and reads the direction code.
    ("stick_hold", 'a=stick(0)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STICK(0)THEN S=STICK(0):V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[2d";S;"]"',
     "stored",
     "NEEDS-HOLD:8,0x20 SUBJECT:STICK FORM:cursor-keys 1 = UP: `STICK(0)` reads the "
     "CURSOR KEYS off the matrix, and the direction CODE separates it from any "
     "non-zero constant"),
    ("erase",   "erase a",            'DIM Q(2):ERASE Q:PRINT"[ok]"',    "direct", "control"),
    # 🌾 D-KWBATCH5: `erase` prints a CONSTANT `[ok]` -- the third screening axis,
    # and an ERASE that parsed and did nothing prints it just as happily. The effect
    # is that the name becomes FREE TO DIM AGAIN: without the ERASE the second DIM
    # is `Redimensioned array`, and with it the array comes back fresh, so the
    # element that held 5 reads 0.
    ("erase_b", 'erase q',
     'DIM Q(2):Q(1)=5:ERASE Q:DIM Q(2):PRINT"[";Q(1);"]"',               "stored",
     "FORM:free-array the EFFECT: `[ 0 ]` -- the array was erased, re-dimmed and "
     "came back cleared. An ERASE that did nothing makes the second DIM a "
     "`Redimensioned array` error instead."),
    ("swapctl", "a=1",                'A=1:PRINT"[";A;"]"',              "direct", "control (bare assign)"),

    # ------------------------------------------------- D-KWDRAIN coverage rows
    # 🎯 JOOST'S STANDING ORDER (2026-09-11): *"get rid of the 'no known gap'
    # items in the table, so we have more known tier-ed work."* A "no known gap"
    # keyword is NOT one that is fine -- it is one nobody has attributed evidence
    # to, and with TIER 2 and TIER 3 empty the binding constraint stopped being
    # "fix the next defect" and became "find out what is actually broken".
    # These rows carry the CHEAPEST-CONTEXT verbs: pure functions and operators,
    # one differential each, no device and no file state. Each exec line prints a
    # value the reference must match, so the row SCORES rather than merely
    # exercising [[exercised-is-not-verified]].
    # 🔴 NOT "control": a control that comes back unsupported means the APPARATUS
    # is lying and voids the run. These are the words under test, so an
    # unsupported one here has to read as a FINDING instead.
    # ⚠️ Fractional rows (ATN, EXP, CDBL(1)/3) are deliberate -- formatting and
    # precision are exactly where a clean-room mathpack diverges, and a row that
    # only ever prints 0 or 1 cannot see it.
    ("asc",     'a=asc("A")',         'PRINT"[";ASC("A");"]"',         "direct", "FORM:code-of D-KWDRAIN"),
    ("cint",    'a=cint(1.7)',        'PRINT"[";CINT(1.7);"]"',        "direct", "FORM:to-integer D-KWDRAIN"),
    ("cdbl",    'a=cdbl(1)',          'PRINT"[";CDBL(1)/3;"]"',        "direct", "FORM:to-double D-KWDRAIN"),
    ("csng",    'a=csng(1.5)',        'PRINT"[";CSNG(1.5);"]"',        "direct", "FORM:to-single D-KWDRAIN"),
    ("fix",     'a=fix(-1.7)',        'PRINT"[";FIX(-1.7);"]"',        "direct", "FORM:truncate D-KWDRAIN"),
    ("sgn",     'a=sgn(-3)',          'PRINT"[";SGN(-3);"]"',          "direct", "FORM:sign D-KWDRAIN"),
    ("sin",     'a=sin(0)',           'PRINT"[";SIN(0);"]"',           "direct", "D-KWDRAIN"),
    # 🔴 D-KWTRIGVAL: `SIN(0)` IS 0 AND SO IS A STUB. The row above reads the one
    # argument whose answer a do-nothing function also gives -- the same axis as
    # `PEEK(0)>=0` and `INP(&HA8)>0`. `COS(0)` is 1 and escapes it; SIN and TAN do
    # not. Scaled by 1000 and truncated so the reading is an INTEGER both machines
    # must agree on rather than a float rendering.
    ("sin_b",   'a=sin(1)',   'PRINT"[";INT(SIN(1)*1000);"]"',  "direct",
     "FORM:sine SIN at an argument where 0 is the WRONG answer -- 841."),
    ("cos",     'a=cos(0)',           'PRINT"[";COS(0);"]"',           "direct", "FORM:cosine D-KWDRAIN"),
    ("tan",     'a=tan(0)',           'PRINT"[";TAN(0);"]"',           "direct", "D-KWDRAIN"),
    ("tan_b",   'a=tan(1)',   'PRINT"[";INT(TAN(1)*1000);"]"',  "direct",
     "FORM:tangent TAN at an argument where 0 is the WRONG answer -- 1557. "
     "`TAN(0)` is 0, which a stub returns too."),
    ("atn",     'a=atn(1)',           'PRINT"[";INT(ATN(1)*1000);"]"', "direct", "FORM:arctangent D-KWDRAIN"),
    ("exp",     'a=exp(1)',           'PRINT"[";INT(EXP(1)*1000);"]"', "direct", "FORM:exponential D-KWDRAIN"),
    ("log",     'a=log(1)',           'PRINT"[";LOG(1);"]"',           "direct", "FORM:logarithm D-KWDRAIN"),
    ("mod",     'a=7 mod 3',          'PRINT"[";7 MOD 3;"]"',          "direct", "FORM:modulo D-KWDRAIN"),
    ("notop",   'a=not 0',            'PRINT"[";NOT 0;"]"',            "direct", "FORM:bitwise-not D-KWDRAIN"),
    ("andop",   'a=5 and 3',          'PRINT"[";5 AND 3;"]"',          "direct", "FORM:bitwise-and D-KWDRAIN"),
    ("orop",    'a=5 or 3',           'PRINT"[";5 OR 3;"]"',           "direct", "FORM:bitwise-or D-KWDRAIN"),
    ("xorop",   'a=5 xor 3',          'PRINT"[";5 XOR 3;"]"',          "direct", "FORM:bitwise-xor D-KWDRAIN"),
    ("oct",     'a$=oct$(8)',         'PRINT"[";OCT$(8);"]"',          "direct", "FORM:to-octal D-KWDRAIN"),
    # 🌾 D-KWBARS: `VAL` had NO kwsweep row at all -- not a thin one, none -- and no
    # authored bar. The bar comes from docs/spec-basic-val.md, which measured the
    # reference across 40 shapes and named the five things VAL does: a signed
    # INTEGER, a FRACTION, an EXPONENT, a RADIX PREFIX, and a PARTIAL PARSE that
    # stops at the first byte it cannot use. ⚠️ `VAL` NEVER RAISES ON JUNK -- it
    # returns 0 -- so a wrong answer here is SILENT, which is why each row reads a
    # value no other form produces rather than checking that it did not error.
    ("valkw",   'a=val("-12")',       'PRINT"[";VAL("-12");"]"',       "direct",
     "FORM:integer the signed integer path"),
    ("valkw_b", 'a=val("1.5")',       'PRINT"[";VAL("1.5");"]"',       "direct",
     "FORM:fraction 1.5, not 1: the DECIMAL POINT. Truncating to the integer path "
     "is what this row is for (docs/spec-basic-val.md \u00a72 measured exactly that)"),
    ("valkw_c", 'a=val("1e3")',       'PRINT"[";VAL("1E3");"]"',       "direct",
     "FORM:exponent 1000, not 1: the EXPONENT is consumed, not left as junk"),
    ("valkw_d", 'a=val("&hff")',      'PRINT"[";VAL("&HFF");"]"',      "direct",
     "FORM:radix-prefix 255: `&H` is a RADIX, and a scanner that only knows decimal "
     "reads 0 here -- the silent wrong answer, not an error"),
    ("valkw_e", 'a=val("12abc")',     'PRINT"[";VAL("12ABC");"]"',     "direct",
     "FORM:partial-parse 12: the scan STOPS at the first byte it cannot use and "
     "keeps what it had, where `VAL(\"ABC\")` is 0"),
    ("left",    'a$=left$("abc",2)',  'PRINT"[";LEFT$("abc",2);"]"',   "direct", "FORM:prefix D-KWDRAIN"),
    ("right",   'a$=right$("abc",2)', 'PRINT"[";RIGHT$("abc",2);"]"',  "direct", "FORM:suffix D-KWDRAIN"),
    ("str",     'a$=str$(5)',         'PRINT"[";STR$(5);"]"',          "direct", "FORM:number-to-string D-KWDRAIN"),
    ("stringf", 'a$=string$(3,"x")',  'PRINT"[";STRING$(3,"x");"]"',   "direct", "FORM:repeat D-KWDRAIN"),
    ("space",   'a$=space$(3)',       'PRINT"[";LEN(SPACE$(3));"]"',   "direct", "D-KWDRAIN"),
    # 🌾 D-KWBATCH5: A LENGTH CANNOT SEE CONTENT -- the second screening axis, and
    # `space` reads `LEN(SPACE$(3))`, which a SPACE$ returning "xxx" passes. This
    # reads the BYTES, first and last, so the padding has to actually be spaces and
    # the string has to be spaces all the way through rather than one space and two
    # of something else.
    # ⏱ D-KWTLONG (2026-09-24): SPLIT SO EVERY STATEMENT TYPES IN 38 COLUMNS --
    # kwtime types explicitly numbered lines and cannot deliver one longer, so
    # this row's keyword had no T2 reading. The READING is unchanged: `B$` holds
    # the same RIGHT$ the PRINT used to compute inline.
    ("space_b", 'a$=space$(3)',
     'A$=SPACE$(3):B$=RIGHT$(A$,1):PRINT"[";ASC(A$);ASC(B$);"]"',        "stored",
     "FORM:pad the CONTENT, not the length -- `[ 32  32 ]`, the first byte and the "
     "last, both the space character."),
    # 🔴 CSRLIN GETS A SECOND ROW, AND THE FIRST ONE IS WHY. The original
    # `csrlin` row is scored WEAK, and `tools/tier_table.py` EXCLUDES weak rows
    # from evidence -- so CSRLIN's DIVERGENT verdict (ref `[ 4 ]` vs zb `[ 3 ]`)
    # counts as nothing and the keyword reads as "no known gap", i.e. a measured
    # divergence that the attribution table cannot see
    # [[an-unnamed-outcome-reads-as-no-outcome]]. That divergence is an ARTIFACT
    # of absolute cursor geometry against the echoed prompt, not a defect: the
    # weak row's own note records CSRLIN measured CORRECT on 2026-09-07
    # (D-WAITGAP -- LOCATE 0,5 -> 5, 0,10 -> 10) and all three sides answering 2
    # to CLS:PRINT:PRINT. So this row reads the DELTA across two PRINTs, which is
    # what the three machines agree on, and which a stub still fails: an absent
    # CSRLIN parses as a variable and gives 0-0 = 0, not 2.
    ("csrlind", 'a=csrlin',           'A=CSRLIN:PRINT:PRINT"[";CSRLIN-A;"]"', "stored",
     "FORM:row-read D-KWDRAIN"),
    ("let",     'let a=5',            'LET A=5:PRINT"[";A;"]"',        "direct", "FORM:assign D-KWDRAIN"),
    ("rem",     'rem x',              'PRINT"[";1;"]":REM z',          "direct", "FORM:comment D-KWDRAIN"),

    # ------------------------------------------------ D-KWDRAIN batch 2 (2026-09-12)
    # 🔴 THE SYNTAX PARTICLES NEEDED A TRICK, AND IT IS LEGITIMATE. `tier_table.py`
    # credits a row to the FIRST keyword token in its CRUNCH body, and THEN / ELSE /
    # TO / STEP / OFF / USING can never be first in valid BASIC -- so on the obvious
    # spelling they could never be attributed at all, however well they work. The
    # crunch body is CRUNCHED AND NEVER EXECUTED (see the header contract), so these
    # rows put the particle first in the crunch -- which is exactly what Layer 1 is
    # for, checking that the word tokenises -- while the exec line drives it in real
    # syntax. `then a=1` crunches; `IF 2>1 THEN PRINT"[3]"` is what runs.
    # ⚠️ RND IS SCORED FOR EXISTENCE AND RANGE, NOT FOR ITS SEQUENCE. `RND(1)<1` is
    # true on any conforming implementation and false on a stub (an absent RND parses
    # as a variable, making `RND(1)` a subscript). Whether zerobas's PRNG SEQUENCE
    # matches the reference's is a separate question this row does not ask, and
    # filing it as answered here would be the "agrees for the wrong reason" trap.
    ("rnd",     'a=rnd(1)',           'PRINT"[";RND(1)<1;"]"',                "direct", "D-KWDRAIN"),
    # 🔴 D-KWTRIGVAL: `rnd`'s `RND(1)<1` IS A BOOLEAN and a stub returning 0
    # satisfies it -- but `rnd_b` FURTHER DOWN ALREADY READS THE RESEEDED DRAW
    # (438 on both references), so RND needed a TAG, not a row. The duplicate-key
    # guard caught the row I was about to add, for the second time today.
    # 🌾 D-KWBREADTH batch 8, AND IT ANSWERS THE QUESTION THE ROW ABOVE DECLINES.
    # That note says whether zerobas's PRNG SEQUENCE matches the reference's is "a
    # separate question this row does not ask". It is now MEASURED: `RND(negative)`
    # reseeds deterministically (A=RND(-1):B=RND(-1) gives A=B on all three) and the
    # value after the reseed is the SAME on all three -- INT(RND(-1)*10000) = 438 on
    # the VG-8020, the CF-3300 and zerobas (scratchpad/boolaxis_probe.py).
    ("rnd_b",   'a=rnd(-1)',
     'A=RND(-1):PRINT"[";INT(A*10000);"]"',                                   "stored",
     "D-KWDRAIN: the SEQUENCE, not the range -- `RND(1)<1` is true on any "
     "conforming implementation. After a negative reseed the value is 438 on both "
     "FORM:reseeded-draw references and here, so the generator itself agrees."),
    ("cvi",      'a=cvi("ab")',        'PRINT"[";CVI(MKI$(7));"]"',              "direct",
     "NEEDS-DISK: " "absent => syntax error; real => 7. 🔴 TAGGED AFTER THE FACT: "
     "written untagged it came back EXTRA -- ref `Illegal function call` vs zb "
     "`[ 7 ]` -- which is EXACTLY the mis-attribution this file's header "
     "describes, a diskless VG-8020 measured against zerobas's disk-equipped "
     "build and the difference blamed on zerobas. The rest of the MK/CV family "
     "FORM:string-to-int was already tagged; this row simply had not been."),
    ("using",   'using "##"',         'PRINT USING"##";7',                    "direct",
     "SUBJECT:PRINT_USING FORM:integer-field D-KWDRAIN"),
    # 🌾 D-KWBREADTH batch 4: the `using` row covers ONE format string, and `##`
    # is the one that needs no fraction, no rounding and no sign. `#.##` needs all
    # three -- 3.146 must round to 3.15, not truncate to 3.14.
    ("using_b", 'using "#.##"',
     'PRINT"[";:PRINT USING"#.##";3.146;:PRINT"]"',                      "stored",
     "SUBJECT:PRINT_USING FORM:fraction-field D-KWDRAIN: the FRACTIONAL field, "
     "where `##` cannot reach -- placement of the point AND the rounding of the "
     "discarded digit"),
    # D-KWPARTIAL: the format string is a small language and its FIELD TYPES are the
    # forms. Two were covered; these are the other three.
    ("using_c", 'using "+##"',
     'PRINT"[";:PRINT USING"+##";7;:PRINT"]"',        "stored",
     "SUBJECT:PRINT_USING FORM:sign the explicit SIGN field, which a format "
     "handler that only counts digit positions drops."),
    ("using_d", 'using "!"',
     'PRINT"[";:PRINT USING"!";"ABC";:PRINT"]"',      "stored",
     "SUBJECT:PRINT_USING FORM:string-field `!` takes the FIRST character of the "
     "string argument, so `ABC` prints as `A` -- a numeric-only format handler "
     "cannot do it at all."),
    ("using_e", 'using "##.##^^^^"',
     'PRINT"[";:PRINT USING"##.##^^^^";123.4;:PRINT"]"',  "stored",
     "SUBJECT:PRINT_USING FORM:exponential the `^^^^` EXPONENTIAL field. The exact "
     "spacing is not predicted here; what makes it a reading is that both machines "
     "must produce the same one."),
    ("then",    'then a=1',           'IF 2>1 THEN PRINT"[3]"',               "direct", "D-KWDRAIN"),
    ("elsekw",  'else a=1',           'IF 0 THEN PRINT 1 ELSE PRINT"[8]"',    "direct", "D-KWDRAIN"),
    ("tokw",    'to 5',               'FOR I=1 TO 3:NEXT:PRINT"[";I;"]"',     "direct", "D-KWDRAIN"),
    ("stepkw",  'step 2',             'FOR I=1TO5STEP2:NEXT:PRINT"[";I;"]"',  "stored", "D-KWDRAIN"),
    ("offkw",   'off',                'INTERVAL OFF:PRINT"[9]"',              "direct", "D-KWDRAIN"),
    ("ifkw",    'if 1 then a=2',      'IF 3>2 THEN PRINT"[4]"',               "direct", "FORM:then D-KWDRAIN"),
    # 🌾 D-KWIF2: IF's other two forms. `ifkw` above takes the THEN branch, so it
    # cannot see an ELSE that was parsed and dropped, nor the `IF ... GOTO` form,
    # which is a different grammar and not a THEN with a GOTO after it.
    # 🔴 AND IT IS **STORED**, NOT DIRECT, THOUGH IT FITS. At exactly 38 chars it
    # clears the MAX_DIRECT guard and still came back `?noecho` on BOTH machines:
    # the ceiling is reachable but the ECHO is not usable there. Same shape as
    # `vpoke_b2`, whose note records the same lesson at 37. Stored with its own
    # marker instead.
    # ⏱ D-KWTLONG (2026-09-24): `?` for PRINT -- the same token, 12 columns
    # shorter, so kwtime can type the line (it was 41 with its `10 `).
    ("ifkw_b",   'if 0 then a=1 else a=2',
     'IF 0 THEN ?"[1i]" ELSE ?"[1h]"',                "stored",
     "NOECHO:[1h FORM:else the ELSE branch, taken because the condition is FALSE. "
     "`[1h]`; an "
     "ELSE that was parsed and dropped prints nothing at all, and one that fell "
     "through to the THEN prints `[1i]`."),
    # 🎯 `IF <expr> GOTO <line>` -- no THEN. The padding forces the PRINT onto line
    # 40 so the jump has a target; verified with omsx_repl.as_stored first, and it
    # is long ASSIGNMENTS rather than `REM`, which would swallow the rest of its
    # line the way onkw_b's first cut did.
    ("ifkw_c",   'if 3>2 goto 40',
     'A=0:IF 3>2 GOTO 40:A=7:Z$="XXXXXXXXXXXXXXXXXXXXXXXX":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":PRINT"[1j";A;"]"',
     "stored",
     "NOECHO:[1j FORM:goto the THEN-less form. `A=7` sits AFTER the jump on line 10 "
     "and must be skipped, so `[1j 0 ]`; an IF that fell through reads `[1j 7 ]`."),
    # 🌾 D-KWBARS: `FOR` HAD NO ROW OF ITS OWN -- every FOR in this file is a
    # NEXT row's apparatus, and a loop that runs is not the same claim as a loop
    # whose TERMINATION was decided correctly. Three forms from the reference's
    # syntax `FOR <var>=<a> TO <b> [STEP <c>]`: the IMPLIED step of 1, an explicit
    # STEP, and a NEGATIVE step -- which is not a third operand but a REVERSED
    # terminating comparison, the one a `>=` written as `<=` gets wrong.
    ("forkw",   'for i=1 to 3',
     'S=0:FOR I=1 TO 3:S=S+I:NEXT:PRINT"[";S;"]"',            "stored",
     "FORM:ascending 6 = 1+2+3: every iteration ran and the loop STOPPED at 3"),
    ("forkw_b", 'for i=1 to 9 step 4',
     'S=0:FOR I=1 TO 9 STEP 4:S=S+I:NEXT:PRINT"[";S;"]"',     "stored",
     "FORM:step 15 = 1+5+9: the INCREMENT is the operand, not 1, and the last "
     "iteration is the one at 9 -- a STEP that was parsed and dropped reads 45"),
    ("forkw_c", 'for i=3 to 1 step -1',
     'S=0:FOR I=3 TO 1 STEP -1:S=S*10+I:NEXT:PRINT"[";S;"]"', "stored",
     "FORM:negative-step 321: the comparison REVERSES with the sign of the step. "
     "Run with the ascending test the body executes ONCE and reads 3"),
    ("nextkw",  'next i',             'FOR I=1 TO 2:NEXT:PRINT"[";I;"]"',     "direct", "FORM:bare D-KWDRAIN"),
    # D-KWBATCH7: NEXT has three forms and only the BARE one had a row.
    # `ex_next` parks 0 for a bare NEXT ("match the top frame") and `nx_comma`
    # parks 1 (basic/program.asm), so the named and comma-list forms take a
    # DIFFERENT path through the frame search.
    ("nextkw_b", 'next i',
     'FOR I=1 TO 2:NEXT I:PRINT"[";I;"]"',           "direct",
     "FORM:named the NAMED form, which must MATCH the frame rather than take the "
     "top one."),
    ("nextkw_c", 'next j,i',
     'FOR I=1 TO 2:FOR J=1 TO 2:NEXT J,I:PRINT"[";I;J;"]"',  "stored",
     "FORM:comma-list one NEXT closing TWO frames, innermost first. `[ 3  3 ]` -- "
     "both loops ran to completion, where a comma list that closed only the first "
     "leaves the outer loop open and I at 1."),
    ("clearkw", 'clear 100',          'CLEAR 100:PRINT"[5]"',                 "direct",
     "D-KWDRAIN: FORM:string-space"),
    # 🌾 D-KWBREADTH batch 5: `clearkw` prints a CONSTANT MARKER, so it scores that
    # the word RAN and nothing about what it DID. CLEAR's defining effect is that
    # it resets variables; `A=A+1` after it reads 1 only if A really went to 0.
    ("clear_b", 'clear',              'A=5:CLEAR:A=A+1:PRINT"[";A;"]"',        "direct",
     "D-KWDRAIN: FORM:bare CLEAR's EFFECT, not its existence -- `[ 1 ]` proves A was reset "
     "to 0; a CLEAR that did nothing leaves 6"),
    # 🎚️ D-KWTIER1: CLEAR's THIRD form, `CLEAR n,himem`, sets the top of memory
    # BASIC may use (`HIMEM`, $FC4A, declared in basic/sysvars.inc). MEASURED in
    # scratchpad/clearhimem_probe.py on all three machines BEFORE this row existed,
    # because it carries two hazards at once:
    #   * it lowers a GLOBAL ceiling, so every row after it would run with less
    #     memory unless the original is put back (the `AUTO` hazard, once 21 rows);
    #   * `CLEAR` WIPES VARIABLES, so the original cannot be held in one (the
    #     `MAXFILES` trap, where the restore destroyed the value it protected).
    # 🎯 SO THE ORIGINAL IS PARKED IN RAM at $E003/$E004 -- ABOVE the lowered
    # ceiling, where BASIC will not touch it ($E001 is runkw's, $E002
    # deleterange_probe's) -- and the restore runs AFTER the readout.
    # 🔬 AND THE READING IS THE **SET** VALUE, NOT THE RESTING ONE: at rest HIMEM is
    # 62336 on the VG-8020 and here but 56951 on the CF-3300 (its disk ROM steals
    # RAM), so a row reading the resting value would DIVERGE for a reason that is
    # not a defect. 53248 (=$D000) is what all three read once it is SET.
    # ⚠️ `CLEAR 100,B` rather than the 39-char expression: a single statement over
    # 34 chars fits NEITHER mode, and the split form was measured to still see B --
    # the argument is evaluated before the clear takes effect.
    ("clear_c",  'clear 100,&hd000',
     'POKE&HE003,PEEK(&HFC4A):POKE&HE004,PEEK(&HFC4B):CLEAR 100,&HD000:A=PEEK(&HFC4A)+256*PEEK(&HFC4B):PRINT"[";A;"]":B=PEEK(&HE003)+256*PEEK(&HE004):CLEAR 100,B',
     "stored",
     "D-KWDRAIN: FORM:himem the HIMEM form -- 53248, the ceiling it SET, measured "
     "on all three machines. The resting value differs between the references and "
     "is deliberately not what this reads."),
    ("dimkw",   'dim a(2)',           'DIM D(2):D(1)=5:PRINT"[";D(1);"]"',    "direct", "FORM:one-dimensional D-KWDRAIN"),
    # 🌾 D-KWBATCH6: the MULTI-dimensional form, where the subscripts have to be
    # combined into one offset. `dimkw` uses a single subscript, which cannot see
    # a stride computed the wrong way round.
    ("dimkw_b", 'dim e(2,3)',
     'DIM E(2,3):E(1,2)=7:PRINT"[";E(1,2);E(2,1);"]"',  "stored",
     "FORM:multi-dimensional `[ 7  0 ]` -- the cell written and the cell with the "
     "SUBSCRIPTS SWAPPED, which a row-major/column-major mix-up would light up "
     "instead."),

    # ------------------------------------------------ D-KWDRAIN batch 3 (2026-09-12)
    # The raw-I/O and sound words. Every exec here is chosen to leave the SCREEN
    # ALONE: this sweep anchors its capture on the echoed command, and the `locate`
    # row above is the standing proof that a feature which moves or clears the
    # display destroys the probe's own anchor. So no CLS, no SCREEN, no COLOR and no
    # WIDTH in this batch -- those need their own handling, not a hopeful row.
    # ⚠️ THE WRITES ARE DELIBERATELY AIMED AT HARMLESS TARGETS: VRAM 0 is the glyph
    # for character 0, `OUT &HA0` selects a PSG register without writing one,
    # `SOUND 7,255` is the mixer with every channel OFF, `WAIT &HA9,0` masks to zero
    # so the condition is true immediately and cannot hang, and the POKE goes to
    # -8192 ($E000), inside zerobas's own RAM rather than the work area.
    # 🎯 EACH ONE READS BACK WHAT IT WROTE where it can (VPOKE/VPEEK, POKE/PEEK), so
    # a stub that silently accepts the statement still fails the row.
    # 🔴 D-PSGLATCH (2026-09-24): THE READ IS SYNCED TO THE INTERRUPT. In a
    # batch the VG-8020 read R0 = 191 ($BF, the idle value of R14, the joystick
    # port) against the 123 just written -- and 123 on BOTH run alone. The
    # reference's interrupt service SELECTS R14 to scan the joystick, so one
    # landing between `OUT&HA0,0` and `INP(&HA2)` reads the wrong register;
    # zerobas's leaves the latch alone. Moving this row ahead of the BEEP rows
    # was tried first, on a wrong diagnosis, and changed nothing -- the row
    # stays there harmlessly. Now line 20 waits for TIME to tick and line 30
    # selects and reads inside the next 20 ms; the REM pads line 20 so the OUT
    # cannot be packed onto the IF's line, where a false IF would skip it.
    ("sound_b", 'sound 0,123',
     'SOUND 0,123:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:PRINT"[";INP(&HA2);"]"', "stored",
     "FORM:register-value D-KWDRAIN: SOUND's EFFECT, not its existence -- the byte "
     "is read back out of the PSG. A SOUND that parsed and wrote nothing reads "
     "something else."),
    ("beep",    'beep',               'BEEP:PRINT"[6]"',                      "direct",
     "FORM:no-argument D-KWDRAIN"),
    # 🌾 D-KWBREADTH batch 7: `beep` prints a CONSTANT MARKER, and BEEP's effect
    # turns out to be observable through the PSG after all (scratchpad/
    # beepobs_probe.py, all three machines): the MIXER at rest reads 184, a
    # `SOUND 7,255` leaves 191 ($BF, the write masked), and a BEEP after it puts
    # the mixer back to 184. So 184-here-vs-191-there is BEEP's own doing.
    # 🔴 THE FIRST RUN OF THAT PROBE COULD NOT SEE IT, because its control read
    # register 8 while the change was in register 7 -- A CONTROL AIMED AT THE WRONG
    # CELL EXCLUDES NOTHING, and 184 would have been read as "nothing happened".
    # ⚠️ And the row leaves the machine AS IT FOUND IT: 184 IS the at-rest value.
    ("beep_b",  'beep',
     'SOUND 7,255:BEEP:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,7:PRINT"[";INP(&HA2);"]"',                     "stored",
     "WEAK: " "D-KWBATCH5 DEMOTED THIS ROW: IT READS A TRANSIENT AND THE TWO "
     "MACHINES DIFFER IN SPEED. The mixer is restored when the beep FINISHES, so "
     "184 (sounding) vs 191 (finished) is a race between the beep and the OUT/INP "
     "two statements later. Measured 2026-09-14: ALONE both machines read 184; in "
     "the full sweep the reference reads 191 and zerobas 184, deterministically "
     "over two runs -- zerobas is 2.5-3.8x slower (the open on-par-speed item), so it is "
     "still sounding when the reference has stopped. The row was SUPPORTED for as "
     "long as batching happened to put the same neighbours before it. "
     "🎯 `beep_c` below reads a register BEEP does NOT put back, which has no such "
     "race. THE ORIGINAL NOTE'S CLAIM IS STILL TRUE, it just is not SCOREABLE."),
    ("beep_c",  'beep',
     'SOUND 0,0:BEEP:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:PRINT"[";INP(&HA2);"]"',                     "stored",
     "FORM:no-argument BEEP's effect on a register it does not have to put back "
     "-- channel A's tone-period low byte, zeroed first."),
    ("sound",   'sound 7,255',        'SOUND 7,255:PRINT"[7]"',               "direct",
     "FORM:register-value D-KWDRAIN"),
    # 🌾 D-KWBREADTH batch 6: `sound` writes PSG register 7 and prints a CONSTANT
    # MARKER, so it scores that the word ran and nothing about what landed. The PSG
    # HAS a readback path -- `OUT &HA0,<reg>` selects, `INP(&HA2)` reads -- so the
    # effect is observable after all. Register 0 (channel A fine tune) is used
    # rather than 7 because it is a plain 8-bit cell and because the MIXER is left
    # exactly as it was: nothing is made audible by this row.

    # ---------------------------------------------------------- D-KWPLAY: `PLAY`
    # 🎯 PLAY WAS 0 OF ITS FORMS AND THE REASON WAS THE INSTRUMENT. `make
    # play-acceptance` observes music with `PLAY(n)`, which answers only WHICH
    # VOICE is sounding -- so it covers `multi-voice` and NOTHING else: pitch,
    # volume, envelope and duration are all invisible to it. These rows read the
    # PSG BACK instead, exactly as `sound_b` above does (`OUT&HA0,<reg>` selects,
    # `INP(&HA2)` reads), which works LIVE while the drain is sounding the note.
    # 🔴 THREE DEFECTS FELL OUT OF DESIGNING THEM, and two were fixed in the same
    # slice (2026-09-15, scratchpad/playpsg_probe.py, playmml_probe.py,
    # playnote_probe.py -- each measured on the VG-8020 AND the CF-3300):
    #   * `N n` was A SEMITONE FLAT. The reference indexes its period table AT n;
    #     the tenant did `dec a` first. Every N from 1 to 96 was wrong, and the
    #     host test agreed with it because both came from the same generator.
    #   * `>` and `<` WERE IMPLEMENTED HERE AND ARE NOT MSX1 MML. Both references
    #     answer Illegal function call to all three spellings tried. Removed --
    #     and tools/kwforms.py's PLAY bar went from ELEVEN forms to TEN with them.
    #   * `X<var>;` IS MSX1 MML AND IS NOT IMPLEMENTED HERE. Both references sound
    #     `A$="O7L1C":PLAY"XA$;"`; this tree raises ERR 5. THE ONE REMAINING GAP,
    #     so `substring-exec` has no row and PLAY stops at 9 of 10.
    # ⚠️ EVERY ROW SETS ITS OWN `O`/`L`/`T`/`V` INSIDE ITS OWN MML STRING. The
    # VCB state PERSISTS ACROSS `PLAY` STATEMENTS (tests/test_play_parse.py "state
    # persists"), which is DRAW's ANGLE/SCALE hazard wearing a different hat; a row
    # that relied on the defaults would read whatever its neighbour left behind.
    # ⚠️ `AND 15` IS NOT COSMETIC. The VG-8020 reads R8 back as $80|value and R13
    # as $D0|value -- STABLE, not noise (three reads in one run gave three equal
    # answers), but different from this machine's bare value. The low nibble is the
    # register; the high bits are the two emulated PSGs disagreeing, not BASIC.
    # 🔴 THE TWO DURATION ROWS GO LAST, AND THAT IS THE `save_b` RULE AGAIN: they
    # END WITH MUSIC STILL PLAYING (50 and 93 frames queued against a 40-frame
    # wait), so anything after them that read the PSG would read their leftovers.
    ("playkw",   'play"c"',
     'PLAY"O4L1T120V8C":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3i";A;"]"',
     "stored",
     "FORM:notes 172 -- the LOW BYTE of channel A's tone period while C sounds "
     "(the full period is 428, the VG-8020-measured C4). A PLAY that queued "
     "nothing leaves the register GICINI set it to"),
    ("playkw_b", 'play"n40"',
     'PLAY"L1T120V8N40":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3j";A;"]"',
     "stored",
     "FORM:note-number 83, where the letter form reads 172: `N40` names a note by "
     "NUMBER and lands a fourth above C4. 🔴 THIS ROW READ 104 UNTIL 2026-09-15 -- "
     "one semitone flat, for every n in 1..96"),
    ("playkw_c", 'play"r"',
     'PLAY"O4L1T120V8C","O4L1T120V8R":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,8:A=INP(&HA2)AND15:OUT&HA0,9:B=INP(&HA2)AND15:PRINT"[3k";A;B;"]"',
     "stored",
     "FORM:rest `8 0` -- voice 1 sounds a note at the default volume and voice 2 "
     "RESTS, so the two channel amplitudes differ. 🎯 THE 8 IS THIS ROW'S OWN "
     "CONTROL: give voice 2 a NOTE instead and it reads `8 8`, so the 0 is the "
     "rest and not an absence"),
    ("playkw_d", 'play"o7c"',
     'PLAY"O7L1T120V8C":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3l";A;"]"',
     "stored",
     "FORM:octave 53 against the same note's 172 three octaves down -- `O n` moves "
     "the WHOLE note table, and the period halves per octave"),
    # 🌾 PLAY X (spec-basic-audio-play §7.12, Joost 2026-09-24 "Tenant walks the
    # chain"): the tenth FORM. The string is reached THROUGH the variable chain,
    # and A%/B!/C#/D$ are defined FIRST so the tenant's walk must stride over an
    # int, a single, a double and a string (6 B) before it finds E$ -- the row IS
    # the gate that its walk agrees with scv_find's layout. Without X this reads
    # ERR 5 and no tone; `PLAY"XA$"` (no `;`) would agree for the WRONG reason.
    ("playkw_x", 'play"xe$;"',
     'A%=1:B!=2:C#=3:D$="Q":E$="O7L1T120V8C":PLAY"XE$;":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3x";A;"]"',
     "stored",
     "FORM:substring-exec 53 -- O7 C reached through `X E$;`, after the chain walk "
     "strides over A% B! C# D$; ERR 5 and no reading without X"),
    ("playkw_e", 'play"v3c"',
     'PLAY"O4L1T120V3C":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,8:A=INP(&HA2)AND15:PRINT"[3o";A;"]"',
     "stored",
     "FORM:volume 3 -- PSG R8 is channel A's amplitude and the DEFAULT is 8, so a "
     "`V` that parsed and did nothing reads 8 here"),
    ("playkw_f", 'play"s10m2000c"',
     'PLAY"O4L1T120S10M2000C":FOR I=1 TO 200:NEXT:T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,13:A=INP(&HA2)AND15:OUT&HA0,11:B=INP(&HA2):OUT&HA0,12:C=INP(&HA2):PRINT"[3p";A;B;C;"]"',
     "stored",
     "FORM:envelope `10 208 7` -- R13 is the envelope SHAPE (`S10`) and R11/R12 "
     "the 16-bit envelope PERIOD, 7*256+208 = 2000 (`M2000`). Three cells, two "
     "commands, and no default produces any of them"),
    # 🐌 D-FORFLOAT (2026-09-27): THIS ROW'S DELAY LOOP IS AN `%` LOOP, AND THE
    # REASON IS THE CAPTURE WINDOW, NOT THE SUBJECT. A default-type FOR became
    # BCD arithmetic (faithful; `nextkw` 1.64x -> 2.37x the VG-8020, D-FORFAST),
    # and the 200/400-pass delay then outran the batch window on zerobas only:
    # vdp_d / timetick printed NOTHING and playkw_g's note had FINISHED. An `%`
    # loop runs the int16 path on both machines; the loop was always a delay.
    ("playkw_g", 'play"","","c"',
     'PLAY"","","O4L2T120V8C":FOR I%=1 TO 200:NEXT:A=PLAY(1):B=PLAY(2):C=PLAY(3):PRINT"[3q";A;B;C;"]"',
     "stored",
     "FORM:multi-voice `0 0 -1` -- the THIRD string sounds and the first two are "
     "the faithful empty-voice skip. An implementation with one voice, or one that "
     "took the last string as the first, cannot read this"),
    ("playkw_h", 'play"l64c"',
     'A=0:B=0:PLAY"O4T120V8L64C":T=TIME:W$="WWWWWWWWWWWW":IF TIME-T<40 THEN 30:U$="UUUUUUUUUUUUUU":A=PLAY(0):PLAY"O4T120V8L2C":T=TIME:V$="VVVVVVVVVVVV":IF TIME-T<40 THEN 70:X$="XXXXXXXXXXXXXX":B=PLAY(0):PRINT"[3m";A;B;"]"',
     "stored",
     "FORM:default-length `0 -1` -- the SAME note at `L64` has finished after 40 "
     "frames and at `L2` has not. ⚠️ THE WAIT IS FRAMES VIA `TIME`, NOT "
     "ITERATIONS: `L64` is 1 frame and `L2` is 50, and a `FOR` loop counts "
     "INTERPRETER SPEED -- the reference is ~3x faster, and a 200-iteration wait "
     "sat on the WRONG side of `L64` there and the right side here"),
    ("playkw_i", 'play"t32c"',
     'A=0:B=0:PLAY"O4L4V8T255C":T=TIME:W$="WWWWWWWWWWWW":IF TIME-T<40 THEN 30:U$="UUUUUUUUUUUUUU":A=PLAY(0):PLAY"O4L4V8T32C":T=TIME:V$="VVVVVVVVVVVV":IF TIME-T<40 THEN 70:X$="XXXXXXXXXXXXXX":B=PLAY(0):PRINT"[3n";A;B;"]"',
     "stored",
     "FORM:tempo `0 -1` with the LENGTH held fixed at `L4`, so only `T` explains "
     "it: 11 frames at `T255` against 93 at `T32`, either side of the same 40-frame "
     "wait"),
    ("vpeek",   'a=vpeek(0)',         'VPOKE 0,7:PRINT"[";VPEEK(0);"]"',      "direct",
     "FORM:address-read D-KWDRAIN"),
    ("vpoke",   'vpoke 0,1',          'VPOKE 0,9:PRINT"[";VPEEK(0);"]"',      "direct",
     "FORM:address-value D-KWDRAIN"),
    ("vdpkw",   'a=vdp(1)',           'PRINT"[";VDP(1)>0;"]"',                "direct",
     "FORM:read D-KWDRAIN"),
    # 🌾 D-KWBREADTH batch 8: a BOOLEAN reading scores only that a value falls in a
    # half-plane, never the VALUE. `VDP(1)>0` is -1 for anything non-zero, so every
    # wrong-but-non-zero register read passes it -- and the note beside the row
    # already says the number is 240 against a stub's 0, so the value was known and
    # simply not scored.
    ("vdp_b",   'a=vdp(1)',           'PRINT"[";VDP(1);"]"',                  "direct",
     "FORM:read D-KWDRAIN: the VDP register's VALUE, not its non-zero-ness -- 240. "
     "The `vdpkw` row's `>0` passes on any wrong non-zero read."),
    # 🌾 D-KWBATCH2: `VDP(n)` IS ALSO AN ASSIGNMENT TARGET, and every row above
    # reads. `ex_vdp_assign` (basic/field.asm `stmt_table`) is a SEPARATE handler from the
    # `$C8` selector in expr.asm, so the read rows cannot speak for it at all.
    # 🔴 WHAT THIS ROW CAN AND CANNOT PROVE, SAID PLAINLY: MSX VDP registers are
    # WRITE-ONLY at the chip, so no reader anywhere can see what the chip got.
    # `VDP(n)` reads the RGnSAV mirror. The row therefore scores the ASSIGNMENT
    # PATH -- parse, evaluate, store the value written -- and it uses TWO DIFFERENT
    # values so a handler that stored a constant, or ignored the assignment and
    # left the old value, fails on the second reading.
    ("vdp_c",   'vdp(7)=5',
     'VDP(7)=5:A=VDP(7):VDP(7)=4:B=VDP(7):PRINT"[0d";A;B;"]"',  "stored",
     "NOECHO:[0d FORM:write the ASSIGNMENT form `VDP(n)=v`, which has its own "
     "handler (ex_vdp_assign) and which no read row reaches. `[0d 5  4 ]` -- two "
     "different values, so a stored constant or an ignored assignment is visible. "
     "Register 7 is the backdrop colour, which does not disturb the text plane."),
    # 🌾 D-KWBATCH3, AND IT RETRACTS THE LIMIT THE ROW ABOVE STATES (Joost,
    # 2026-09-14: *"if you choose a clever write, you can see the effects in the
    # visual appearance of the screen"*). He is right that the effect is reachable;
    # it is not reachable through THIS capture, which scrapes VRAM $0000 directly
    # and therefore sees the NAME TABLE rather than the display -- a blanked
    # screen, a changed backdrop and even a moved name-table base all read the same
    # to it. So the row takes the same idea one step further and finds an effect a
    # PROGRAM can measure.
    # 🔴 VDP REGISTER 1 BIT 5 IS THE FRAME-INTERRUPT ENABLE. Clear it and the
    # 50/60 Hz interrupt stops, so JIFFY stops and TIME FREEZES. Nothing but the
    # real chip can produce that: a handler that stored the value in the RGnSAV
    # mirror and never reached the port leaves the interrupt running and TIME
    # advancing. This is the CHIP-side witness `vdp_c` cannot be.
    # ⚠️ SAVE AND RESTORE THE REAL VALUE (`V AND 223`, then `VDP(1)=V`) rather than
    # hardcoding $F0.
    # 🔴 AND **ONE** LOOP, NOT TWO -- THE GUARD I FIRST BUILT INTO THIS ROW TURNED
    # IT INTO A SPEED MEASUREMENT. A delay loop too short to tick would read A=0
    # for a reason that has nothing to do with the VDP, so the first cut re-ran the
    # same loop with the interrupt back on and required that TIME advanced. That
    # doubled the run, and zerobas is 2.5-3.8x slower than the reference (the open
    # on-par-speed item), so the pair outran the capture window: the reference answered
    # `[0l 0 -1 ]` and zerobas printed NOTHING AT ALL, and the row reported
    # INTERPRETER SPEED as a VDP divergence. Measured apart in
    # scratchpad/vdpie_probe.py, where the single-loop shape reads `[1 0 ]` on BOTH
    # machines -- the write does reach the chip on both.
    # 🎯 THE GUARD COMES FROM ANOTHER ROW INSTEAD: `timetick` runs the SAME 400
    # iterations with the interrupt ON and requires `TIME>T`, so "the loop is long
    # enough to tick" is established there and does not have to be paid for here.
    # 🐌 D-FORFLOAT (2026-09-27): THIS ROW'S DELAY LOOP IS AN `%` LOOP, AND THE
    # REASON IS THE CAPTURE WINDOW, NOT THE SUBJECT. A default-type FOR became
    # BCD arithmetic (faithful; `nextkw` 1.64x -> 2.37x the VG-8020, D-FORFAST),
    # and the 200/400-pass delay then outran the batch window on zerobas only:
    # vdp_d / timetick printed NOTHING and playkw_g's note had FINISHED. An `%`
    # loop runs the int16 path on both machines; the loop was always a delay.
    ("vdp_d",   'vdp(1)=208',
     'V=VDP(1):VDP(1)=V AND 223:T=TIME:FOR I%=1 TO 400:NEXT:A=TIME-T:VDP(1)=V:PRINT"[0l";A;"]"',
     "stored",
     "NOECHO:[0l FORM:write the write reaching the CHIP, not the mirror: clearing "
     "VDP register 1 bit 5 stops the frame interrupt, so JIFFY stops and TIME "
     "FREEZES. `[0l 0 ]` -- a handler that stored the value in the RGnSAV mirror "
     "and never reached the port leaves the interrupt running and TIME advancing. "
     "`timetick` is what proves 400 iterations DO tick when the interrupt is on."),
    # 🔴 `>0`, NOT `>=0`, AND THAT IS A FIX TO MY OWN ROW. The first cut asked
    # `INP(&HA8)>=0`, which an ABSENT INP passes too: the word would parse as an
    # undefined array, `INP(&HA8)` would be element 0, and `0>=0` is TRUE.
    # Measured (scratchpad/kwdrain_boolcheck.py): INP(&HA8) reads 240, the stub
    # shape ZZQ(0)>=0 reads -1 -- identical to the real answer. `>0` separates
    # them, because the stub gives 0. The VALUE itself cannot be asserted: &HA8
    # is the primary slot register and its content is a machine-layout fact, so
    # zerobas and the VG-8020 may legitimately differ. `vdpkw` was checked the
    # same way and is sound as written: VDP(1) reads 240 against the stub's 0.
    ("inpkw",   'a=inp(168)',         'PRINT"[";INP(&HA8)>0 ;"]"',            "direct",
     "FORM:port-read D-KWDRAIN"),
    # 🌾 D-KWBATCH3: THE ROW ABOVE IS A BOOLEAN AND CANNOT SEE THE VALUE -- the
    # fourth screening axis, and INP had nothing else. `INP(&HA8)>0` passes on any
    # wrong non-zero read, exactly the way `vdpkw`'s `>0` did before `vdp_b`.
    # This drives a KNOWN byte out to the PSG and reads that byte back, so the
    # reading is the value and not its non-zero-ness.
    ("inp_b",   'a=inp(&ha2)',
     'T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:OUT&HA1,66:OUT&HA0,0:PRINT"[";INP(&HA2);"]"',                 "stored",
     "FORM:port-read the VALUE, not its non-zero-ness -- 66, the byte just written "
     "to PSG register 0. `out_b` drives the same path but its SUBJECT is OUT; this "
     "row's crunch body is `a=inp(&ha2)`, so the reading is scored for INP."),
    ("outkw",   'out 160,7',          'OUT &HA0,7:PRINT"[8]"',                "direct",
     "FORM:port-value D-KWDRAIN"),
    # 🌾 D-KWBREADTH batch 6: the row above writes the PSG ADDRESS latch and scores
    # a marker; this one drives the whole OUT -> INP round trip through the DATA
    # port, so the byte it wrote is the byte that is read.
    ("out_b",   'out 161,77',
     'T9=TIME:FOR J9=1 TO 2:J9=1-(TIME<>T9):NEXT:OUT&HA0,0:OUT&HA1,77:OUT&HA0,0:PRINT"[";INP(&HA2);"]"',                 "stored",
     "FORM:port-value D-KWDRAIN: the value OUT actually DELIVERED, via the PSG's "
     "own readback. The `outkw` row writes only the address latch and never reads "
     "it back."),
    # 🔴 `WAIT` HAS NO ROW HERE, AND THE FIRST ATTEMPT IS WHY. `WAIT port,mask
    # [,xor]` blocks until ((INP(port) XOR xor) AND mask) <> 0, so a mask of 0 can
    # NEVER be satisfied: the row `WAIT &HA9,0:PRINT"[9]"` -- written believing
    # mask 0 meant "already true" -- blocks for ever BY DEFINITION, and zerobas
    # returning no output was it behaving CORRECTLY. Attributing WAIT needs a port
    # whose condition is satisfiable without blocking, and the obvious candidate
    # (the VDP status port, whose bit 7 sets every frame) is read-to-clear and
    # would disturb the BIOS interrupt handler. Left unattributed on purpose --
    # "no known gap" is the honest state for it until a safe row exists.
    # 🏗️ D-CURLIN (Joost, 2026-09-24): zerobas now maintains the published
    # CURLIN ($F41C) -- the current line NUMBER, $FFFF in direct mode -- which it
    # never wrote before (its run loop keeps a POINTER, CURLINE $E038). Read from
    # a stored line 10 it must say 10 on both machines. (Before the change
    # nothing in zerobas wrote the cell -- docs/sysvar-msx1-coverage.md lists
    # CURLIN among the cold-boot cells zerobas left uninitialised; what the OLD
    # ROM read in a running program was not measured.) Measured on the new ROM
    # first: 10 / 300 after a GOTO / 65535 direct, on both machines.
    ("peek_curlin", 'a=peek(&hf41c)',
     'A=PEEK(&HF41C)+256*PEEK(&HF41D):PRINT"[6c";A;"]"', "stored",
     "the published current-line cell, read by the line it names: `[6c 10 ]`."),
    ("pokekw",  'poke 0,1',           'POKE-8192,7:PRINT"[";PEEK(-8192);"]"', "stored",
     "FORM:address-value D-KWDRAIN"),

    # ---------------------------------------------- D-KWDRAIN step 4a (2026-09-12)
    # 🔴 A CORRECTION TO WHAT BATCH 3 FILED. I wrote that the display verbs "cannot
    # take a kwsweep row at all" because they destroy the echo this sweep anchors
    # on. That was the ANCHOR's limit, not the words': `marker_tail` above captures
    # from a unique per-row marker instead, which is what the arrays and deffn
    # suites have always done with `CLS:PRINT"[";...`. So the words come back in
    # reach, and the claim is retracted where it was made.
    # ⏱ `WIDTH 36` FIRST (D-KWT5FORM, 2026-09-24): the row's WIDTH 37 must be a
    # CHANGE on both machines, or kwtime times a re-init on one side and a no-op
    # on the other (zerobas boots at 39, the VG-8020 at 37 -- D-BOOTWIDTH). The
    # reading is unchanged: LINLEN is 37 after it either way. STORED now: the
    # two statements put the line over the 38-column direct-mode limit.
    ("widthkw", 'width 37',    'WIDTH 36:WIDTH 37:PRINT"[W";PEEK(-3152);"]"',  "stored",
     "NOECHO:[W FORM:text-width TIMED:2 WIDTH reformats the screen and takes the echo with it; the row reads LINLEN ($F3B0 = -3152) back, so a WIDTH that parses and does nothing still fails. absent => syntax error => no marker at all."),
    # 🌾 D-KWBATCH1: WIDTH'S SECOND FORM IS A DIFFERENT CELL, NOT A DIFFERENT
    # NUMBER. MSX keeps the text width PER MODE -- LINL40 ($F3AE) for SCREEN 0 and
    # LINL32 ($F3AF) for SCREEN 1 (both DECLARED in basic/sysvars.inc) -- and
    # `WIDTH` writes whichever belongs to the CURRENT mode. A WIDTH that always
    # wrote LINL40 passes `widthkw` and fails here, which is the whole point of
    # counting this as a second form rather than a second sample of the first.
    # 🎯 BOTH CELLS ARE SET BY THE ROW ITSELF (`WIDTH 37` first), so the reading
    # cannot depend on a boot default -- the VG-8020 and this repack do not agree
    # about which mode they start in, and a row that read an untouched LINL40
    # would be measuring the BOOT and reporting it as WIDTH.
    ("widthkw_b", 'width 29',
     'WIDTH 37:SCREEN1:WIDTH 29:A=PEEK(&HF3AF):B=PEEK(&HF3AE):SCREEN0:PRINT"[0a";A;B;"]"',
     "stored",
     "NOECHO:[0a FORM:mode1-width TIMED:2 the SCREEN 1 width, which lives in LINL32 "
     "($F3AF) and not in the LINL40 ($F3AE) cell `widthkw` reads. `[0a 29  37 ]`: "
     "the cell WIDTH must change AND the one it must leave alone, so a handler "
     "that wrote the wrong cell, or both, is visible either way."),
    # 🔴 D-WIDTHKEEP (2026-09-24): A WIDTH TO THE WIDTH ALREADY IN FORCE DOES
    # NOTHING ON THE REFERENCE -- and zerobas re-initialised the screen. Found by
    # T5's keyword-alone timing (`WIDTH 37` cost 32.0 ms here, 0.71 ms on the
    # VG-8020), then measured as BEHAVIOUR: after `PRINT"KKKK":WIDTH 37` the
    # VG-8020 still holds the four K's and the cursor on row 1 (SCREEN 0 and 1
    # alike), zerobas held none and homed the cursor. `widthkw` could never see
    # it: it reads LINLEN, which both sides set to 37 either way -- a row that
    # agreed for the wrong reason. The rule compares against LINLEN, not the
    # per-mode cell: with LINLEN poked to 30 the reference DOES re-init, with only
    # LINL40 poked it does not, and leaves LINL40 at 30 -- it does nothing at all.
    # `WIDTH 37` FIRST so the row never depends on the width a neighbour left.
    ("widthkw_c", 'width 37',
     'WIDTH 37:CLS:PRINT"KKKK":WIDTH 37:B=CSRLIN:C=0:FOR I=0 TO 119:C=C-(VPEEK(I)=75):NEXT:PRINT"[4w";C;B;"]"',
     "stored",
     "NOECHO:[4w FORM:same-width TIMED:2 a WIDTH to the width already in force keeps the "
     "screen and the cursor: `[4w 4  1 ]` = the four K's still in VRAM and the "
     "cursor still on row 1. A handler that re-initialises the screen reads "
     "`[4w 0  0 ]`."),
    # 🔴 `KEY` HAS NO ROW, AND THE ATTEMPT THAT PASSED IS WHY. A `keykw` row
    # reading CRTCNT ($F3B1) after `KEY OFF` came back SUPPORTED / match on both
    # machines -- and it was BLIND. Measured directly
    # (scratchpad/kwdrain_keyblind.py): CRTCNT reads 24 with KEY OFF and 24
    # WITHOUT it, on zerobas AND on the VG-8020, so a KEY that parsed and did
    # nothing would have passed the row identically. A green verdict is not
    # evidence that the readback MOVES [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
    # The honest readback is the function-key buffer, but FNKSTR is not declared
    # in basic/sysvars.inc and the standard $F87F would be an unverified
    # constant. KEY stays unattributed until one of those is settled.

    # ---------------------------------------------- D-KWDRAIN step 4c (2026-09-12)
    # The graphics verbs, reachable at last. Two things had to combine: the
    # echo-free capture above (SCREEN 0/2 destroys the echo), and doing the READBACK
    # BEFORE returning to text mode -- a SCREEN 2 screen cannot be read as 40-column
    # text at all, so the row draws, reads POINT into a variable, goes back to
    # SCREEN 0 and only then prints its marker.
    # 🎯 THE READBACK IS MEASURED FIRST, as the standard now requires
    # (scratchpad/kwdrain_gfxcheck.py, both machines agreeing): POINT reads 4 on a
    # blank SCREEN 2, 15 after `PSET ,15`, and 4 again after PRESET. So each row
    # below moves when its own verb stops working, rather than passing on a value
    # that was already there.
    # ⚠️ PSET AND POINT ARE COUPLED and the rows say so: POINT can only read what
    # something drew, so `pointkw` moves if EITHER breaks. It is still worth a row --
    # a POINT that parses as an array reads 0, which neither 4 nor 15 can be.
    # ---------------------------------------------- D-KWDRAIN step 4d (2026-09-12)
    # 🎯 EVERY READBACK BELOW WAS MEASURED BEFORE THE ROW WAS WRITTEN
    # (scratchpad/kwdrain_gfx2.py, both machines agreeing), and the measurement
    # changed two of them:
    #   CIRCLE  rim POINT(60,50) = 15 while the CENTRE reads 4 -- so the row sees a
    #           real circle and not a filled blob.
    #   DRAW    POINT(14,10) = 15 after `C15R5` from (10,10); blank is 4.
    #   BASE    BASE(2) = 2048 and BASE(10) = 6144 -- but 🔴 BASE(0) IS 0, which is
    #           exactly what a stub returns, so the obvious argument would have made
    #           a BLIND row. The row uses BASE(2).
    # 🟢 SPRITE'S NO-OUTPUT WAS DIAGNOSED, NOT GUESSED AT
    # (scratchpad/kwdrain_spritechk.py): `SPRITE$(0)=...` raises ILLEGAL FUNCTION
    # CALL in SCREEN 0 -- sprites need a graphics screen -- which is why the first
    # form printed nothing at all. In SCREEN 2 the round-trip works: ASC reads back
    # 255 and LEN reads 8. The row below therefore writes the pattern to VRAM and
    # reads it back through SPRITE$, so it moves if either half stops working.
    ("circlekw",  'circle(50,50),10', 
     'SCREEN2:CIRCLE(50,50),10,15:A=POINT(60,50):SCREEN0:PRINT"[Q";A;"]"', "stored",
     "NOECHO:[Q FORM:centre-radius rim pixel is 15, centre is 4 -- a filled or "
     "absent circle fails"),
    # 🌾 D-KWBREADTH batch 10: the row above draws a FULL circle; the START/END arc
    # arguments are untouched. This draws only the upper-right quadrant and reads
    # TWO pixels, which is what makes it discriminating: a full circle gives 15 15,
    # a correct arc gives 15 4, and an absent CIRCLE gives 4 4. Reading the OFF-arc
    # pixel alone would have been blank-on-both-sides -- mode 2 -- because a CIRCLE
    # that drew nothing leaves it blank too.
    ("circlekw_b", 'circle(50,50),10,15,0,1.57',
     'SCREEN2:CIRCLE(50,50),10,15,0,1.57:A=POINT(60,50):B=POINT(40,50):SCREEN0:PRINT"[F";A;B;"]"',
     "stored",
     "NOECHO:[F FORM:arc the ARC arguments -- start 0 (rightmost) to end 1.57 rad "
     "(top), so (60,50) is ON the arc and (40,50) is not. 15 4 for an arc, 15 15 if "
     "the start/end are parsed and discarded."),
    # 🌾 D-KWBATCH3: the remaining three of CIRCLE's five forms. Grammar
    # (basic/graphics.asm `gfx_store_colour_checked`): `CIRCLE [STEP](x,y),r[,[c][,[start][,[end][,aspect]]]]`.
    # 🎯 EACH ROW READS A PIXEL IT MUST DRAW **AND** ONE IT MUST NOT, because a
    # single rim reading cannot tell "drawn in the right place" from "drawn at all".
    ("circlekw_c", 'circle step(20,20),10,15',
     'SCREEN2:PSET(30,30),15:CIRCLE STEP(20,20),10,15:A=POINT(60,50):B=POINT(30,20):SCREEN0:PRINT"[0h";A;B;"]"',
     "stored",
     "NOECHO:[0h FORM:step-relative STEP is relative to the LAST POINT, which the "
     "PSET puts at (30,30), so the centre is (50,50) and (60,50) is on the rim. "
     "`[0h 15  4 ]`: an ignored STEP centres on (20,20) instead, which draws "
     "through (30,20) and leaves (60,50) blank -- both readings move."),
    ("circlekw_d", 'circle(50,50),20,15,,,.5',
     'SCREEN2:CIRCLE(50,50),20,15,,,.5:A=POINT(70,50):B=POINT(50,70):SCREEN0:PRINT"[0i";A;B;"]"',
     "stored",
     "NOECHO:[0i FORM:aspect the ASPECT argument halves the VERTICAL radius, so "
     "the x rim stays at (70,50) and (50,70) -- exactly on the rim of the circle "
     "an ignored aspect would draw -- falls outside the ellipse. `[0i 15  4 ]`; a "
     "discarded aspect reads `15  15`. The first reading is what says a shape was "
     "drawn at all, so the second cannot pass by drawing nothing."),
    ("circlekw_e", 'circle(50,50),10',
     'SCREEN2:COLOR 11:CIRCLE(50,50),10:A=POINT(60,50):B=POINT(50,50):SCREEN0:PRINT"[0j";A;B;"]":COLOR 15',
     "stored",
     "NOECHO:[0j FORM:colour-default the OMITTED colour, which must come from "
     "FORCLR -- `COLOR 11` first, so `[0j 11  4 ]` proves the rim took the "
     "foreground colour and not a hardcoded 15. The centre reading keeps a FILLED "
     "circle from passing, the way the `circlekw` row does."),
    ("drawkw",    'draw"c15r5"',      
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15R5":A=POINT(14,10):SCREEN0:PRINT"[D";A;"]"', "stored",
     "NOECHO:[D FORM:movement reads 4 pixels right of the start: blank is 4, drawn is 15"),
    # 🌾 D-KWBREADTH batch 10: the row above drives ONE direction command (`R`). A
    # DRAW that implemented only R -- or that ignored the letter entirely and moved
    # right -- passes it. `D` moves DOWN, so the pixel read is BELOW the start.
    ("drawkw_b",  'draw"c15d5"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15D5":A=POINT(10,14):SCREEN0:PRINT"[E";A;"]"',
     "stored",
     "NOECHO:[E FORM:movement a DIFFERENT direction command -- `D` draws DOWN, so this reads a "
     "pixel below the start where the `R` row reads one to the right. 15 drawn, "
     "4 blank."),
    # 🌾 D-KWDRAW9: the other NINE forms of the command language, every one read
    # back with `POINT` the way the two rows above are. spec-basic-graphics-g6.md
    # §1 is the surface they come from. The background in SCREEN 2 is 4 and the
    # drawn colour 15 unless a row says otherwise, so 4 and 15 are the two answers
    # every reading below is built out of.
    ("drawkw_c", 'draw"m50,50"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15M50,50":A=POINT(30,30):SCREEN0:PRINT"[2y";A;"]"',
     "stored",
     "NOECHO:[2y FORM:move-absolute 15 at (30,30): `M` DRAWS a line to the absolute "
     "point, so the midpoint of (10,10)-(50,50) is set"),
    ("drawkw_d", 'draw"m+20,+0"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15M+20,+0":A=POINT(25,10):SCREEN0:PRINT"[2z";A;"]"',
     "stored",
     "NOECHO:[2z FORM:move-relative 15 at (25,10): the SIGNED operands are a "
     "DISPLACEMENT from (10,10), so the line ends at (30,10). Read as ABSOLUTE it "
     "would go to (20,0) and (25,10) stays 4"),
    ("drawkw_e", 'draw"bm50,50r5"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15BM50,50R5":A=POINT(30,30):B=POINT(52,50):SCREEN0:PRINT"[3a";A;B;"]"',
     "stored",
     "NOECHO:[3a FORM:blank-prefix the move drew NOTHING on the way (30,30) and the "
     "`R5` after it drew at the NEW place (52,50). Reading only the first would be "
     "satisfied by a DRAW that did nothing at all"),
    ("drawkw_f", 'draw"nr5d3"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15NR5D3":A=POINT(12,10):B=POINT(10,12):SCREEN0:PRINT"[3b";A;B;"]"',
     "stored",
     "NOECHO:[3b FORM:no-update-prefix the `R5` drew AND the cursor went back, so "
     "the `D3` after it starts from (10,10) again. Without `N` the D3 would start "
     "at (15,10) and (10,12) stays 4"),
    ("drawkw_g", 'draw"c7r5"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C7R5":A=POINT(14,10):SCREEN0:PRINT"[3c";A;"]"',
     "stored",
     "NOECHO:[3c FORM:colour 7, and the two rows above pass `C15` which IS THE "
     "DEFAULT FOREGROUND -- they say nothing about `C` at all. 7 is neither the "
     "default nor the background"),
    ("drawkw_h", 'draw"s8r2"',
     'SCREEN2:PSET(10,10),15:DRAW"A0C15S8R2":A=POINT(13,10):SCREEN0:PRINT"[3d";A;"]"',
     "stored",
     "NOECHO:[3d FORM:scale `S` is in QUARTERS and the default is 4, so `S8R2` "
     "travels FOUR pixels where the default `R2` travels two and leaves (13,10) "
     "at 4"),
    ("drawkw_i", 'draw"a1r5"',
     'SCREEN2:PSET(10,50),15:DRAW"S4C15A1R5":A=POINT(10,47):B=POINT(13,50):SCREEN0:PRINT"[3e";A;B;"]"',
     "stored",
     "NOECHO:[3e FORM:angle the 90-degree rotation: `R` stops going RIGHT. Both "
     "points are read so the reading says WHICH way it turned rather than only "
     "that it did"),
    # 🟢 `X<var>;` AND `=<var>;` WORK, AND THE FIRST CUT OF THESE TWO ROWS WAS
    # POISONED BY ITS OWN NEIGHBOUR. They read `4` -- the background -- on BOTH
    # machines and were dropped as "a row agreeing on an absence". The isolated
    # probe (scratchpad/drawsubst_probe.py, eight cases with a control) says
    # otherwise: `XA$;` draws, `XAB$;` draws with a two-letter name, `R=L;` draws,
    # `C=A;R5` reads **7** -- the substitution supplying a COLOUR -- and both
    # spellings WITHOUT the `;` raise ERR 5 exactly as
    # spec-basic-graphics-g6.md §147 says.
    # 🔴 THE CAUSE IS A STATE LEAK BETWEEN BATCHED CASES, AND IT IS FAITHFUL MSX:
    # `DRAW`'s ANGLE and SCALE persist across programs. `drawkw_i` sets `A1`, and
    # every later row in the batch then drew ROTATED -- measured directly
    # (scratchpad/drawleak_probe.py: `A1R5`, then a plain `R5` reads 4, then the
    # same `R5` behind an `A0S4` reads 15). **Every DRAW row now opens with `A0S4` (and
    # `C15` unless it is testing the colour)**, which is why the two rows below
    # can exist at all -- and why `drawkw`/`drawkw_b` were only ever right because
    # nothing before them had set an angle.
    ("drawkw_j", 'draw"xa$;"',
     'SCREEN2:A$="R5":PSET(10,10),15:DRAW"A0S4C15XA$;":A=POINT(14,10):SCREEN0:PRINT"[3f";A;"]"',
     "stored",
     "NOECHO:[3f FORM:substring-exec 15: the commands came from a STRING VARIABLE, "
     "which needs a variable lookup from inside the command walk"),
    ("drawkw_k", 'draw"r=a;"',
     'SCREEN2:A=5:PSET(10,10),15:DRAW"A0S4C15R=A;":B=POINT(14,10):SCREEN0:PRINT"[3g";B;"]"',
     "stored",
     "NOECHO:[3g FORM:variable-substitution 15: the OPERAND came from a variable, "
     "the same lookup the `X` form needs and a different call site"),
    # 🔴 THE CRUNCH IS `sprite on`, NOT `sprite$(0)=...`, AND THE FIRST CUT TAUGHT
    # ME WHY. tier_table's WORD regex keeps a trailing `$` (so STR$ and MID$ match),
    # which makes `sprite$(0)="x"` tokenise to SPRITE$ -- and the kwtable keyword is
    # SPRITE. The row reported SUPPORTED and credited NOTHING: four rows went in and
    # the evidence count rose by three. `sprite on` names SPRITE first and is real
    # BASIC besides.
    ("spritekw",  'sprite on',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):A=ASC(SPRITE$(0)):SCREEN0:PRINT"[Z";A;"]"',
     "stored",
     "NOECHO:[Z SUBJECT:SPRITE FORM:pattern-write writes the pattern to VRAM and "
     "reads it back: 255 round-trips, a stub reads 0 and SCREEN 0 raises Illegal "
     "function call"),
    # 🌾 D-KWOSK: `SPRITE`'s OTHER half -- the trap STATE. The rows above write a
    # PATTERN; these three decide whether a collision is DELIVERED, and the only
    # way to see that is the collision trap itself (the machinery D-KWHOLD built
    # for `ON SPRITE GOSUB`). Same measured HIT as those rows: one solid 8x8
    # pattern at (100,100) and (104,100).
    # 🔴 `SPRITE STOP` IS NOT A THIRD BEHAVIOUR -- docs/spec-traps-t4-sprite.md
    # \u00a71.3 `G_stop_latch` measured `SPRITE STOP` \u2261 `SPRITE OFF` with NO LATCH, so
    # the third row is the DISABLE form sampled twice. It is here anyway: a tree
    # that treated STOP as a no-op would leave the trap enabled, and no OFF row
    # could see that.
    ("sprite_on", 'sprite on',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):C=0:ON SPRITE GOSUB 80:SPRITE ON:PUTSPRITE0,(100,100),15,0:PUTSPRITE1,(104,100),15,0:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 60:SCREEN0:PRINT"[2j";C>0;"]":END:W1=55:C=C+1:RETURN',
     "stored",
     "NOECHO:[2j SUBJECT:SPRITE FORM:enable -1: ARMING IS NOT ENABLING, and this is "
     "the half that enables -- the handler runs only because `SPRITE ON` did"),
    ("sprite_off", 'sprite off',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):C=0:ON SPRITE GOSUB 80:SPRITE OFF:PUTSPRITE0,(100,100),15,0:PUTSPRITE1,(104,100),15,0:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<30 THEN 60:SCREEN0:PRINT"[2k";C;"]":END:W1=55:C=C+1:RETURN',
     "stored",
     "NOECHO:[2k SUBJECT:SPRITE FORM:disable 0 fires in 30 frames with the handler "
     "ARMED and the sprites COLLIDING -- the state byte is what stops it. "
     "\U0001f534 30 FRAMES AND NOT 120: the first cut waited 2.4 s and came back "
     "`?nomarker` ON BOTH MACHINES -- the program was STILL WAITING when the "
     "capture was taken. A trap that fires once per COLLIDING FRAME needs no long "
     "window; the ENABLE row exits early and so never showed it."),
    ("sprite_stop", 'sprite stop',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):C=0:ON SPRITE GOSUB 80:SPRITE STOP:PUTSPRITE0,(100,100),15,0:PUTSPRITE1,(104,100),15,0:T=TIME:V$="VVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<30 THEN 60:SCREEN0:PRINT"[2l";C;"]":END:W1=55:C=C+1:RETURN',
     "stored",
     "NOECHO:[2l SUBJECT:SPRITE FORM:disable the DISABLE form sampled a second way: "
     "`SPRITE STOP` reads 0 too, because it is `SPRITE OFF` and does not latch "
     "(docs/spec-traps-t4-sprite.md \u00a71.3 `G_stop_latch`). Same 30-frame window as "
     "the row above, for the same reason."),
    # 🌾 D-KWBREADTH batch 19 — AXIS (g): measured across the file, EVERY `SPRITE$`
    # and `PUT SPRITE` uses SPRITE 0, so the pattern-table INDEX is a constant in
    # all of them and an implementation that ignored it entirely would pass.
    # 🎯 THE WRITE ORDER IS THE DISCRIMINATOR: sprite 3 is written FIRST and sprite
    # 0 SECOND, then 3 is read back. Indexed correctly that returns 3's own byte;
    # if the index is discarded both writes land in the same place and the read
    # returns 0's. Writing 0 first would have made both answers identical.
    ("spritekw_b", 'sprite$(3)=string$(8,222)',
     'SCREEN2:SPRITE$(3)=STRING$(8,222):SPRITE$(0)=STRING$(8,111):A=ASC(SPRITE$(3)):SCREEN0:PRINT"[Y";A;"]"',
     "stored",
     "NOECHO:[Y the pattern-table INDEX, where every other sprite row uses 0: 222, "
     "sprite 3's OWN byte, MEASURED on both machines before this sentence was "
     "written. An index that were discarded would read 111, the byte sprite 0 was "
     "given afterwards."),
    ("basekw",    'a=base(2)',         'PRINT"[";BASE(2);"]"',               "direct", "FORM:read D-KWDRAIN"),
    # D-KWBATCH7: `BASE(n)` is an assignment TARGET too -- `ex_base_assign`
    # (basic/field.asm `stmt_table`) is a separate handler from the read selector, exactly
    # like VDP(n). Every existing row reads.
    # WARNING: index 5, not 2. BASE(2) is the SCREEN 0 name table and writing it
    # MOVES THE TEXT PLANE the capture scrapes. BASE(5) belongs to SCREEN 1, which
    # is not on screen here, so the write is observable and harmless. The original
    # value is put back either way.
    ("basekw_b", 'base(5)=6144',
     'V=BASE(5):BASE(5)=&H1800:A=BASE(5):BASE(5)=V:PRINT"[0r";A;"]"',  "stored",
     "NOECHO:[0r FORM:write the ASSIGNMENT form, which has its own handler. "
     "`[0r 6144 ]` -- the value written, read back. An assignment that parsed and "
     "dropped the value leaves the boot default here instead."),

    # ---------------------------------------------- D-KWDRAIN step 4e (2026-09-12)
    # 🎯 THE MULTI-LINE WORDS, AND THEY WERE NEVER BLOCKED EITHER. `as_stored`
    # SPLITS a `:`-joined line into numbered lines 10/20/... , packing statements
    # greedily into <=34-char bodies -- so a "one-line" exec is already a
    # multi-line program, and GOSUB/RETURN/READ/RESTORE only needed the line
    # numbers to be worked out rather than guessed. Verified by printing the
    # packing before writing a row, and by running it (scratchpad/
    # kwdrain_multiline.py, both machines): `A=0:GOSUB 20:...:END:A=7:RETURN`
    # packs to `10 A=0:GOSUB 20:PRINT...:END` / `20 A=7:RETURN` and answers 7.
    # 🔴 THE CONTROL IS WHAT MAKES THE RESTORE ROW MEAN ANYTHING: a single
    # `READ Q` answers 3, and the row answers 6 -- so the second READ really did
    # re-read the same DATA, which is only true if RESTORE reset the pointer.
    # ⚠️ `ON` IS NOT HERE: its two-target form packs badly -- the greedy packer
    # swallows both subroutines into line 20 -- and padding statements to force a
    # boundary would make the row about the packer instead of the keyword.

    # ---------------------------------------------- D-KWDRAIN step 4f (2026-09-12)
    # The error-handling cluster, four keywords off ONE program: line 10 arms the
    # handler and raises, line 20 reports. Measured on both machines before the rows
    # were written (scratchpad/kwdrain_errhand.py): ERR reads 7 and ERL reads 10, so
    # the row carries the CODE and the LINE, not just "something was trapped".
    # 🎯 RESUME NEEDED ITS OWN PROGRAM, and the packer decided its shape: the greedy
    # split puts the handler alone on line 30 as `RESUME NEXT`, which resumes at the
    # statement after the one that raised -- the PRINT on line 20. So the row prints
    # at all ONLY because RESUME returned control; drop RESUME and the program ends
    # in the handler with nothing on screen.
    # ⚠️ DEFINT's row asserts 1, NOT 1.7: a DEFINT that parses and does nothing would
    # still print 1.7, so the row sees the COERCION rather than the parse.

    # ---------------------------------------------- D-KWDRAIN step 4g (2026-09-12)
    # 🎯 TWO WORDS THAT SEPARATE THROUGH AN ERROR, WHICH IS STILL A DIFFERENTIAL.
    # Measured on both machines first (scratchpad/kwdrain_misc1.py):
    #   MAX bare      -> Syntax error on a real machine, `0` on a stub (an unknown
    #                    word is just a variable), so the row proves MAX is TOKENISED
    #                    rather than parsed as a name.
    #   STRIG(5)      -> Illegal function call (the valid range is 0..4), while an
    #                    undefined array STRIG(5) auto-dims and answers 0.
    # ⚠️ AND THREE THAT DO NOT SEPARATE, left unattributed rather than papered over:
    #   LPOS(0) reads 0 and a stub reads 0; LPRINT produced NO OUTPUT AT ALL on both
    #   machines (no printer attached), so neither can be scored from here; and
    #   LEN(INKEY$) is 0 with no key pressed, which is exactly what a stub returns.
    #   INKEY$ needs injected keystrokes, not a cleverer expression.
]
