# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 1 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # --- controls -----------------------------------------------------------
    # Known-shipped words, the control group: if one of these comes back anything but
    # SUPPORTED, the apparatus is lying and no other row is trustworthy. A baseline that
    # cannot produce a non-zero answer is not to be trusted.
    ("abs",     "a=abs(-5)",          'PRINT"[";ABS(-5);"]"',            "direct", "FORM:magnitude control"),
    ("int",     "a=int(1.7)",         'PRINT"[";INT(1.7);"]"',           "direct", "FORM:floor control"),
    ("len",     'a=len("ab")',        'PRINT"[";LEN("ab");"]"',          "direct", "FORM:length control"),
    ("chr",     "a$=chr$(65)",        'PRINT"[";CHR$(65);"]"',           "direct", "FORM:code-to-char control"),
    ("mid",     'a$=mid$("hi",1,1)',  'PRINT"[";MID$("hi",2,1);"]"',     "direct", "FORM:substring-3arg control"),
    # MID$ has three forms and only the three-argument read had a row. The two-argument
    # read runs to the end of the string, which is a different length computation, not a
    # different input.
    ("mid_b",   'a$=mid$("hello",3)',
     'PRINT"[";MID$("hello",3);"]"',                  "direct",
     "FORM:substring-to-end the TWO-argument form, which runs to the end of the "
     "string -- `llo`. The three-argument row supplies the length, so it cannot "
     "see a handler that computes the default one wrongly."),
    # MID$ is also a statement. `ex_mid_stmt` (basic/str-engine.asm) is a separate
    # handler from the function selector, so no read row reaches it (the same shape as
    # VDP(n) and TIME).
    ("mid_c",   'mid$(a$,2,3)="xyz"',
     'A$="abcdef":MID$(A$,2,3)="XYZ":PRINT"[";A$;"]"',  "stored",
     "FORM:assign the ASSIGNMENT statement, which has its own handler. Reading the "
     "WHOLE string is the point: `aXYZef` shows the replaced span AND that the "
     "bytes either side are untouched, where a handler that rebuilt the string "
     "would pass a substring-only check."),
    ("instr",   'a=instr("ab","b")',  'PRINT"[";INSTR("ab","b");"]"',    "direct", "FORM:search control"),
    # The row above uses the two-argument form, and the only three-argument coverage,
    # `instr_t3`, passes an invalid start of 0. `INSTR(2,"ABA","A")` must skip the first
    # "A" and find the one at 3; a start argument that is parsed and discarded says 1.
    ("instr_b", 'a=instr(2,"aba","a")', 'PRINT"[";INSTR(2,"ABA","A");"]"',  "direct",
     "D-KWDRAIN: the 3-argument START form -- 3, not 1. A start that parses and is "
     "FORM:search-from then ignored finds the FIRST A and reads 1."),
    ("hex",     "a$=hex$(255)",       'PRINT"[";HEX$(255);"]"',          "direct", "FORM:to-hex control"),
    ("sqr",     "a=sqr(9)",           'PRINT"[";SQR(9);"]"',             "direct", "FORM:square-root control"),
    ("peek",    "a=peek(0)",          'PRINT"[";PEEK(0)>=0;"]"',         "direct", "FORM:address-read control"),
    # `peek` reads the boolean `PEEK(0)>=0`, which is PEEK's only evidence; the byte
    # read back is scored by `pokekw`, whose subject is POKE. This row's crunch body is
    # `a=peek(-8192)`, so the reading is scored for PEEK.
    ("peek_b",  'a=peek(-8192)',
     'POKE-8192,66:PRINT"[";PEEK(-8192);"]"',        "stored",
     "FORM:address-read the VALUE, not its non-negativity -- 66, the byte just "
     "POKEd. `peek` asks `PEEK(0)>=0`, which is true of every possible byte."),
    ("varptr",  "a=varptr(b)",        'B=1:PRINT"[";VARPTR(B)>0;"]"',    "direct", "control"),
    # `VARPTR(B)>0` is a half-plane. The absolute address is machine-dependent, but a
    # delta cancels the base: the element stride of a numeric array is 8 on all three
    # machines (MSX defaults to DOUBLE). Measured in evidence/boolaxis_probe.py@a5bdd1314.
    # `A=0:B=0` first is load-bearing. MSX stores simple variables before arrays, so
    # creating B after taking VARPTR(Z(1)) moves the array between the two reads.
    # Declaring both variables up front pins the array;
    ("varptr_b", 'a=varptr(z(1))',
     'A=0:B=0:DIM Z(4):A=VARPTR(Z(1)):B=VARPTR(Z(0)):PRINT"[";A-B;"]"',       "stored",
     "D-KWDRAIN: VARPTR's arithmetic, not its non-zero-ness -- the array element "
     "stride, 8 (MSX defaults to DOUBLE). A delta, so the machine-dependent base "
     "FORM:variable cancels; A and B are created BEFORE the DIM so the array cannot move."),
    # File-channel form. Its address is machine-specific like the variable form's, so
    # the row reads the delta: the FCB stride, 265 on both references and here
    # (evidence/varptrch_run.out). MAXFILES=1 goes back after the PRINT because an
    # assignment to MAXFILES is an implicit CLEAR.
    ("varptr_ch", 'a=varptr(#1)',
     'MAXFILES=2:A=VARPTR(#1):B=VARPTR(#2):PRINT"[";B-A;"]":MAXFILES=1', "stored",
     "FORM:file-channel D-VARPTRCH: the FCB stride, 265 -- 9 header + the 256 B "
     "record. It was Syntax error here; a 306 B block (before D-FCBSHAPE) reads 306."),
    ("stick",   "a=stick(0)",         'PRINT"[";STICK(0);"]"',           "direct", "control"),
    # `stick` below reads the idle 0 a stub also returns. This one holds the cursor-up
    # key (matrix row 8, bit $20) and reads the direction code.
    ("stick_hold", 'a=stick(0)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STICK(0)THEN S=STICK(0):V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[2d";S;"]"',
     "stored",
     "NEEDS-HOLD:8,0x20 SUBJECT:STICK FORM:cursor-keys 1 = UP: `STICK(0)` reads the "
     "CURSOR KEYS off the matrix, and the direction CODE separates it from any "
     "non-zero constant"),
    ("erase",   "erase a",            'DIM Q(2):ERASE Q:PRINT"[ok]"',    "direct", "control"),
    # `erase` prints a constant `[ok]`, which an ERASE that parsed and did nothing
    # prints too. The effect is that the name becomes free to DIM again: without the
    # ERASE the second DIM is `Redimensioned array`; with it the array comes back fresh,
    # so the element that held 5 reads 0.
    ("erase_b", 'erase q',
     'DIM Q(2):Q(1)=5:ERASE Q:DIM Q(2):PRINT"[";Q(1);"]"',               "stored",
     "FORM:free-array the EFFECT: `[ 0 ]` -- the array was erased, re-dimmed and "
     "came back cleared. An ERASE that did nothing makes the second DIM a "
     "`Redimensioned array` error instead."),
    ("swapctl", "a=1",                'A=1:PRINT"[";A;"]"',              "direct", "control (bare assign)"),

    # --- coverage rows ------------------------------------------------------
    # Rows for the cheapest-context verbs: pure functions and operators, one
    # differential each, no device and no file state. Each exec line prints a value the
    # reference must match, so the row scores rather than merely exercising. A "no known
    # gap" keyword is one nobody has attributed evidence to, not one that is fine.
    # These are not controls: an unsupported control voids the run, whereas an
    # unsupported word here is a finding.
    # Fractional rows (ATN, EXP, CDBL(1)/3) are deliberate: formatting and precision are
    # where a clean-room mathpack diverges, and a row that only prints 0 or 1 cannot see
    # it.
    ("asc",     'a=asc("A")',         'PRINT"[";ASC("A");"]"',         "direct", "FORM:code-of D-KWDRAIN"),
    ("cint",    'a=cint(1.7)',        'PRINT"[";CINT(1.7);"]"',        "direct", "FORM:to-integer D-KWDRAIN"),
    ("cdbl",    'a=cdbl(1)',          'PRINT"[";CDBL(1)/3;"]"',        "direct", "FORM:to-double D-KWDRAIN"),
    ("csng",    'a=csng(1.5)',        'PRINT"[";CSNG(1.5);"]"',        "direct", "FORM:to-single D-KWDRAIN"),
    ("fix",     'a=fix(-1.7)',        'PRINT"[";FIX(-1.7);"]"',        "direct", "FORM:truncate D-KWDRAIN"),
    ("sgn",     'a=sgn(-3)',          'PRINT"[";SGN(-3);"]"',          "direct", "FORM:sign D-KWDRAIN"),
    ("sin",     'a=sin(0)',           'PRINT"[";SIN(0);"]"',           "direct", "D-KWDRAIN"),
    # `SIN(0)` is 0 and so is a stub: the row above reads the one argument whose answer
    # a do-nothing function also gives. `COS(0)` is 1 and escapes it; SIN and TAN do
    # not. Scaled by 1000 and truncated so the reading is an integer both machines must
    # agree on, not a float rendering.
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
    # The `VAL` bar comes from docs/archive/spec-basic-val.md, which measured the reference
    # across 40 shapes and named five things VAL does: a signed integer, a fraction, an
    # exponent, a radix prefix, and a partial parse that stops at the first byte it
    # cannot use. VAL never raises on junk (it returns 0), so a wrong answer is silent;
    # each row reads a value no other form produces rather than checking for no error.
    ("valkw",   'a=val("-12")',       'PRINT"[";VAL("-12");"]"',       "direct",
     "FORM:integer the signed integer path"),
    ("valkw_b", 'a=val("1.5")',       'PRINT"[";VAL("1.5");"]"',       "direct",
     "FORM:fraction 1.5, not 1: the DECIMAL POINT. Truncating to the integer path "
     "is what this row is for (docs/archive/spec-basic-val.md \u00a72 measured exactly that)"),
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
    # A length cannot see content: `space` reads `LEN(SPACE$(3))`, which a SPACE$
    # returning "xxx" passes. This reads the first and last bytes, so the string has to
    # be spaces all the way through.
    # Split so every statement types in 38 columns: kwtime types explicitly numbered
    # lines and cannot deliver a longer one. `B$` holds the same RIGHT$ the PRINT would
    # compute inline.
    ("space_b", 'a$=space$(3)',
     'A$=SPACE$(3):B$=RIGHT$(A$,1):PRINT"[";ASC(A$);ASC(B$);"]"',        "stored",
     "FORM:pad the CONTENT, not the length -- `[ 32  32 ]`, the first byte and the "
     "last, both the space character."),
    # The first `csrlin` row is scored weak, and `tools/tier_table.py` excludes weak
    # rows from evidence, so its divergent verdict (ref `[ 4 ]` vs zb `[ 3 ]`) counted
    # as nothing and the keyword read as "no known gap". That divergence is an artifact
    # of absolute cursor geometry against the echoed prompt, not a defect (CSRLIN
    # measured correct: LOCATE 0,5 -> 5, 0,10 -> 10). So this row reads the delta across
    # two PRINTs, which the three machines agree on and a stub fails: an absent CSRLIN
    # parses as a variable and gives 0-0 = 0, not 2.
    ("csrlind", 'a=csrlin',           'A=CSRLIN:PRINT:PRINT"[";CSRLIN-A;"]"', "stored",
     "FORM:row-read D-KWDRAIN"),
    ("let",     'let a=5',            'LET A=5:PRINT"[";A;"]"',        "direct", "FORM:assign D-KWDRAIN"),
    ("rem",     'rem x',              'PRINT"[";1;"]":REM z',          "direct", "FORM:comment D-KWDRAIN"),

    # --- batch 2: syntax particles ------------------------------------------
    # The syntax particles need a trick. `tier_table.py` credits a row to the first
    # keyword token in its crunch body, and THEN / ELSE / TO / STEP / OFF / USING can
    # never be first in valid BASIC, so on the obvious spelling they could not be
    # attributed at all. The crunch body is crunched and never executed (see the header
    # contract), so these rows put the particle first in the crunch, which checks that
    # the word tokenises, while the exec line drives it in real syntax: `then a=1`
    # crunches; `IF 2>1 THEN PRINT"[3]"` runs.
    # RND is scored for existence and range, not sequence: `RND(1)<1` is true on any
    # conforming implementation and false on a stub (an absent RND parses as a variable,
    # making `RND(1)` a subscript). The sequence is `rnd_b`'s question.
    ("rnd",     'a=rnd(1)',           'PRINT"[";RND(1)<1;"]"',                "direct", "D-KWDRAIN"),
    # `RND(1)<1` is a boolean a stub returning 0 satisfies. The sequence is measured:
    # `RND(negative)` reseeds deterministically (A=RND(-1):B=RND(-1) gives A=B on all
    # three) and the value after the reseed is the same on all three, INT(RND(-1)*10000)
    # = 438 on the VG-8020, the CF-3300 and zerobas (evidence/boolaxis_probe.py@a5bdd1314).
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
    # The `using` row covers one format string, `##`, which needs no fraction, rounding
    # or sign. `#.##` needs all three: 3.146 must round to 3.15, not truncate to 3.14.
    ("using_b", 'using "#.##"',
     'PRINT"[";:PRINT USING"#.##";3.146;:PRINT"]"',                      "stored",
     "SUBJECT:PRINT_USING FORM:fraction-field D-KWDRAIN: the FRACTIONAL field, "
     "where `##` cannot reach -- placement of the point AND the rounding of the "
     "discarded digit"),
    # The format string is a small language and its field types are the forms. Two were
    # covered; these are the other three.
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
    # IF's other two forms. `ifkw` takes the THEN branch, so it cannot see an ELSE that
    # was parsed and dropped, nor the `IF ... GOTO` form, which is a different grammar
    # and not a THEN with a GOTO after it.
    # Stored, not direct, though it fits: at exactly 38 chars it clears the MAX_DIRECT
    # guard and still came back `?noecho` on both machines (the ceiling is reachable but
    # the echo is not usable there). `vpoke_b2`'s note records the same at 37.
    # `?` for PRINT: the same token, 12 columns shorter, so kwtime can type the line.
    ("ifkw_b",   'if 0 then a=1 else a=2',
     'IF 0 THEN ?"[1i]" ELSE ?"[1h]"',                "stored",
     "NOECHO:[1h FORM:else the ELSE branch, taken because the condition is FALSE. "
     "`[1h]`; an "
     "ELSE that was parsed and dropped prints nothing at all, and one that fell "
     "through to the THEN prints `[1i]`."),
    # `IF <expr> GOTO <line>`, no THEN. The padding forces the PRINT onto line 40 so the
    # jump has a target (checked with omsx_repl.as_stored). It is long assignments
    # rather than `REM`, which would swallow the rest of its line.
    ("ifkw_c",   'if 3>2 goto 40',
     'A=0:IF 3>2 GOTO 40:A=7:Z$="XXXXXXXXXXXXXXXXXXXXXXXX":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":PRINT"[1j";A;"]"',
     "stored",
     "NOECHO:[1j FORM:goto the THEN-less form. `A=7` sits AFTER the jump on line 10 "
     "and must be skipped, so `[1j 0 ]`; an IF that fell through reads `[1j 7 ]`."),
    # `FOR` has no row of its own: every other FOR is a NEXT row's apparatus, and a loop
    # that runs is not a loop whose termination was decided correctly. Three forms of
    # `FOR <var>=<a> TO <b> [STEP <c>]`: the implied step of 1, an explicit STEP, and a
    # negative step, which is not a third operand but a reversed terminating comparison
    # (the one a `>=` written as `<=` gets wrong).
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
    # NEXT has three forms and only the bare one had a row. `ex_next` parks 0 for a bare
    # NEXT ("match the top frame") and `nx_comma` parks 1 (basic/program.asm), so the
    # named and comma-list forms take a different path through the frame search.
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
    # `clearkw` prints a constant marker, so it scores that the word ran, not what it
    # did. CLEAR resets variables; `A=A+1` after it reads 1 only if A really went to 0.
    ("clear_b", 'clear',              'A=5:CLEAR:A=A+1:PRINT"[";A;"]"',        "direct",
     "D-KWDRAIN: FORM:bare CLEAR's EFFECT, not its existence -- `[ 1 ]` proves A was reset "
     "to 0; a CLEAR that did nothing leaves 6"),
    # CLEAR's third form, `CLEAR n,himem`, sets the top of memory BASIC may use
    # (`HIMEM`, $FC4A, declared in basic/sysvars.inc). Measured in
    # evidence/clearhimem_probe.py@3934b4f4d on all three machines first, because it carries two
    # hazards:
    #   * it lowers a global ceiling, so every later row would run with less memory unless the
    #     original is put back;
    #   * CLEAR wipes variables, so the original cannot be held in one (the restore would
    #     destroy the value it protects).
    # So the original is parked in RAM at $E003/$E004, above the lowered ceiling where
    # BASIC will not touch it ($E001 is runkw's, $E002 deleterange_probe's), and the
    # restore runs after the readout.
    # The reading is the set value, not the resting one: at rest HIMEM is 62336 on the
    # VG-8020 and here but 56951 on the CF-3300 (its disk ROM steals RAM), so a row
    # reading the resting value would diverge for a reason that is not a defect. 53248
    # (=$D000) is what all three read once it is set.
    # `CLEAR 100,B` rather than the 39-char expression: a single statement over 34 chars
    # fits neither mode, and the split form was measured to still see B, since the
    # argument is evaluated before the clear takes effect.
    ("clear_c",  'clear 100,&hd000',
     'POKE&HE003,PEEK(&HFC4A):POKE&HE004,PEEK(&HFC4B):CLEAR 100,&HD000:A=PEEK(&HFC4A)+256*PEEK(&HFC4B):PRINT"[";A;"]":B=PEEK(&HE003)+256*PEEK(&HE004):CLEAR 100,B',
     "stored",
     "D-KWDRAIN: FORM:himem the HIMEM form -- 53248, the ceiling it SET, measured "
     "on all three machines. The resting value differs between the references and "
     "is deliberately not what this reads."),
    ("dimkw",   'dim a(2)',           'DIM D(2):D(1)=5:PRINT"[";D(1);"]"',    "direct", "FORM:one-dimensional D-KWDRAIN"),
    # The multi-dimensional form, where the subscripts are combined into one offset.
    # `dimkw` uses a single subscript, which cannot see a stride computed the wrong way
    # round.
    ("dimkw_b", 'dim e(2,3)',
     'DIM E(2,3):E(1,2)=7:PRINT"[";E(1,2);E(2,1);"]"',  "stored",
     "FORM:multi-dimensional `[ 7  0 ]` -- the cell written and the cell with the "
     "SUBSCRIPTS SWAPPED, which a row-major/column-major mix-up would light up "
     "instead."),

    # --- batch 3: raw I/O and sound -----------------------------------------
    # Every exec here leaves the screen alone: this sweep anchors its capture on the
    # echoed command, and the `locate` row above shows that a feature which moves or
    # clears the display destroys the probe's own anchor. So no CLS, SCREEN, COLOR or
    # WIDTH in this batch.
    # The writes aim at harmless targets: VRAM 0 is the glyph for character 0, `OUT
    # &HA0` selects a PSG register without writing one, `SOUND 7,255` is the mixer with
    # every channel off, and the POKE goes to -8192 ($E000), inside zerobas's own RAM
    # rather than the work area.
    # Each reads back what it wrote where it can (VPOKE/VPEEK, POKE/PEEK), so a stub
    # that silently accepts the statement still fails the row.
    # The read is synced to the interrupt. In a batch the VG-8020 read R0 = 191 ($BF,
    # the idle value of R14, the joystick port) against the 123 just written, and 123 on
    # both run alone. The reference's interrupt service selects R14 to scan the
    # joystick, so one landing between `OUT&HA0,0` and `INP(&HA2)` reads the wrong
    # register, and zerobas's does too, every third interrupt. So the row waits for TIME
    # to tick and then selects and reads inside the next 20 ms. The wait must be short and
    # the variables must exist before it: a slower loop, and making `A` between the OUT and
    # the INP, took 23 ms at the worst phase and read R14 in 8 of 150 phases.
    ("sound_b", 'sound 0,123',
     'SOUND 0,123:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:PRINT"[";INP(&HA2);"]"', "stored",
     "FORM:register-value D-KWDRAIN: SOUND's EFFECT, not its existence -- the byte "
     "is read back out of the PSG. A SOUND that parsed and wrote nothing reads "
     "something else."),
    ("beep",    'beep',               'BEEP:PRINT"[6]"',                      "direct",
     "FORM:no-argument D-KWDRAIN"),
    # `beep` prints a constant marker, but BEEP's effect is observable through the PSG
    # (evidence/beepobs_probe.py@a5bdd1314, all three machines): the mixer at rest reads 184, a
    # `SOUND 7,255` leaves 191 ($BF, the write masked), and a BEEP after it puts the
    # mixer back to 184. So 184 here vs 191 there is BEEP's own doing.
    # A control aimed at the wrong cell excludes nothing: the probe's first run read
    # register 8 while the change was in register 7, and 184 would have been read as
    # "nothing happened".
    # The row leaves the machine as it found it: 184 is the at-rest value.
    ("beep_b",  'beep',
     'SOUND 7,255:BEEP:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,7:PRINT"[";INP(&HA2);"]"',                     "stored",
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
     'SOUND 0,0:BEEP:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:PRINT"[";INP(&HA2);"]"',                     "stored",
     "FORM:no-argument BEEP's effect on a register it does not have to put back "
     "-- channel A's tone-period low byte, zeroed first."),
    ("sound",   'sound 7,255',        'SOUND 7,255:PRINT"[7]"',               "direct",
     "FORM:register-value D-KWDRAIN"),
    # `sound` writes PSG register 7 and prints a constant marker, so it scores that the
    # word ran, not what landed. The PSG has a readback path (`OUT &HA0,<reg>` selects,
    # `INP(&HA2)` reads), so the effect is observable. Register 0 (channel A fine tune)
    # is used rather than 7 because it is a plain 8-bit cell and the mixer is left as it
    # was: nothing is made audible by this row.

    # --- PLAY ---------------------------------------------------------------
    # `make play-acceptance` observes music with `PLAY(n)`, which answers only which
    # voice is sounding, so it covers `multi-voice` and nothing else: pitch, volume,
    # envelope and duration are invisible to it. These rows read the PSG back instead,
    # as `sound_b` above does (`OUT&HA0,<reg>` selects, `INP(&HA2)` reads), which works
    # live while the drain is sounding the note. Measured on the VG-8020 and the CF-3300
    # (evidence/playpsg_probe.py@3934b4f4d, playmml_probe.py, playnote_probe.py):
    #   * `N n`: the reference indexes its period table at n, with no decrement first. A host
    #     test generated from the same source as the tenant agrees with it even when wrong.
    #   * `>` and `<` are not MSX1 MML: both references answer Illegal function call to all
    #     three spellings tried, so tools/kwforms.py's PLAY bar has ten forms.
    # Every row sets its own `O`/`L`/`T`/`V` inside its own MML string. The VCB state
    # persists across `PLAY` statements, as
    # DRAW's angle and scale do, so a row that relied on the defaults would read
    # whatever its neighbour left behind.
    # `AND 15` is not cosmetic. The VG-8020 reads R8 back as $80|value and R13 as
    # $D0|value (stable), different from this machine's bare value. The low nibble is
    # the register; the high bits are the two emulated PSGs disagreeing.
    # The two duration rows go last (the `save_b` rule): they end with music still
    # playing (50 and 93 frames queued against a 40-frame wait), so anything after them
    # that read the PSG would read their leftovers.
    ("playkw",   'play"c"',
     'PLAY"O4L1T120V8C":FOR I=1 TO 200:NEXT:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3i";A;"]"',
     "stored",
     "WEAK: " "THIS ROW READS A TRANSIENT IN THE FULL SWEEP. It selects PSG register 0 "
     "and reads it two statements later; batched after the rows before it, zerobas "
     "reads 191, register 7, which the interrupt's music player selected in between, "
     "where the VG-8020 reads 172. Alone, with its neighbours, or with two more reads "
     "added, both machines read 172. Not explained: why zerobas is still between the "
     "two statements a frame after the TIME tick. Demoted by Joost's call; playkw_b.."
     "playkw_i still prove PLAY. "
     "FORM:notes 172 -- the LOW BYTE of channel A's tone period while C sounds "
     "(the full period is 428, the VG-8020-measured C4). A PLAY that queued "
     "nothing leaves the register GICINI set it to"),
    ("playkw_b", 'play"n40"',
     'PLAY"L1T120V8N40":FOR I=1 TO 200:NEXT:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3j";A;"]"',
     "stored",
     "FORM:note-number 83, where the letter form reads 172: `N40` names a note by "
     "NUMBER and lands a fourth above C4. 🔴 THIS ROW READ 104 UNTIL 2026-09-15 -- "
     "one semitone flat, for every n in 1..96"),
    ("playkw_c", 'play"r"',
     'PLAY"O4L1T120V8C","O4L1T120V8R":FOR I=1 TO 200:NEXT:A=15:B=15:FOR I=1 TO 3:OUT&HA0,8:A=A AND INP(&HA2):OUT&HA0,9:B=B AND INP(&HA2):NEXT:PRINT"[3k";A;B;"]"',
     "stored",
     "FORM:rest `8 0` -- voice 1 sounds a note at the default volume and voice 2 "
     "RESTS, so the two channel amplitudes differ. 🎯 THE 8 IS THIS ROW'S OWN "
     "CONTROL: give voice 2 a NOTE instead and it reads `8 8`, so the 0 is the "
     "rest and not an absence. Each register is read three times and only the "
     "bits of all three count: an interrupt between OUT and INP selects another "
     "register, and that reading is 15"),
    ("playkw_d", 'play"o7c"',
     'PLAY"O7L1T120V8C":FOR I=1 TO 200:NEXT:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3l";A;"]"',
     "stored",
     "FORM:octave 53 against the same note's 172 three octaves down -- `O n` moves "
     "the WHOLE note table, and the period halves per octave"),
    # `PLAY X` (spec-basic-audio-play §7.12): the tenth form. The string is reached
    # through the variable chain, and A%/B!/C#/D$ are defined first so the tenant's walk
    # must stride over an int, a single, a double and a string (6 B) before it finds E$;
    # the row gates that its walk agrees with scv_find's layout. Without X this reads
    # ERR 5 and no tone; `PLAY"XA$"` (no `;`) would agree for the wrong reason.
    ("playkw_x", 'play"xe$;"',
     'A%=1:B!=2:C#=3:D$="Q":E$="O7L1T120V8C":PLAY"XE$;":FOR I=1 TO 200:NEXT:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:A=INP(&HA2):PRINT"[3x";A;"]"',
     "stored",
     "WEAK: " "THE SAME TRANSIENT AS playkw ABOVE. On the C-BIOS 0.35 base (2026-12-21) the full "
     "sweep read 191 here (register 7, selected by the interrupt's music player between "
     "the OUT and the INP) where the VG-8020 reads 53; alone, and batched behind playkw, "
     "zerobas reads 53. PLAY's X form is also gated by playeq-acceptance. "
     "FORM:substring-exec 53 -- O7 C reached through `X E$;`, after the chain walk "
     "strides over A% B! C# D$; ERR 5 and no reading without X"),
    ("playkw_e", 'play"v3c"',
     'PLAY"O4L1T120V3C":FOR I=1 TO 200:NEXT:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,8:A=INP(&HA2)AND15:PRINT"[3o";A;"]"',
     "stored",
     "FORM:volume 3 -- PSG R8 is channel A's amplitude and the DEFAULT is 8, so a "
     "`V` that parsed and did nothing reads 8 here"),
    ("playkw_f", 'play"s10m2000c"',
     'PLAY"O4L1T120S10M2000C":FOR I=1 TO 200:NEXT:A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,13:A=INP(&HA2)AND15:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,11:B=INP(&HA2):T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,12:C=INP(&HA2):PRINT"[3p";A;B;C;"]"',
     "stored",
     "FORM:envelope `10 208 7` -- R13 is the envelope SHAPE (`S10`) and R11/R12 "
     "the 16-bit envelope PERIOD, 7*256+208 = 2000 (`M2000`). Three cells, two "
     "commands, and no default produces any of them"),
    # The delay loop is an `%` loop because of the capture window, not the subject. A
    # default-type FOR is BCD arithmetic (faithful), and the 200/400-pass delay then
    # outruns the batch window on zerobas only. An `%` loop runs the int16 path on both
    # machines; the loop is only a delay.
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
    # A boolean reading scores only that a value falls in a half-plane. `VDP(1)>0` is -1
    # for anything non-zero, so every wrong-but-non-zero register read passes it. The
    # value is known (240 against a stub's 0), so this row scores it.
    ("vdp_b",   'a=vdp(1)',           'PRINT"[";VDP(1);"]"',                  "direct",
     "FORM:read D-KWDRAIN: the VDP register's VALUE, not its non-zero-ness -- 240. "
     "The `vdpkw` row's `>0` passes on any wrong non-zero read."),
    # `VDP(n)` is also an assignment target, and every row above reads. `ex_vdp_assign`
    # (basic/field.asm `stmt_table`) is a separate handler from the `$C8` selector in
    # expr.asm, so the read rows cannot speak for it.
    # What this row can and cannot prove: MSX VDP registers are write-only at the chip,
    # so no reader can see what the chip got; `VDP(n)` reads the RGnSAV mirror. The row
    # therefore scores the assignment path (parse, evaluate, store the value written)
    # and uses two different values, so a handler that stored a constant, or ignored the
    # assignment and left the old value, fails on the second reading.
    ("vdp_c",   'vdp(7)=5',
     'VDP(7)=5:A=VDP(7):VDP(7)=4:B=VDP(7):PRINT"[0d";A;B;"]"',  "stored",
     "NOECHO:[0d FORM:write the ASSIGNMENT form `VDP(n)=v`, which has its own "
     "handler (ex_vdp_assign) and which no read row reaches. `[0d 5  4 ]` -- two "
     "different values, so a stored constant or an ignored assignment is visible. "
     "Register 7 is the backdrop colour, which does not disturb the text plane."),
    # The effect of a VDP write is reachable, but not through this capture, which
    # scrapes VRAM $0000 directly and so sees the name table rather than the display: a
    # blanked screen, a changed backdrop and even a moved name-table base all read the
    # same. So this row finds an effect a program can measure.
    # VDP register 1 bit 5 is the frame-interrupt enable. Clear it and the 50/60 Hz
    # interrupt stops, JIFFY stops and TIME freezes. A handler that stored the value in
    # the RGnSAV mirror and never reached the port leaves TIME advancing: the chip-side
    # witness `vdp_c` cannot be.
    # Save and restore the real value (`V AND 223`, then `VDP(1)=V`) rather than
    # hardcoding $F0.
    # One loop, not two. A guard that re-ran the loop with the interrupt on and required
    # TIME to advance doubled the run, and zerobas is 2.5-3.8x slower than the reference
    # (the open on-par-speed item), so the pair outran the capture window on zerobas
    # (nothing printed) and the row reported interpreter speed as a VDP divergence.
    # Measured in evidence/vdpie_probe.py@a5bdd1314: the single-loop shape reads `[1 0 ]` on
    # both machines.
    # The guard that the loop is long enough to tick comes from `timetick`, which runs
    # the same 400 iterations with the interrupt on and requires `TIME>T`.
    # The delay loop is an `%` loop for the same reason as `playkw_g`'s.
    ("vdp_d",   'vdp(1)=208',
     'V=VDP(1):VDP(1)=V AND 223:T=TIME:FOR I%=1 TO 400:NEXT:A=TIME-T:VDP(1)=V:PRINT"[0l";A;"]"',
     "stored",
     "NOECHO:[0l FORM:write the write reaching the CHIP, not the mirror: clearing "
     "VDP register 1 bit 5 stops the frame interrupt, so JIFFY stops and TIME "
     "FREEZES. `[0l 0 ]` -- a handler that stored the value in the RGnSAV mirror "
     "and never reached the port leaves the interrupt running and TIME advancing. "
     "`timetick` is what proves 400 iterations DO tick when the interrupt is on."),
    # `>0`, not `>=0`: an absent INP passes `INP(&HA8)>=0`, because the word parses as
    # an undefined array, `INP(&HA8)` is element 0, and `0>=0` is true. Measured
    # (evidence/kwdrain_boolcheck.py@a5bdd1314): INP(&HA8) reads 240, the stub shape ZZQ(0)>=0
    # reads -1, identical to the real answer; `>0` separates them because the stub gives
    # 0. The value itself cannot be asserted: &HA8 is the primary slot register, a
    # machine-layout fact, so zerobas and the VG-8020 may legitimately differ.
    ("inpkw",   'a=inp(168)',         'PRINT"[";INP(&HA8)>0 ;"]"',            "direct",
     "FORM:port-read D-KWDRAIN"),
    # The row above is a boolean and cannot see the value: `INP(&HA8)>0` passes on any
    # wrong non-zero read, as `vdpkw`'s `>0` did before `vdp_b`. This drives a known
    # byte out to the PSG and reads it back, so the reading is the value and not its
    # non-zero-ness.
    ("inp_b",   'a=inp(&ha2)',
     'A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:OUT&HA1,66:OUT&HA0,0:PRINT"[";INP(&HA2);"]"',                 "stored",
     "FORM:port-read the VALUE, not its non-zero-ness -- 66, the byte just written "
     "to PSG register 0. `out_b` drives the same path but its SUBJECT is OUT; this "
     "row's crunch body is `a=inp(&ha2)`, so the reading is scored for INP."),
    ("outkw",   'out 160,7',          'OUT &HA0,7:PRINT"[8]"',                "direct",
     "FORM:port-value D-KWDRAIN"),
    # The row above writes the PSG address latch and scores a marker; this one drives
    # the whole OUT -> INP round trip through the data port, so the byte written is the
    # byte read.
    ("out_b",   'out 161,77',
     'A=0:B=0:C=0:T9=TIME:FOR J9=0 TO 0:J9=TIME=T9:NEXT:OUT&HA0,0:OUT&HA1,77:OUT&HA0,0:PRINT"[";INP(&HA2);"]"',                 "stored",
     "FORM:port-value D-KWDRAIN: the value OUT actually DELIVERED, via the PSG's "
     "own readback. The `outkw` row writes only the address latch and never reads "
     "it back."),
    # `WAIT port,mask[,xor]` blocks until ((INP(port) XOR xor) AND mask) <> 0, so a
    # mask of 0 can never be satisfied: `WAIT &HA9,0:PRINT"[9]"` blocks for ever by
    # definition. Its rows (`waitkw`, `waitkw_b`) use INP(&HA8), which reads 240 on both
    # machines and is satisfiable without blocking. The VDP status port, whose bit 7
    # sets every frame, is read-to-clear and would disturb the BIOS interrupt handler.
    # zerobas maintains the published CURLIN ($F41C), the current line number ($FFFF in
    # direct mode), alongside its own run-loop pointer CURLINE ($E038). Read from a
    # stored line 10 it must say 10 on both machines. See docs/archive/sysvar-msx1-coverage.md.
    # Measured: 10 / 300 after a GOTO / 65535 direct, on both machines.
    ("peek_curlin", 'a=peek(&hf41c)',
     'A=PEEK(&HF41C)+256*PEEK(&HF41D):PRINT"[6c";A;"]"', "stored",
     "the published current-line cell, read by the line it names: `[6c 10 ]`."),
    ("pokekw",  'poke 0,1',           'POKE-8192,7:PRINT"[";PEEK(-8192);"]"', "stored",
     "FORM:address-value D-KWDRAIN"),

    # --- batch 4a: display verbs --------------------------------------------
    # `marker_tail` above captures from a unique per-row marker instead of the echoed
    # command, as the arrays and deffn suites do with `CLS:PRINT"[";...`. So the display
    # verbs, which destroy the echo this sweep otherwise anchors on, can take a row.
    # `WIDTH 36` first, so the row's WIDTH 37 is a change on both machines; otherwise
    # kwtime times a re-init on one side and a no-op on the other (zerobas boots at 39,
    # the VG-8020 at 37). LINLEN is 37 after it either way. Stored: the two statements
    # put the line over the 38-column direct-mode limit.
    ("widthkw", 'width 37',    'WIDTH 36:WIDTH 37:PRINT"[W";PEEK(-3152);"]"',  "stored",
     "NOECHO:[W FORM:text-width TIMED:2 WIDTH reformats the screen and takes the echo with it; the row reads LINLEN ($F3B0 = -3152) back, so a WIDTH that parses and does nothing still fails. absent => syntax error => no marker at all."),
    # WIDTH's second form is a different cell, not a different number. MSX keeps the
    # text width per mode: LINL40 ($F3AE) for SCREEN 0 and LINL32 ($F3AF) for SCREEN 1
    # (both declared in basic/sysvars.inc), and `WIDTH` writes whichever belongs to the
    # current mode. A WIDTH that always wrote LINL40 passes `widthkw` and fails here,
    # which is why this counts as a second form rather than a second sample of the
    # first.
    # Both cells are set by the row itself (`WIDTH 37` first), so the reading cannot
    # depend on a boot default: the VG-8020 and zerobas do not agree on which mode
    # they start in, and a row that read an untouched LINL40 would measure the boot and
    # report it as WIDTH.
    ("widthkw_b", 'width 29',
     'WIDTH 37:SCREEN1:WIDTH 29:A=PEEK(&HF3AF):B=PEEK(&HF3AE):SCREEN0:PRINT"[0a";A;B;"]"',
     "stored",
     "NOECHO:[0a FORM:mode1-width TIMED:2 the SCREEN 1 width, which lives in LINL32 "
     "($F3AF) and not in the LINL40 ($F3AE) cell `widthkw` reads. `[0a 29  37 ]`: "
     "the cell WIDTH must change AND the one it must leave alone, so a handler "
     "that wrote the wrong cell, or both, is visible either way."),
    # A WIDTH to the width already in force does nothing on the reference, and a handler
    # that re-initialises the screen differs from it. Measured (`WIDTH 37` cost 32.0 ms
    # here, 0.71 ms on the VG-8020): after `PRINT"KKKK":WIDTH 37` the VG-8020 still
    # holds the four K's and the cursor on row 1 (SCREEN 0 and 1 alike), while zerobas
    # held none and homed the cursor. `widthkw` cannot see it: it reads LINLEN, which
    # both sides set to 37 either way, so it agrees for the wrong reason. The rule
    # compares against LINLEN, not the per-mode cell: with LINLEN poked to 30 the
    # reference does re-init, and with only LINL40 poked it does nothing at all and
    # leaves LINL40 at 30.
    ("widthkw_c", 'width 37',
     'WIDTH 37:CLS:PRINT"KKKK":WIDTH 37:B=CSRLIN:C=0:FOR I=0 TO 119:C=C-(VPEEK(I)=75):NEXT:PRINT"[4w";C;B;"]"',
     "stored",
     "NOECHO:[4w FORM:same-width TIMED:2 a WIDTH to the width already in force keeps the "
     "screen and the cursor: `[4w 4  1 ]` = the four K's still in VRAM and the "
     "cursor still on row 1. A handler that re-initialises the screen reads "
     "`[4w 0  0 ]`."),
    # `KEY`'s rows are the `keykw*` rows in kwsweep_rows_3. CRTCNT ($F3B1) is not their
    # readback: it reads 24 with KEY OFF and 24 without it, on zerobas and on the
    # VG-8020 (evidence/kwdrain_keyblind.py@a5bdd1314), so a KEY that parsed and did nothing
    # would pass identically. A green verdict is not evidence that the readback moves.

    # --- batch 4c: graphics verbs -------------------------------------------
    # The graphics verbs need the echo-free capture above (SCREEN 0/2 destroys the
    # echo), and the readback must happen before returning to text mode: a SCREEN 2
    # screen cannot be read as 40-column text, so the row draws, reads POINT into a
    # variable, goes back to SCREEN 0 and only then prints its marker.
    # Each readback was measured first (evidence/kwdrain_gfxcheck.py@a5bdd1314, both machines
    # agreeing): POINT reads 4 on a blank SCREEN 2, 15 after `PSET ,15`, and 4 again
    # after PRESET. So each row moves when its own verb stops working.
    # PSET and POINT are coupled and the rows say so: POINT can only read what something
    # drew, so `pointkw` moves if either breaks. It still earns a row: a POINT that
    # parses as an array reads 0, which is neither 4 nor 15.
    # --- batch 4d: graphics verbs, continued --------------------------------
    # Every readback was measured before the row was written
    # (evidence/kwdrain_gfx2.py@a5bdd1314, both machines agreeing):
    #   CIRCLE  rim POINT(60,50) = 15 while the centre reads 4, so the row sees a real
    #           circle and not a filled blob.
    #   DRAW    POINT(14,10) = 15 after `C15R5` from (10,10); blank is 4.
    #   BASE    BASE(2) = 2048 and BASE(10) = 6144, but BASE(0) is 0, which is exactly what a
    #           stub returns, so the row uses BASE(2).
    # SPRITE: `SPRITE$(0)=...` raises Illegal function call in SCREEN 0, since sprites
    # need a graphics screen (evidence/kwdrain_spritechk.py@a5bdd1314). In SCREEN 2 the
    # round-trip works: ASC reads back 255 and LEN reads 8. The row writes the pattern
    # to VRAM and reads it back through SPRITE$, so it moves if either half stops
    # working.
    ("circlekw",  'circle(50,50),10', 
     'SCREEN2:CIRCLE(50,50),10,15:A=POINT(60,50):SCREEN0:PRINT"[Q";A;"]"', "stored",
     "NOECHO:[Q FORM:centre-radius rim pixel is 15, centre is 4 -- a filled or "
     "absent circle fails"),
    # The row above draws a full circle; the start/end arc arguments are untouched. This
    # draws only the upper-right quadrant and reads two pixels, which is what makes it
    # discriminating: a full circle gives 15 15, a correct arc gives 15 4, and an absent
    # CIRCLE gives 4 4. The off-arc pixel alone would be blank on both sides (mode 2),
    # because a CIRCLE that drew nothing leaves it blank too.
    ("circlekw_b", 'circle(50,50),10,15,0,1.57',
     'SCREEN2:CIRCLE(50,50),10,15,0,1.57:A=POINT(60,50):B=POINT(40,50):SCREEN0:PRINT"[F";A;B;"]"',
     "stored",
     "NOECHO:[F FORM:arc the ARC arguments -- start 0 (rightmost) to end 1.57 rad "
     "(top), so (60,50) is ON the arc and (40,50) is not. 15 4 for an arc, 15 15 if "
     "the start/end are parsed and discarded."),
    # The remaining three of CIRCLE's five forms. Grammar (basic/graphics.asm
    # `gfx_store_colour_checked`): `CIRCLE
    # [STEP](x,y),r[,[c][,[start][,[end][,aspect]]]]`.
    # Each row reads a pixel it must draw and one it must not, because a single rim
    # reading cannot tell "drawn in the right place" from "drawn at all".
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
    # The row above drives one direction command (`R`); a DRAW that implemented only R,
    # or that ignored the letter and moved right, passes it. `D` moves down, so the
    # pixel read is below the start.
    ("drawkw_b",  'draw"c15d5"',
     'SCREEN2:PSET(10,10),15:DRAW"A0S4C15D5":A=POINT(10,14):SCREEN0:PRINT"[E";A;"]"',
     "stored",
     "NOECHO:[E FORM:movement a DIFFERENT direction command -- `D` draws DOWN, so this reads a "
     "pixel below the start where the `R` row reads one to the right. 15 drawn, "
     "4 blank."),
    # The other nine forms of the command language, each read back with `POINT` as the
    # two rows above are. spec-basic-graphics-g6.md §1 is the surface they come from.
    # The background in SCREEN 2 is 4 and the drawn colour 15 unless a row says
    # otherwise, so 4 and 15 are the two answers every reading below is built out of.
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
    # `X<var>;` and `=<var>;` work. The isolated probe (evidence/drawsubst_probe.py@a5bdd1314,
    # eight cases with a control) shows `XA$;` draws, `XAB$;` draws with a two-letter
    # name, `R=L;` draws, `C=A;R5` reads 7 (the substitution supplying a colour), and
    # both spellings without the `;` raise ERR 5 as spec-basic-graphics-g6.md §147 says.
    # State leaks between batched cases, faithfully to MSX: DRAW's angle and scale
    # persist across programs. `drawkw_i` sets `A1`, and every later row in the batch
    # then draws rotated (evidence/drawleak_probe.py@a5bdd1314: `A1R5`, then a plain `R5` reads
    # 4, then the same `R5` behind an `A0S4` reads 15). So every DRAW row opens with
    # `A0S4` (and `C15` unless it tests the colour).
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
    # The crunch is `sprite on`, not `sprite$(0)=...`: tier_table's WORD regex keeps a
    # trailing `$` (so STR$ and MID$ match), which makes `sprite$(0)="x"` tokenise to
    # SPRITE$ while the kwtable keyword is SPRITE, so such a row reports SUPPORTED and
    # credits nothing. `sprite on` names SPRITE first and is real BASIC besides.
    ("spritekw",  'sprite on',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):A=ASC(SPRITE$(0)):SCREEN0:PRINT"[Z";A;"]"',
     "stored",
     "NOECHO:[Z SUBJECT:SPRITE FORM:pattern-write writes the pattern to VRAM and "
     "reads it back: 255 round-trips, a stub reads 0 and SCREEN 0 raises Illegal "
     "function call"),
    # SPRITE's other half, the trap state. The rows above write a pattern; these three
    # decide whether a collision is delivered, and the only way to see that is the
    # collision trap itself. Same hit as those rows: one solid 8x8 pattern at (100,100)
    # and (104,100).
    # `SPRITE STOP` is not a third behaviour: docs/archive/spec-traps-t4-sprite.md §1.3
    # `G_stop_latch` measured `SPRITE STOP` = `SPRITE OFF` with no latch, so the third
    # row is the disable form sampled twice. It is here anyway: a tree that treated STOP
    # as a no-op would leave the trap enabled, and no OFF row could see that.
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
     "(docs/archive/spec-traps-t4-sprite.md \u00a71.3 `G_stop_latch`). Same 30-frame window as "
     "the row above, for the same reason."),
    # Every `SPRITE$` and `PUT SPRITE` in the file uses sprite 0 (measured across the
    # file), so the pattern-table index is a constant in all of them and an
    # implementation that ignored it would pass.
    # The write order is the discriminator: sprite 3 is written first and sprite 0
    # second, then 3 is read back. Indexed correctly that returns 3's own byte; if the
    # index is discarded both writes land in the same place and the read returns 0's.
    # Writing 0 first would make both answers identical.
    ("spritekw_b", 'sprite$(3)=string$(8,222)',
     'SCREEN2:SPRITE$(3)=STRING$(8,222):SPRITE$(0)=STRING$(8,111):A=ASC(SPRITE$(3)):SCREEN0:PRINT"[Y";A;"]"',
     "stored",
     "NOECHO:[Y the pattern-table INDEX, where every other sprite row uses 0: 222, "
     "sprite 3's OWN byte, MEASURED on both machines before this sentence was "
     "written. An index that were discarded would read 111, the byte sprite 0 was "
     "given afterwards."),
    ("basekw",    'a=base(2)',         'PRINT"[";BASE(2);"]"',               "direct", "FORM:read D-KWDRAIN"),
    # `BASE(n)` is an assignment target too: `ex_base_assign` (basic/field.asm
    # `stmt_table`) is a separate handler from the read selector, like VDP(n), and every
    # existing row reads.
    # Index 5, not 2: BASE(2) is the SCREEN 0 name table and writing it moves the text
    # plane the capture scrapes. BASE(5) belongs to SCREEN 1, which is not on screen
    # here, so the write is observable and harmless. The original value is put back
    # either way.
    ("basekw_b", 'base(5)=6144',
     'V=BASE(5):BASE(5)=&H1800:A=BASE(5):BASE(5)=V:PRINT"[0r";A;"]"',  "stored",
     "NOECHO:[0r FORM:write the ASSIGNMENT form, which has its own handler. "
     "`[0r 6144 ]` -- the value written, read back. An assignment that parsed and "
     "dropped the value leaves the boot default here instead."),

    # --- batch 4e: multi-line words -----------------------------------------
    # `as_stored` splits a `:`-joined line into numbered lines 10/20/..., packing
    # statements greedily into <=34-char bodies, so a "one-line" exec is already a
    # multi-line program; GOSUB/RETURN/READ/RESTORE only need the line numbers worked
    # out. Verified in evidence/kwdrain_multiline.py@a5bdd1314, both machines: `A=0:GOSUB
    # 20:...:END:A=7:RETURN` packs to `10 A=0:GOSUB 20:PRINT...:END` / `20 A=7:RETURN`
    # and answers 7.
    # The control is what makes the RESTORE row mean anything: a single `READ Q` answers
    # 3 and the row answers 6, so the second READ re-read the same DATA, which is true
    # only if RESTORE reset the pointer.
    # `ON` is not here: its two-target form packs badly (the greedy packer swallows both
    # subroutines into line 20), and padding statements to force a boundary would make
    # the row about the packer instead of the keyword.

    # --- batch 4f: error handling -------------------------------------------
    # The error-handling cluster, four keywords off one program: line 10 arms the
    # handler and raises, line 20 reports. Measured on both machines
    # (evidence/kwdrain_errhand.py@a5bdd1314): ERR reads 7 and ERL reads 10, so the row carries
    # the code and the line, not just "something was trapped".
    # RESUME needs its own program, and the packer decides its shape: the greedy split
    # puts the handler alone on line 30 as `RESUME NEXT`, which resumes at the statement
    # after the one that raised, the PRINT on line 20. The row prints only because
    # RESUME returned control.
    # DEFINT's row asserts 1, not 1.7: a DEFINT that parses and does nothing would still
    # print 1.7, so the row sees the coercion rather than the parse.

    # --- batch 4g: words that separate through an error ---------------------
    # Two words separate through an error, which is still a differential. Measured in
    # evidence/kwdrain_misc1.py@a5bdd1314:
    #   MAX bare   -> Syntax error on a real machine, `0` on a stub (an unknown word is just a
    #                 variable), so the row proves MAX is tokenised rather than parsed as a name.
    #   STRIG(5)   -> Illegal function call (the valid range is 0..4), while an undefined array
    #                 STRIG(5) auto-dims and answers 0.
    # Three more do not separate and are left unattributed rather than papered over:
    # LPOS(0) reads 0 and a stub reads 0; LPRINT produced no output on both machines (no
    # printer attached), so neither can be scored from here; LEN(INKEY$) is 0 with no
    # key pressed, which is exactly what a stub returns. INKEY$ needs injected
    # keystrokes, not a cleverer expression.
]
