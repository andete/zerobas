- [x] **D-LOADERBASIC — Study: a small BASIC inside C-BIOS's own main ROM, grown in steps from there**
      🎚️ TIER 2 — a study: no code changes; what it finds goes to Joost before anything is built.
      🤖 **AUTONOMOUS** — picked up again, Joost 2026-12-23: "back on the basic track ?".
      🧭 **JOOST 2026-12-22**: "How could we slowly and space efficiently introduce basic to C-BIOS?", and on a first step that runs
        saved programs: "If step one does not fit in 16k I'd be highly dissapointed knowing that bios+basic fits in 32k on a real
        system". His ruling that BASIC is not ready for C-BIOS stands: it is built and judged in zerobas first.
      The room: C-BIOS's main ROM has all of $4000-$7FFF free on every generation (16 KB), and 4 to 5 KB in pieces below it.
      The route: (1) run saved programs, no new ROM; (2) the prompt; (3) the whole language with an optional second ROM;
        (4) the MSX2 statements. One source, smaller builds of it. What a loader needs goes in the main ROM, the rest in the second.
      📏 2026-12-22, label spans per source file in today's ROMs (approximate): BASIC is about 22 KB in the main ROM and 32 KB in the
        sub-ROM. The largest: graphics 5.9 KB, float and its functions 7.9 KB, strings and heap 5.0 KB, PLAY's parser 2.5 KB.
      ➡️ The study: (a) which statements and functions the disk collection's BASIC programs run on the way to starting (names and counts
        only, no listing; the collection's place is never written here); (b) the bytes each needs with everything it calls, from our
        symbols; (c) what of that is glue between ROMs or a second copy, and falls away when it lives in one ROM; (d) the answer: does
        step 1 fit in 16 KB, and if not, which routines are larger than the job needs.
      📏 **THE STUDY, 2026-12-22** ([`loaderbasic_study.md`](../../evidence/loaderbasic_study.md)): our code for an ASSUMED loader set is 24.0 KB; about 21.7
        without what one ROM or a loader does not need; about 18.6 estimated after smaller designs per area; 16.3 KB is free at $4000. Not
        done: (a) on the disk collection (its location was not given).
      🧭 **JOOST 2026-12-22**: "some of the largest savings we found in the disk rom was by looking for functional synergies." So the next pass
        goes by JOB across the areas, not area by area, before any redesign.
      📏 First look, sizes from the symbols, code of the first three read; the sizes are what the group takes today, not what is saved:
        - Find or visit a variable: 467 B in 11 routines. fn_shadow_find, scv_find and ary_find compare the same name / name / type header; the
          garbage collector walks the same tables with walkers of its own.
        - Copy part of a string to a new one: 700 B in 13 routines; she_slice, she_slice_new and she_slice_ofs differ in where the source is.
        - HEX$ / OCT$ / BIN$: 250 B, three digit builders for one job, a shift by 4, 3 or 1 bits.
        - Make room for a variable: 547 B; scalars and arrays each have their own.
        - Parse a target and store into it: 447 B, with LET, READ / INPUT, FOR and arrays apart.
      ➡️ Per job: how the reference does it (its variable table's layout is published), one routine that serves all callers, what it deletes,
        what it costs in speed. The list goes to Joost before code changes.
      📏 **THE PASS BY JOB, 2026-12-22** ([`loaderbasic_synergy.md`](../../evidence/loaderbasic_synergy.md)): 20 jobs ranked. Loader set about 17.0 KB (16.0 to 18.6),
        estimated, against 16,315 B at $4000 and 20,330 B or more with the pieces below it. The full BASIC would gain about 4 KB. Waits
        for Joost's decisions listed there before any code change.
      🧭 **JOOST 2026-12-22**: room below $4000: he assumes the real ROM does the same. It does, by PUBLISHED addresses (MSX2 Technical Handbook
        App. 2): the math-pack entries run from $268C / $269A to $3425 and on, so BASIC starts at or below $268C: at least 22.9 KB
        up to $7FFF. A slower loader: NO, "I'd rather spend time finding a simpler and faster solution instead": the simple collector (550 B) and
        the plain NEXT (330 B) leave the total until such a design is found. Open with him: raising errors at once, one evaluator,
        packed numbers (he asked what the reference does).
      🧭 **JOOST 2026-12-22, placement**: "placement below 4000 can have strategic advantage for e.g. a disk rom". The disk ROM and our sub-ROM both
        run in $4000-$7FFF, so only code below $4000 stays callable beside them (the sub-ROM calls main at 122 places today). So the room
        below goes FIRST to routines those two share with BASIC (numbers, strings, variable lookup), not to what is left over.
        Limit: under MSX-DOS page 0 is RAM, so this holds only while BASIC runs.
      🧭 **JOOST 2026-12-22, the rest**: errors raised at once: "If this is what reference does it makes sense we match it, esp if it gains
        space"; one evaluator, after strings and variables: "Yes"; packed numbers, last: "Yes, we need to do this as welll"; BASIC's own error
        numbers from the start, no internal codes: "A good fix". Order: errors at once, strings, variables, one evaluator, packed numbers.
        Each step goes into the full BASIC first and is tested there.
      📏 **STEP 1, errors at once, 2026-12-22**: the waiting-error cell, its internal codes, their table and every check are gone.
      📏 **STEP 2, strings: how the VG-8020 does it** ([`strpeak_run.out`](../../evidence/strpeak_run.out), the longest string per operation in a pool of 200 bytes,
        53 operations): every operation builds its result as a NEW string while its operands are live, then lets the temporary
        operands go. `LEFT$` of a temporary, and the first `+` after one, take a second copy; a comparison copies no variable.
        Ours differs in 12 rows: 9 save space the reference does not (cut in place, grow in place), 3 copy variables before comparing
        (`IF A$=B$` can answer Out of string space where the VG-8020 has room).
      ➡️ So the simpler design is also the faithful one: hold the operand (a scalar as it is, an element by its offset, a temporary as it
        is), allocate the result, find the source again, copy, release. One "find the source" for cut, join and compare; she_slice's move in
        place, sap_try_extend and the comparison's copies go.
      ✅ **STEP 2, built 2026-12-22**: every operation makes one new string from its operands where they are.
        - *Hold* (`str_hold` / `str_resolve`, [`basic/str-engine.asm`](../../basic/str-engine.asm)): what must survive another evaluation is one
          word, a descriptor's address or an array element's distance from ARYTAB. Only a literal takes a temporary slot, pointing at the
          program text.
        - *Make*: one cut (`LEFT$`, `RIGHT$`, `MID$`), one join (`+`), one store, all allocating through `sh_body` in
          `sub/strheap.asm`. In-place growing and cutting, and three of the four ways to append, are gone.
        - Result: all 53 rows EQUAL to the VG-8020; `LEFT$(5,2)` and its kin are Type mismatch at once; `FOR I%=1 TO "A"` with no string
          space is Type mismatch, as there. Sub-ROM page 0 free 185 -> 726 B; main page 1's pads 483 -> 632 B.
        - Left: `LEFT$(A$=A$,1)` is Syntax error here and Type mismatch there; nested literals take one level more than there (D-TEMPD10).
        - Gate: `make strpeak-acceptance`, the 53 rows against the VG-8020's recorded answers (13 s).
      📏 **STEP 3, variables: how the VG-8020 stores them** (a BASIC program PEEKing its own VARTAB..STREND):
        - a scalar is `type, name, name, value`; an array is `type, name, name, length (2), dimensions, sizes with the LAST dimension first,
          data`. The type is the size in bytes: 2, 3 (string), 4, 8. No end marker: ARYTAB and STREND bound the two parts.
        - `I=258` 2 49 0 2 1; `E$="hey"` 3 45 0 3 35 80; `DIM A%(2)` 2 41 0 9 0 1 3 0 + 6; `DIM B!(1,2)` 4 42 0 1D 0 2 3 0 2 0 + 24.
        - Ours: every entry is as long, but `name, name, type`; a string is type 1; an array holds its total length and its highest
          subscripts, FIRST dimension first. So `PEEK(VARPTR(A)-3)`, the documented way to a variable's type, reads a letter here.
      🧩 **STEP 3, the design** (nothing built yet): take the VG-8020's layout, because it is what makes the code small.
        - Type = size: elsize_from_type and the string special cases go; DEFTBL and VALTYP already use 3.
        - Subscripts are pushed first to last and the sizes lie last to first, so the element's place is one loop,
          `place = place * size + subscript`, one multiply per dimension (ours: two, and a frame of 6 bytes).
        - One search for scalars, arrays and DEF FN arguments: compare 3 bytes, step by the size or by the length. It replaces scv_find,
          ary_find, fn_shadow_find, basic/varfind.asm, the array walk in basic/files.asm and PLAY's own.
        - One "make room": open a hole of n bytes at an address, or raise Out of memory. A scalar opens it at ARYTAB, an array at STREND.
        - STREND is already stored: nothing walks the arrays to find their end (strheap_aryend, 6 callers).
        - Gate to make: the table's bytes for a set of programs against the VG-8020's recorded ones.
      ✅ **STEP 3, built 2026-12-23**: the VG-8020's table, byte for byte.
        - *Find*: one search ([`basic/varwalk.inc`](../../basic/varwalk.inc)) for simple variables, arrays and FN arguments, assembled in both ROMs.
        - *Make room*: one routine (`var_room`), one reserve of 110 bytes under the stack. It gives both of the VG-8020's edges to the byte:
          `DIM` as a statement and an array made inside 0 / 5 / 15 / 30 parentheses.
        - *Use an element*: `place = place * size + subscript`, for LET, READ, NEXT, VARPTR and PLAY alike.
        - Gone: the array engine in the sub-ROM and its parameter block, the fast path beside it, the end marker, the stored copy of STREND.
        - Room: sub-ROM page 0 free 734 -> 2004 B, the low region 98 -> 191 B, main page 1's pads 655 -> 600 B.
        - Gate: `make vartab-acceptance`, 57 programs against the VG-8020's recorded table;
          [`tests/test_arrays.py`](../../tests/test_arrays.py), random sequences against a model in Python.
      ➡️ **NEXT: STEP 4, one evaluator.**
      📏 **STEP 4, one evaluator: how the VG-8020 does it, 2026-12-23** (about 170 expressions mixing strings and numbers, by typed BASIC):
        - An operand is worked out once and carries its type; only then does anything ask whether it fits.
        - A string on the left of any operator but `+` and a comparison is Type mismatch BEFORE the right side is looked at
          (`"A"*(1/0)`, `"A" AND 1/0`).
        - A string `+` takes ONE operand and joins at once, so `"A"+1/0` is Type mismatch; `1/0+"A"` is Division by zero.
        - A comparison works out its whole right side first: `"A"=1/0` is Division by zero, `"A"="B"-1` Type mismatch.
        - `LEN("A"="B")`, `LEFT$(A$=A$,1)`, `V$="A"="A"` are Type mismatch; `(A$` without its `)` is Syntax error.
        - Ours, by trying each operand as a string and then again as a number: 16 of 121 differ in PRINT, 18 in `V=`, 40 in `V$=`.
      🧩 **STEP 4, the design**:
        - `ev_f` works out every kind of operand and leaves its type in VALTYP (2 / 3 / 4 / 8), a string as STRPTR. The string-only chain
          (`str_eval_one`), its trying and declining, and the second pass over the same text go: 35 callers.
        - The operator loop takes strings in two places: `+` joins at once, a comparison keeps the left string (`str_hold`) as its frame.
          Every other operator, and the conversion to an integer, refuse type 3.
        - `eval` = a number or Type mismatch; `str_eval` = a string or Type mismatch; `eval_any` = either, for PRINT, FN, USR, FRE, POS, FRMEVL.
        - Then USR runs once by itself: its cache of the last result goes. PRINT's look-ahead for an operator after a string goes too.
        - Gate to make: those expressions in PRINT, `V=` and `V$=` against the VG-8020's recorded answers.
      ✅ **STEP 4, built 2026-12-23**: one evaluator, every operand worked out once, its type with it.
        - *One table* (`ev_optab`, [`basic/str-engine.asm`](../../basic/str-engine.asm)): 48 functions and 17 other operand tokens go
          straight to their routine. It replaces some 45 compare-and-jump pairs, two search tables and the string-only chain.
        - *NOT* is an operand like any other; the operator loop's own copy is gone. It holds 6 bytes of stack each, as on the VG-8020.
        - *Comparing strings* is a short loop in the main ROM instead of a call into the sub-ROM.
        - Gone: trying an operand as a string first, reading the text a second time, USR's stored result, PRINT's look-ahead.
        - Result: all 516 rows EQUAL to the VG-8020 (before: 95 differed). 1,240 source lines fewer; page 1 gained about 600 B on 2026-12-23.
        - Ticks for 300 rounds, VG-8020 / before / now: `X=(((B)))` 43/57/37, `IF B$="Q"` 36/38/33, `IF INKEY$="A"` 33/46/42,
          `X=FNA(2)` 107/158/144, `X=PEEK(1)` 39/54/50, `A$=CHR$(65)` 35/54/54, `A$=B$+C$` 45/64/67.
        - Left: making a string (`CHR$`, `LEFT$`, `+`) takes about 1.5 times the VG-8020's time; each asks the sub-ROM for room.
        - Gate: `make evalmix-acceptance`, the 516 rows against the VG-8020's recorded answers (25 s).
      ➡️ **NEXT: STEP 5, packed numbers.**
      📏 **STEP 5, packed numbers: where we stand, 2026-12-23** ([`floatspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/floatspeed_run.out), ticks for 100 rounds,
        VG-8020 / zerobas):
        - level or better: `X=D` 8/7, `1/3` 93/84 (division already works on packed digits), `STR$` 23/22, `D>E` 18/20.
        - behind: `D+E` 15/20, `S!*T!` 31/42, `D*E` 49/112. The double multiply is what makes `EXP` 463/1360, `ATN` 591/1367,
          `RND` 48/108 and `D^.5` 1144/2117 slow.
        - Ours unpacks both operands to 18-byte records, one digit per byte, and packs the result again after every operation.
        - The reference: the published work area has DAC and ARG packed, and room for a table of multiples of one operand (HOLD8, HOLD2,
          HOLD). So a digit of the multiplier costs a few packed additions, not 14 digit products.
      ➡️ **Order**: multiply on packed digits first, inside `fp_mul` (it can be compared with the old one on random operands, digit for
        digit); then add and subtract; then the records themselves, so that nothing is unpacked any more.
      ✅ **The multiply, built 2026-12-23**: `mul_digits` (basic/dacmath.asm) on packed digits, 14 x 14 digits in 19,326 T instead
        of 66,390 (now `tests/test_dacmath.py`); `RND` uses the same routine for its low 14 digits instead of a multiply of its own
        (2026-12-23: 256 B less code in the sub-ROM). In ticks per 100 rounds, VG-8020 / before / now: `D*E` 49/112/44, `S!*T!` 31/42/30,
        `RND` 48/108/43, `SIN` 73/474/249, `EXP` 463/1360/635, `LOG` 654/747/416, `ATN` 591/1367/689, `SQR` 683/933/802,
        `D^.5` 1144/2117/1047. Behind still: add and subtract (15/20), `SIN`, `EXP`, `ATN`, `SQR`.
      ✅ **Add, subtract, divide, compare and the records, built 2026-12-23** (basic/dacmath.asm, sub/fp_*.asm;
        [`docs/mathpack.md`](../../docs/mathpack.md)). Every operation is `DAC` := `DAC` op `ARG` on the published packed pair. The 18-byte
        unpacked records are gone, and so is the save and restore around the maths functions; no new RAM. `SQR` is a new digit-by-digit
        routine and is correctly rounded for every argument.
        - Speed ([`floatspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/floatspeed_run.out), ticks per 100 rounds, VG-8020 / before / now): `D+E` 15/20/15,
          `D*E` 49/44/38, `1/3` 93/84/80, `SQR` 683/802/89, `SIN` 73/249/71, `EXP` 463/635/429, `LOG` 654/416/290, `ATN` 591/689/483,
          `D^.5` 1144/1047/702, `RND` 48/43/36. Every measured row is now at the VG-8020's time or below, within one tick.
        - Room (2026-12-23): 397 B less in the main ROM, 2132 B less in the sub-ROM.
        - By the way: `CSNG` and `CDBL` of a zero that keeps digit bytes now match the VG-8020 (D-CONVZERO closed).
      ✅ **Making strings in the main ROM, built 2026-12-23** ([`basic/strmake.asm`](../../basic/strmake.asm)): make room, take a
        piece, join, store. Each used to be a call into the sub-ROM; now only a full string space goes there, to collect garbage.
        `HEX$`, `OCT$` and `BIN$` are one digit loop instead of three builders.
        - Ticks for 300 rounds, VG-8020 / before / now: `A$=CHR$(65)` 35/53/33, `A$=B$+C$` 45/66/45, `A$=LEFT$(B$,1)` 48/65/45,
          `A$=MID$(B$,2,1)` 57/70/50, `A$=STRING$(5,65)` 47/58/39, `A$=INKEY$` 23/35/26, `A$=FNA$(B$)` 87/150/117.
        - Room (2026-12-23): 234 B more in the main ROM, 618 B less in the sub-ROM. For a loader BASIC, which has to bring these
          routines along anyway, that is a gain.
        - Behind still: `DEF FN` (`X=FNA(2)` 107/128) and `INSTR` (56/62).
      📏 **THE SIZE AGAIN, 2026-12-23** ([`loaderbasic_resize.md`](../../evidence/loaderbasic_resize.md)): the same assumed loader set is about 17.1 KB in one
        ROM (about 21.75 KB at the same stage on 2026-12-22), against 16,315 B at $4000 and 20,330 B or more with the pieces below it. It
        fits with the pieces; for $4000 alone about 0.8 KB is still too much.
      ✅ **FOR and NEXT, built 2026-12-23** ([`basic/program.asm`](../../basic/program.asm), [`basic/fat.asm`](../../basic/fat.asm)). The VG-8020's frame
        (read from its stack: a pointer to the value, the step's sign, step and limit in one of two kinds) shows the simple way: convert
        once, at the FOR. NEXT has two arms instead of four paths. 565 B less in the main ROM (2026-12-23), five differences closed
        (D-FORINTLIM, D-FORSTEP0, D-FORCOMMA, D-NEXTFRAME, D-NEXTCREATE), and loops with fractions or above 32767 twice as fast.
        `+ - *` lost their detour for real numbers that are whole: packed digits are as fast without it.
      ✅ **An integer only where one is wanted, built 2026-12-23**. Every operation on real numbers also worked out DE, its value as an
        integer, and 0 without an error when it did not fit. Now a statement or function converts its own argument, through one of
        three checked routines: byte, integer, address. A channel number is a byte, so its own evaluator and range test are gone.
        - 23 of 68 measured rows were wrong and are right now, all for the same reason: `CLOSE #70000` closed every file,
          `COLOR 70000` was accepted, `BSAVE` with 70000 hung; both references say Overflow.
        - 41 B less in the main ROM (2026-12-23). Ticks for 1000 passes, VG-8020 / before / now: default 77/69/57, single precision
          66/74/62, `STEP .5` 82/73/62, nested 100/97/93. Every loop measured is now faster than the VG-8020's.
      📏 **Size after both, 2026-12-23**: about 16.5 KB in one ROM (17.15 KB before), so about 0.2 KB more than $4000 holds alone. Counted as in
        [`loaderbasic_resize.md`](../../evidence/loaderbasic_resize.md); filler in the middle of a routine is taken off by the script now.
      ✅ **Program flow, built 2026-12-23** ([`basic/program.asm`](../../basic/program.asm)): every jump ends in one place, `go_stmt`.
        `GOTO`, `GOSUB`, a trap and an error handler enter it at a line's start, `RETURN`, `NEXT`, `RESUME` and `CONT` inside a line. The
        three cells that carried a pending jump back to the run loop are gone, and `ON` counts its list in one loop. Setting SAVTXT,
        DIRECTF and CURLIN is one routine instead of two.
        - Speed ([`flowspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/flowspeed_run.out), ticks, VG-8020 / before / now): `NEXT I%` 82/93/91, `GOTO` 111/91/88,
          `GOSUB` 29/39/35, `GOSUB` over 32 lines 22/48/45, `READ` 89/122/122. No row is slower than before.
        - 62 live suites pass. (An earlier note here said 52; five of those names were no suites and tested nothing.)
      📏 **Size, 2026-12-23**: about 16,316 B in one ROM (16,532 before), against 16,315 at $4000. Still computed for an assumed set, not built.
      ✅ **`READ`, `VAL`, jumps and the string collector, built 2026-12-23**: a number is read where it stands in the program, a taken jump
        keeps its line's address (D-LINEPTR, D-READNUM), the collector sorts in place. The computed size went to 16,123 B.
      📏 **THE SMALL ROM RUNS, 2026-12-23** ([`loaderbasic_rom.md`](../../evidence/loaderbasic_rom.md)): a prototype made from the same source files,
        15,931 B with everything it needs, against 16,384 B at $4000. It runs on the C-BIOS MSX1 image without BASIC, and calls only
        published BIOS entries. 18 of 18 test programs print the same as on the full BASIC, apart from an error as a number and no
        prompt. No row is slower than the full BASIC.
        - Found on the way and fixed: a `READ` past the last item searched the variables for a `DATA`, and could find one.
        - Not there yet: anything with a disk. A disk ROM enters BASIC at fixed addresses, which the small ROM has to hold.
      ✅ **IN THE TREE, 2026-12-23**: `make loader` ([`tools/loader_rom.py`](https://github.com/andete/zerobas/blob/f6c8f8422/tools/loader_rom.py), [`loader/pieces.asm`](https://github.com/andete/zerobas/blob/f6c8f8422/loader/pieces.asm)) makes the small ROM from the same
        sources: 15,265 B with the fixed addresses a disk ROM enters, 1,119 B free at $4000. It starts `AUTOEXEC.BAS`, and `RUN`,
        `LOAD` and `BLOAD` work from disk. Gate: `make loader-acceptance`, 29 programs (18 in a cartridge, 9 on disk, 2 that must give
        error 2) against the full BASIC.
      📏 What fits in the rest, 2026-12-23 ([`loaderbasic_rom.md`](../../evidence/loaderbasic_rom.md)): `TIME=`, `SOUND`, `STRIG()`, `SPC`, `TAB`, `VARPTR`, `VDP()`, `INSTR` and the
        number conversions add 504 B together. Too large beside them: the maths functions 2,481 B with `^`, `INPUT` 2,275 B,
        `PLAY` 2,471 B. No row is slower than on the full BASIC.
      ✅ **`FN`, built 2026-12-23** ([`basic/deffn.asm`](../../basic/deffn.asm)): a call runs in the main ROM alone. It was a conversation with the
        second ROM, several crossings per call. The running call's block is saved on the machine stack and linked, as the published
        `PRMSTK` describes. This replaces the ruling of 2026-09-11 (the frame pool); Joost 2026-12-23: "Yes".
        - Ticks for 300 rounds, VG-8020 / before / now: `FNA(2)` 96/112/62, `FNC(1,2,3)` 219/209/130, `FNA$(B$)` 95/119/72, nested
          158/205/105 (again on the final build: [`fnspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fnspeed_run.out)).
        - Room (2026-12-23): 708 B less in the sub-ROM, about 180 B more in the main ROM. In the small ROM `DEF FN` costs 481 B
          instead of 991, so it fits beside the list above (985 B together, of 1,123 free).
      ✅ **`INSTR`, built 2026-12-23** (`instr_search`, [`basic/str-engine.asm`](../../basic/str-engine.asm)): the search is in the main ROM and lets the Z80's
        `CPIR` find the first character. Ticks for 300 rounds, VG-8020 / before / now: one letter in 11 characters 65/65/50, the last of
        201 characters 168/276/76, not there 58/67/47. The worst case, `"AB"` behind 200 times `A`, is 222/321/239, still 8 % behind
        ([`instrspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/instrspeed_run.out), the final build). 4,000 random searches agree with Python's (`tests/test_str_fn.py`).
      ✅ **`GOSUB` and `NEXT I%`, built 2026-12-23** ([`basic/program.asm`](../../basic/program.asm)): `GOSUB` moved the machine stack to make room for its
        frame, and the jump after it threw that stack away. Now the frame is pushed where the new stack starts; an event trap does the
        same. `NEXT I%` and `READ` read the variable's name once instead of twice. Ticks, VG-8020 / before / now: `NEXT I%` 82/91/79,
        nested loops 80/84/75, `GOSUB` 29/33/28, `ON GOSUB` 34/32/28 ([`flowspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/flowspeed_run.out)). `READ` follows below.
      ✅ **`READ`, built 2026-12-23** (`sub/readdata.asm`): it searched for the next `DATA` right after each item. Now it searches when the
        next item is wanted, and `DATPTR` and `DATLIN` are its whole state, with the VG-8020's contents in all 18 rows read
        ([`datlin_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/datlin_run.out)). Two private cells are free. `READ` with `RESTORE` takes 82 ticks (VG-8020 89, before 103): no row of
        program flow is behind the VG-8020 any more ([`flowspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/flowspeed_run.out)). 60 integers in a row are 37 against 35
        ([`readspeed_run.out`](../../evidence/readspeed_run.out)).
        - Found by measuring first: after an error in `READ`, the next `READ` went on from the wrong item in 6 of 6 cases. The
          VG-8020 stores the position when the statement ends. Gate: `make readerl-acceptance`, seven rows added.
      📏 **THE COLLECTION COUNTED, 2026-12-23** (names and counts only): 574 different BASIC programs, each checked for words the small
        ROM lacks. A count of words, not a run; programs saved as text on tape (about 1,070 files) are not in it.
        - Programs with every word present, now / with `VDP()` `VDP()=` `STRIG()` `CALL` `FILES` `INPUT$` / with `COPY` too: `AUTOEXEC.BAS`
          (32) 21/25/28, disk programs with `BLOAD` (80) 46/57/61, tape programs with `BLOAD` (62) 19/20/20.
        - The earlier list (`SOUND`, `SPC`, `TAB`, `INSTR`, the conversions ...) helps one program. The tape programs are mostly whole games
          (drawing, `PLAY`, sprites, `OPEN`): those need the full BASIC.
        - Cost, measured by building: `CALL` 0 B, `STRIG()` 7, `COPY` 19, `FILES` 22, `VDP()` 88, `INPUT$` 366; `VDP()=` about 4,700 B through the
          shared drawing entry, so it needs a direct path to the register write.
      🧭 **JOOST 2026-12-23**: "yes, add the seven words and push when green".
      ✅ **THE SEVEN WORDS, 2026-12-23** ([`loaderbasic_rom.md`](../../evidence/loaderbasic_rom.md)): 15,727 B, 657 free. `TRON` and `STOP ON` are out.
        `VDP()=` has a direct path to the register write. The disk ROM's `FRMEVL`, `FRESTR` and `CHRGTR` addresses are in the ROM:
        without them `COPY` and `FILES "name"` gave error 9. Gate: 39 programs against the full BASIC.
      ✅ **THE COLLECTION RUN, 2026-12-23** ([`loaderbasic_rom.md`](../../evidence/loaderbasic_rom.md)): of 144 disks 55 run BASIC, and 43 of those do the same on the
        small one. Of the 12 others 8 are MSX2 programs or restart on the CF-3300 too, 1 is saved as text, 2 miss `FRE` or `ON STOP
        GOSUB`, and 1 entered `RUN` at `$73AC`: added, with five more addresses games enter. 15,798 B, 586 free.
      🧭 **JOOST 2026-12-23**: "yes, add them and push when green" (`FRE`, `ON STOP GOSUB`, `STOP ON`).
      ✅ **`FRE`, `ON STOP GOSUB`, `STOP ON`, 2026-12-23**: 16,291 B, 93 free. 493 B together, not the 262 first estimated: starting a trap's
        handler was not counted. All three disks go on to the line the full BASIC reaches. Gate: 44 programs.
      ✅ **ANOTHER DISK ROM, 2026-12-23**: programs start with five makers' disk ROMs; `BLOAD`, `COPY` and `FILES` do not work with them yet
        (D-DISKROMENTRIES).
      ✅ **REAL DISK ROMS, COMPLETE (2026-12-23)**: both BASICs give the reference's screens with the disk ROMs of five machines, the
        small one in 16,361 bytes, 23 free. The seven entries cost 122 bytes; 127 came back by sharing: one drive-letter parse, one
        way to open file 0, each error number raised in one place, and no code that is only there for an address in the full ROM.
      ✅ **THE COLLECTION WITH A REAL DISK ROM, 2026-12-23**: of the same 55 disks about 40 reach the same place on MS-BASIC, the full BASIC and
        the small one. About 12 differ between MS-BASIC and the full BASIC already (D-REALDISKPROGS).
      ✅ The builder keeps one of two equal routines (39 bytes): 16,347 bytes, 37 free.
      ✅ **THE CARTRIDGE SCAN IS C-BIOS'S OWN (D-CARTSCAN)**: 16,195 bytes, 189 free. It uses two routines of C-BIOS's main ROM, at the same
        address in its four MSX1 variants, so one small ROM fits all four.
      🧭 **JOOST 2026-12-23**: "yes" to waiting with the C-BIOS decision until the cartridge bug and the disks that differ are done; and
        only for the MSX1 variants for now. Before it is shown: run it on the general, BR and JP variants too (only EU so far).
      ✅ **ALL FOUR MSX1 VARIANTS OF C-BIOS, 2026-12-23**: 44 programs on EU, general, BR and JP, 176 runs, none differs, and the start screen
        with a disk ROM. One ROM serves all four. On the Japanese one it started in SCREEN 0; now SCREEN 1 and 39 columns for SCREEN 0, as on the
        CF-3300, chosen by C-BIOS's own country byte at `$002B`. 16,223 bytes, 161 free.
        - The disks that differed (D-REALDISKPROGS) are explained: none is a fault of the BASIC.
      📏 **THE PROMPT (STEP 2), MEASURED 2026-12-23** by building it, not run yet. Error numbers, no texts. `now` is 16,223 bytes:
        - the prompt, the line editor, typed and stored lines, the tokeniser: 20,645 (4,422 more)
        - with `LIST` too: 21,916 (5,693 more); `CONT` is 12 more. The table of all words is about 1,200 of it, shared by both.
        - Room: 161 at $4000 and 5,360 below it, free in all four MSX1 variants of C-BIOS (six gaps, 160 to 1,907 bytes). So prompt and
          `LIST` are 172 bytes short of fitting in the 32 KB, before any saving and before what the split over six gaps costs.
      ✅ **Step 2 is built, 2026-12-24** (`tools/loader_rom.py --prompt`, [`loader/prompt.asm`](https://github.com/andete/zerobas/blob/f6c8f8422/loader/prompt.asm),
        `make loader-prompt`): prompt, typed and stored lines, `LIST`, `CONT` and CTRL+STOP. A second output of the same tool; the version
        without a prompt is the same bytes as before. 16,325 bytes at $4000 and 4,788 in the gaps below it, 565 left there.
        - Tests: `make loaderprompt-acceptance`, the 44 loader programs and 22 typed sessions on the four MSX1 variants (264 runs, 0 differ),
          and `make realdisk-acceptance` runs it with the real disk ROMs.
        - C-BIOS's own `INLIN` reads the line, which saves 1,054 bytes. It needs CTRL+STOP let go first (`BREAKX`).
        - One `pchar`, `print_string`, `div10`, `ln_div_entry` and `is_letter`; `LIST` prints straight away, without the window.
        - Below $4000 are the prompt's own routines, `DEFINT`'s and a few small helpers; code runs as fast there.
        - The error texts, 647 bytes: the 34 of the main ROM in one list in code order, a text's last letter marked, so no table of
          addresses. The disk ROM's own come through `H.ERRP`. The version without a prompt keeps its numbers.
        - Not yet: the tokeniser's and the lister's keyword walks shared.
        - `DELETE` is in since 2026-12-24 (Joost: useful; `RENUM` and `AUTO` are highly unlikely in a loader, so they stay out and give
          error 2). Three typed sessions test it. 153 bytes are free at $4000 and 272 below it.
      For C-BIOS, with the BASIC itself and not before (Joost 2026-12-24: 0.36 comes without a BASIC): the switch `WITH_BASIC` in
      cbios/src/main.asm, which leaves out the "Init ROM in slot" lines.
      🧭 **JOOST 2026-12-24**: "while the small basic is interesting as an experiment, I don't think it is interesting enough to put in C-BIOS." It stays
        a test build here; the way forward is the whole BASIC, at the reference's size, on every generation (docs/basic-placement.md).
