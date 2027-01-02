- [x] **D-BASICPAR — BASIC at the reference's size, in the reference's places, on MSX1, MSX2, MSX2+ and turbo R**
      🎚️ TIER 2 — Joost's direction since 2026-12-24.
      🤖 **AUTONOMOUS** — in the order of docs/basic-placement.md, agreed 2026-12-24.
      🧭 **JOOST 2026-12-24**: "bring BASIC up to par with the reference, also size wise", with the four generations "together now so we can make proper
        choices for placement and size". A lead in speed over the reference may go for room; never slower than the reference.
      ✅ **MEASURED 2026-12-24**: where the references run each statement and how long it takes (probes/basic/basic_where_probe.py and .out, eight machines),
        and what each part of ours takes (probes/basic/basic_sizes.py and .out). About 46,600 bytes today, 21,300 is the room on MSX1.
      ✅ **STEP 1, PREPARED 2026-12-24**: cbios/ follows C-BIOS 0.36; the BASIC assembles into its MSX2 and MSX2+ main ROMs, every fixed address in
        place (BASIC_ORG per generation).
      ✅ **STEP 1, THE MSX2 MACHINE 2026-12-24**: `zerobas_MSX2_EU` and `zerobas_MSX2_EU_DISK` run this BASIC on C-BIOS's MSX2 BIOS (not shipped);
        our overflow ROM sits in slot 3-3, the disk ROM is the same file on every generation. 986 of 995 keyword rows equal the VG-8020; two differ
        as a real MSX2 does, 5 cannot be judged there, 2 are a fault in the row's own program (they fail the same way on MSX1).
      ✅ **STEP 2, `COLOR`, `SCREEN`, `WIDTH` 2026-12-24**: in C-BIOS's sub-ROM at the published entries on the MSX2 machine, with `SCREEN` 4 to 8,
        interlace, 80 columns and the palette. 227 lines as three real MSX2 and up answer (probes/basic/scrstmt2_probe.py and .out, `scrstmt2-acceptance`).
        `CLMLST` after a `WIDTH` below 14 is now the reference's on MSX1 too.
      ✅ **STEP 2, `VDP()`, `BASE()`, `VPOKE`, `VPEEK` 2026-12-24**: the same way, 339 lines as the three answer (probes/basic/vdpstmt2_probe.py and .out,
        `vdpstmt2-acceptance`). Main's `$520F` and `$5439` are new at their MS-BASIC places, on MSX1 too (evidence/mainentry_probe.py@3934b4f4d and .out).
      ✅ **STEP 2, `SET`, `GET DATE`, `GET TIME` 2026-12-24**: 334 lines as four machines answer (probes/basic/setstmt2_probe.py and .out, `setstmt2-acceptance`).
        Fixed on the way: `CHRGTR` ($4666) gave Z on the character `0`, on MSX1 too; C-BIOS's MSX2 start-up now writes `$D3` to the AV control port and
        AVCSAV, as seven machines do. The prompt comes from the sub-ROM's PROMPT ($0181), so `SET PROMPT` shows.
      ✅ The start uses what `SET` kept: the title and its colour, the password, the screen (`bootset-acceptance`, 41 cases as three machines). The title and
        the password are in C-BIOS's logo ROM, the screen comes from the sub-ROM's SDFSCR and SETSCR; `$7D2F` holds SDFSCR's routine from MSX2 on, so
        the disk ROM uses it too. Fixed on the way, on MSX1 too: a cartridge with a BASIC program starts as on the references, without the key line and, with
        our disk ROM, without the date question, also on a VG-8020 with our disk ROM, where it did not run (`bootorder-acceptance`); H.RUNC comes before
        H.STKE, `RUN 10` does not call it and `DELETE` calls both (`hookorder-acceptance`).
      ✅ `PUT SPRITE` from SCREEN 4, `COLOR SPRITE` and `COLOR SPRITE$` (`sprstmt2-acceptance`); `SPRITE$` in the main ROM through the BIOS;
        the coordinates at `$579C` and `$57AB`, as on nine machines, so `LINE @(x,y)`, `CIRCLE @`, `PAINT @` and `PUT SPRITE n,@` work.
      ✅ `COPY` between the screen, arrays and files (`copystmt2-acceptance`, 398 lines); `$5EA4` finds a whole array with `SUBFLG` = 1, on
        MSX1 too, as nine machines do. Fixed on the way in C-BIOS's file calls (BLTVD): a file that ends before the picture is error 55.
      ✅ Drawing in `SCREEN` 4 to 8 (`drawstmt2-acceptance`, 440 lines): `PSET`, `PRESET`, `LINE`, `PAINT` in the sub-ROM; `POINT` through the BIOS on every
        machine; `CIRCLE` and `DRAW` by the VDP. Fixed on the way, on MSX1 too: a radius line comes instead of the arc's last dot, `CIRCLE` and `DRAW` leave `GXPOS` as the
        reference does and `CIRCLE` reads its default shape from `ASPCT1` and `ASPCT2` (`circgrp1-acceptance`). No slower than the NMS 8250 but for a whole-screen `PAINT`, 1 % (evidence/drawspeed2_probe.out).
      ✅ `CLS`, `KEY` and `BEEP` (`keystmt2-acceptance`, 199 lines): the key line, the ten texts, `BEEP` and the sound reset are the BIOS's on every
        machine, and our overflow ROM's key and beep parts are gone. Fixed on the way, on MSX1 too: an error, `STOP` and a break beep
        (`errbeep-acceptance`, `soundreset-acceptance`), `KEY LIST` prints 16 cells a key (`keylist-acceptance`), and C-BIOS's `CHSNS` follows SHIFT
        (evidence/chsnskey_probe.py@3934b4f4d and .out). `BEEP` sounds what `SET BEEP` chose.
      ✅ **STEP 3, `PSET`, `PRESET`, `LINE`, `CIRCLE` 2026-12-25**: drawn through the BIOS's pixel calls and counted in the published cells, as the VG-8020, NMS 8250
        and FS-A1WSX do (evidence/drawcalls_probe.py@3934b4f4d and .out, probes/basic/circcount_probe.py and .out, `circcount-acceptance`). In overflow/grstmt.asm; about 1,700 bytes became 1,010, and our own copy of `SETC` (125) went.
        None is slower than the reference in SCREEN 2, 3 or 5 (evidence/drawspeed2_probe.out). 
      ✅ **STEP 3, `DRAW` AND `PLAY` 2026-12-25**: one reader for both strings, in overflow/mcl.asm, 2,290 bytes less; 373 strings and 29 full queues as the VG-8020 and NMS 8250
        answer (`mclread-acceptance`, `playwait-acceptance`), PLAY's state in the published voice blocks as they keep it (evidence/vcbstate_probe.py@3934b4f4d and .out). Fixed on the way: a number as plain
        text in an expression is read whole, `1E1` and `&HA` too (`rawnum-acceptance`). `DRAW` takes 0.76 to 0.87 of the reference's time, `PLAY` about a third
        (evidence/drawspeed2_probe.out, evidence/playspeed_probe.py@3934b4f4d and .out).
      ✅ **STEP 3, `PAINT` 2026-12-25**: through `SCANR` and `SCANL`, in the references' own order (`paintorder-acceptance`: 44 pictures, call by call), its state in the
        published cells and its work list on the stack, with the VG-8020's memory limit (probes/basic/paintmem_probe.py and .out). 448 random pictures are the same, the last
        column too. About 1,030 bytes less, and the pixel routines of our own went with it. 0.94 of the reference's time in SCREEN 2, 0.69 to 0.77 in SCREEN 3; there
        `LINE ,,BF` takes a third now, as `NSETCX` sets two blocks at once (evidence/drawspeed2_probe.out).
      ✅ **STEP 3, SPRITES, `VDP(n)`, `BASE(n)` 2026-12-25**: through the BIOS's calls in the references' order (evidence/spritecalls_probe.py@3934b4f4d and .out); the self-made part in the
        overflow ROM's page 0 is gone, with 13 cells of our own, about 620 bytes. 420 cases as the VG-8020 and the NMS 8250 answer (`spritereg-acceptance`). Fixed on the way: `SCREEN ,size` clears
        the sprites, on MSX1 and MSX2; a wrong `VDP` or `BASE` number is refused before the value is read; the colour tables' step is &H40; the start-up logo no longer leaves its own
        position in `GRPACX`. All faster than the references, about 0.7 of their time. The drawing part is done and under its target.
      ✅ **STEP 3, FILES, TAPE AND DEVICES 2026-12-25**: one routine reads a file's name, one opens a file of any kind, and `LOAD`, `MERGE` and `RUN "name"` take their lines
        through the prompt, as the references do (probes/disk/fileflow_probe.py and .out). About 1,850 bytes less in all, seven source files gone. 93 names as three references read them
        (`filename-acceptance`), a `SAVE` that fails (`saveerr-acceptance`). Fixed on the way: a search for a line ends at a higher number (`basicrows-acceptance`); the disk ROM takes the drive
        from H.NULO and raises a failed read itself, so BASIC no longer looks at a disk cell of our own. Left: 4,037 bytes against a target of 2,500; H.GEND and a table of functions
        per device, and `BSAVE` and `BLOAD` through H.NULO. The overflow ROM got its name after it.
      ✅ **STEP 3, RUNNING A PROGRAM 2026-12-25**: a statement's target is found or made once, first, by one routine, and one store takes its address; a statement returns into the
        run loop; `FOR` stores its start through `LET`, as the references do (evidence/progflow_probe.py@3934b4f4d and .out). `READ`'s and `RESUME NEXT`'s searches are in the main ROM beside the
        routine they share, and the four ways into the number reader are one. About 930 bytes less in all. Fixed on the way: `LINE INPUT` with no memory left for its variable is refused
        before the line is typed, as the references do. Left: 5,509 bytes in this part against a target of 3,100.
      ✅ **STEP 3, FUNCTIONS AND `FRE(0)` 2026-12-25**: one reader for the arguments of all functions, and `FRE(0)` is the stack pointer less the end of the variables, as on the
        references (probes/basic/frestack_probe.py and .out, 138 lines, 19 still different and listed; `fnram-acceptance`). A `DEF FN` call takes the reference's stack to the byte. About
        1,450 bytes less.
      ✅ **STEP 3, TYPING A LINE 2026-12-25**: the BIOS's `PINLIN`, `QINLIN` and `INLIN` read every line, in the references' order (evidence/linein_probe.py@3934b4f4d and .out); BASIC's own editor
        and its two RAM cells are gone, about 1,150 bytes. Fixed on the way in C-BIOS's editor: 254 characters, H.INLI, `AUTO`, the column after Enter. Left in typing and listing: 4,605 bytes
        against a target of 2,800.
      ✅ **STEP 3, KEYWORDS, NUMBERS AND `LIST` 2026-12-25**: the tokeniser, the keyword search, the one reader of numbers and `LIST` are in the main ROM, with the references' `DONUM` and
        their hooks (evidence/crunchflow_probe.py@3934b4f4d and .out); the keyword table is packed, and 27 cells of our own are gone. About 2,200 bytes less, and storing or listing a line is
        faster than on the VG-8020 (evidence/listspeed_probe.py@3934b4f4d and .out). Fixed on the way: a long line is listed up to 255 characters, as the references do. Total 31,952 bytes.
      ✅ **STEP 3, STORING LINES, `DELETE`, `RENUM` AND `AUTO` 2026-12-25**: in the main ROM, in the references' order (evidence/linestore_probe.py@3934b4f4d and .out), without a work cell of our own. About
        850 bytes less. Fixed on the way: `DELETE` without numbers removed line 0, and a stored line kept `DEFINT` and its like. Total 31,104 bytes.
      ✅ **STEP 3, THE TEXT OF A NUMBER AND `PRINT USING` 2026-12-25**: one routine for `PRINT`, `STR$` and `PRINT USING`, in the main ROM, with the references' format byte (evidence/pufout_probe.py@3934b4f4d
        and .out); 983 cases agree with the VG-8020 (evidence/usingmany_probe.py@3934b4f4d and .out). About 1,550 bytes less. Total 29,557 bytes.
      ✅ **STEP 3, STRINGS 2026-12-25**: the string space is collected in the main ROM by a plain search, as the VG-8020's times show it does (evidence/gcwalk_probe.py@3934b4f4d and .out). 400 strings take
        11.7 seconds, 15.3 there, 0.65 with the sort that is gone. `FRE("")` and `MID$(...)=` no longer go to the overflow ROM; its page 0 is empty but for its own tests. About 600 bytes less. Total
        28,961 bytes.
      ✅ **STEP 3, `SQR`, `ATN`, `EXP`, `LOG`, `^`, `SIN`, `COS`, `TAN` 2026-12-25**: each is a row of one-byte steps over one polynomial routine, the build the references' calls show
        (evidence/mathcalls_probe.py@3934b4f4d and .out). On average closer to the true value than the VG-8020 (evidence/mathulp_probe.py@3934b4f4d and .out) and faster (evidence/floatspeed_run.out@a5bdd1314). About
        1,000 bytes less. Total 27,955 bytes.
      ✅ **STEP 3, THE ENTRY AND THE END OF A STATEMENT 2026-12-25**: a statement is entered behind its word with CHRGTR's registers and the token in C, reads its text with SYNCHR
        and CHRGTR, and the run loop alone looks at whether it ended (probes/basic/stmtend_probe.py and .out, `stmtend-acceptance`). Fixed on the way: `A=1 B=2` carried out both. `DEFINT` and its
        like are in the main ROM, with two RAM cells of our own less. About 640 bytes less. Total 27,315 bytes.
      ✅ **STEP 3, THE ERROR TEXTS 2026-12-25**: one list in the main ROM and one walk, `H.ERRP` and `H.ERRF` called as on the references, so a handler's own text is printed
        (probes/basic/errtext_probe.py and .out, `errtext-acceptance`). `READ`, `DATA`, `ON ERROR`, `LOCATE` and `SWAP` are files of their own. About 190 bytes less. Total 27,120 bytes.
      ✅ **STEP 3, THE TAPE 2026-12-25**: searched, read and written as on the references, by one module in the main ROM (evidence/tapeskip_probe.out,
        tapeload_probe.out, tapecells2_probe.out; `tapeload-acceptance`). `CLOAD`'s and `CLOAD?`'s ends and the entry of a `BLOAD` with an offset
        are the references' now; `SAVENT`, `SAVEND` and `RUNBNF` hold what they hold there. About 1,040 bytes less. Total 26,077 bytes.
      ✅ **STEP 3, `DEF FN`, ARRAYS, `LINE` AND THE PROMPT 2026-12-25**: a call of a function keeps its formals in `PARM1` and the caller's block on the stack, as on the
        references (evidence/fncall_probe.py@3934b4f4d and .out), so `VARPTR` of a formal and `FRE(0)` in an argument read what they read there; an array reference, `LINE`, `PSET` and
        the prompt have no RAM cells of their own any more (evidence/arrcells_probe.py@a5bdd1314 and .out). About 180 bytes less. Total 25,893 bytes.
      ✅ **STEP 3, NUMBERS AND ARITHMETIC 2026-12-25**: a division works in `DAC` and `ARG`, as the other three do, one loop reads the digits of an integer, and the
        choices `^` makes are in the overflow ROM with its power series. No private cell for a conversion's kind, for the divisor's shifts or for the sign of `\` and
        `MOD`. Division, roots and small conversions gave up part of their lead in speed; every expression measured is still
        faster than on the VG-8020 (evidence/mathspeed_probe.py@a5bdd1314 and .out) but one: `I^3`, 36,600 clocks a pass to its 31,500, and 38,100 before. About 440 bytes less. Total 25,453 bytes.
      ✅ **STEP 3, EXPRESSIONS 2026-12-25**: the text pointer stays in `HL` through a whole expression and waits in `TEMP2` while an operator is looked at, as on the
        references (evidence/evalcell_probe.py@3934b4f4d and .out). The nine maths functions have one entry, the disk ROM's six functions one call, and nothing saves `IX` and `IY`
        for its caller any more. About 660 bytes less.
      ✅ **STEP 3, `INPUT`, `READ` AND `INPUT #` 2026-12-25**: `READ` and the typed `INPUT` are one loop, and one routine reads an item of a file, whatever the device; the text
        stands in `BUF` behind a comma, as on the references (evidence/inputbuf_probe.py@3934b4f4d and .out). Fixed on the way: a file's item of more than 255 characters lost its tail, RETURN
        alone set the variables to 0, and `1E99` was asked again (probes/basic/inputtyped_probe.py and .out, `inputtyped-acceptance`). About 260 bytes less. Total 24,537 bytes.
      ✅ **STEP 3, `FOR`, A FILE'S BYTES, SKIPPED TEXT, `PLAY` AND `DRAW` 2026-12-25**: `FOR` builds its frame on the stack while it reads the statement, as on the references
        (evidence/forbuild_probe.py@3934b4f4d and .out). `INPUT #` takes a byte and gives it back with `H.BAKU` when it is one too many, instead of looking ahead. `REM` and `DATA` are
        run and skipped by the same routine; fixed with it: a colon between quotes in a `DATA` ended it for `RENUM` and for `IF` (`readerl-acceptance`). `DRAW`'s eight directions
        are two and quarter turns. About 210 bytes less. Total 24,327 bytes.
      ✅ **STEP 3, TYPES, NAMES, ERRORS, THE START AND `ON` 2026-12-26**: the type is asked with `rst $28`, as the references offer it (GETYPR); a variable that is looked up is
        its value's address, not its entry's; every error has one place that raises it, and the statements jump there. The start no longer sets what C-BIOS has just set
        (our work area from $F39A to $FD98 is the same at the prompt, on four machines). `ON KEY`, `STRIG`, `STOP`, `SPRITE` and `INTERVAL` read their lines in one loop.
        About 590 bytes less. Total 23,742 bytes.
      ✅ **STEP 4, THE OVERFLOW ROM'S STATEMENTS INTO THE MAIN ROM 2026-12-26**: the maths, `LINE`, `CIRCLE`, `PAINT`, `KEY` and the MSX1's `SCREEN`, `COLOR` and `WIDTH`, cut in
        parts that fit the gaps between the fixed entries. `PRINT #` to `GRP:` goes through the BIOS's `GRPPRT` and `LOCATE` through `POSIT`, as on the references
        (evidence/grpheader_probe.py@3934b4f4d and .out). About 520 bytes less. C-BIOS's start-up and MSX1 screen set-up are 310 bytes
        shorter, which leaves `DRAW` and `PLAY` room; the always-on build switches are gone. Total 23,221 bytes, 1,515 of them in the overflow ROM.
      ✅ **STEP 4, `DRAW` AND `PLAY` INTO THE MAIN ROM, THE OVERFLOW ROM IS GONE 2026-12-26**: 52 parts in the gaps (basic/mcl.asm), placed by an exact search, for
        each build its own. BIOS and BASIC are one 32 KB ROM on MSX1 and MSX2. The call into the overflow ROM, its interrupt entry, its tests, tools and suites
        are gone with it. An error raised while the disk ROM is in page 1 (`MKS$` of a number too large for a single) goes through CALLF, and
        `diskrom-reach-check` follows every entry the disk ROM calls for a way into page 1. About 280 bytes less. Total 22,942 bytes.
        ➡️ Next: the parts over target (running a program, numbers, `PLAY` and `DRAW`).
      ✅ **THE MSX2+ MACHINE 2026-12-26**: `zerobas_MSX2P_JP` and `zerobas_MSX2P_JP_DISK` run the same BASIC on C-BIOS's MSX2+ (not shipped), with `SCREEN` 10 to 12
        and `SET SCROLL` in its sub-ROM: 186 lines as three machines answer (probes/basic/yjkstmt2_probe.py and .out, `yjkstmt2-acceptance`). C-BIOS's MSX2 start-up
        is 97 bytes shorter for it. Fixed on the way, on MSX2 too: a `WIDTH` that stays on its side of 40 columns only clears the text.
      ✅ **THE TURBO R MACHINE 2026-12-26**: `zerobas_MSXTR_JP` and `zerobas_MSXTR_JP_DISK` run the same BASIC on C-BIOS's turbo R (not shipped), and answer the same
        186 lines. Its BIOS is about 500 bytes longer than the MSX2's, so the work of `PCMPLY` and `PCMREC` is in the sub-ROM now (cbios/src/pcm.asm), reached
        from their published entries; `msxtr-acceptance` holds. `DRAW` and `PLAY`'s parts have one layout that fits MSX2, MSX2+ and turbo R.
      ✅ **STEP 3, `^`, SMALLER FUNCTIONS, BLOCKS BESIDE THEIR JUMPS 2026-12-26**: `^` begins with the first power it needs instead of with 1, so no expression
        measured is slower than on the VG-8020 any more (`I^3`: 29,100 clocks a pass to its 31,600; evidence/mathspeed_probe.out@a5bdd1314). `SGN`, `INT` and `FIX` are shorter,
        and a block that is only jumped to stands behind one of its jumps where that fits. 95 bytes less. Total 22,847 bytes.
        The assembler now needs two passes, so its listing has one; `pin-check` takes that (it had stopped measuring, and one expectation was out of date).
        Not done: storing the error texts' repeated words once (about 70 bytes); a program's own H.ERRF handler finds plain text at HL, as on the references.
      ✅ **STEP 3, ONE ROUTINE PER JOB 2026-12-26**: routines that did what another one does are gone: the copies of eight bytes, the two
        16-bit negations, two multiplications, two stack checks, two address checks, `INTERVAL`'s own table search, the start-up's second
        memory set-up, `SWAP`'s exchange loop, and the brackets read by hand where `SYNCHR` reads them. 207 bytes less. Total 22,640 bytes.
        One fault came out of it: a blank between a line number and its comma (`ON 2 GOTO 80 , 70`) was a Syntax error; and
        `STRIG (1) ON` and `MID$ (A$,2)=` were taken where the references report one. `make argspace-acceptance` has the rows,
        recorded on the VG-8020 (probes/basic/blankcomma_measure.bas).
      ✅ **STEP 3, SHARED ENDS 2026-12-26**: the four comparisons (whole numbers, reals, digits, strings) end in one place; a missing
        operand, the address behind a string's length, `#n,` of `PRINT`, `INPUT` and `LINE INPUT`, runs of bytes to the tape and four error
        messages have one routine each. 91 bytes less. Total 22,549 bytes.
        One fault came out of it: `DRAW "C257"` and `DRAW "A256"` were errors, the references use the number's low byte for these two
        letters. `make argspace-acceptance` has 85 strings for `DRAW` and `PLAY` at and past their limits, recorded on the VG-8020 and
        equal on the NMS 8250 (probes/basic/mclrange_measure.bas).
      ✅ **EXP AS THE REFERENCES 2026-12-26** (Joost: follow the reference): a negative argument whose result lies between 1E-129 and
        1E-65, or one from -75454 down, is `Overflow`. 8 bytes more, with an unreachable ending removed. Total 22,557 bytes.
      ➡️ BASIC fits on every machine, so it does not have to become smaller. What is left is in the plan for the release,
        [`docs/archive/basic-release-plan.md`](../../docs/archive/basic-release-plan.md).
      ➡️ Step 2 is done; `KEY(n)`'s traps are the same on all generations ([`keytrap_probe.out`](../../evidence/keytrap_probe.out)). The turbo R's `CALL PAUSE`, `CALL PCMPLY` and `CALL PCMREC`
        belong to the MSX-MUSIC ROM (evidence/basic_where_turbor.out), so they take no room here;
        C-BIOS's music ROM does not have them yet.
      ✅ **CLOSED 2026-12-29**: BASIC fits on every generation; the turbo R's `PAUSE` and PCM statements were the last.
