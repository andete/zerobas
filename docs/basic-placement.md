# BASIC on every generation: where each part goes, and how big it may be

Joost, 2026-12-24: bring BASIC up to par with the reference, "also size wise", and "consider msx1, msx2, msx2+ and turbo-r
together now so we can make proper choices for placement and size". This page is the proposal for that. The measurements
are facts; **the targets are proposals, to be decided before code changes**.

## The room

| | MSX1 | MSX2 and up |
|---|---|---|
| Main ROM, BIOS and BASIC | 32 KB | 32 KB |
| Free for BASIC beside C-BIOS's BIOS | about 21.7 KB | about 21 KB (turbo R 20.5) |
| Sub-ROM | none | 16 KB, about 8 KB free beside C-BIOS's part |

Ours fits since 2026-12-26: BIOS and BASIC are one 32 KB ROM, as on a real machine. When this began BASIC was 46.6 KB, more than half of it in an
overflow ROM of our own, which no real MSX1 has.

## Where the references run each statement

[basic_where_probe.py](../probes/basic/basic_where_probe.py) runs 189 statements, in several screen modes, on a VG-8020 and on six machines
from MSX2 to turbo R: NMS 8250, HB-F900, FS-A1WX, FS-A1WSX, FS-A1GT, FS-A1ST. It notes which ROM is selected and which published sub-ROM entry is
reached ([results](../evidence/basic_where_probe.out)). The six agree, but for `KEY 1,"A"` and `MOTOR`, which are about the machine
and not about the place.

| What | MSX1 | MSX2, MSX2+, turbo R |
|---|---|---|
| Language: expressions, numbers, strings, variables, `FOR`, `GOSUB`, `READ`, `PRINT`, `PRINT USING`, traps | main | main |
| `PLAY`, `SOUND`, `STICK`, `STRIG`, `PDL`, `PAD`, `LOCATE`, `KEY OFF` | main | main |
| `PSET`, `POINT`, `LINE`, `CIRCLE`, `PAINT`, `DRAW` in SCREEN 2 | main | **main** |
| The same in SCREEN 3 | main | main, with the pixels by the sub-ROM's cursor calls (`$0091`-`$00C5`) |
| `PSET`, `LINE`, `PAINT` in SCREEN 5 and 8 | -- | sub-ROM: `$006D`, `$0075`, `$0069`; `POINT` by `$0095`, `DRAW` by `$0085` |
| `CIRCLE` in SCREEN 5 and 8 | -- | main: no published entry reached |
| `PUT SPRITE` | main | main in SCREEN 1 to 3; sub-ROM `$0151` in SCREEN 4 and up |
| `SPRITE$` | main | main |
| `COLOR`, `SCREEN`, `WIDTH` | main | sub-ROM: `$0155`, `$0159`, `$015D` |
| `VDP`, `BASE`, `VPOKE`, `VPEEK` | main | sub-ROM: `$0161`-`$0175` |
| `CLS`, `BEEP`, `KEY ON` | main | sub-ROM BIOS calls `$0115`, `$017D`, `$011D` |
| `SET ...`, `GET DATE`, `GET TIME`, `COPY` of pixels | -- | sub-ROM: `$0179`, `$01B1`, `$018D` |
| `SET SCROLL`, SCREEN 10 to 12 | -- | MSX2+ and turbo R: the same entries as `SET` and `SCREEN` |

What follows from it:

- **One BASIC for all four, in the main ROM.** The MSX2 moves about ten statements out of it, not the drawing. So the
  main ROM's size has to be solved for MSX1, and that solves most of it for the others.
- **The MSX2 difference is small and clear**: the statements with a sub-ROM entry. On MSX1 their code is in the main ROM; on the
  others the main ROM calls the entry, and the MSX2 statements come with it.
- **The MSX2+ and turbo R add no place of their own** in these rows. The turbo R's `CALL PAUSE`, `CALL PCMPLY` and `CALL PCMREC` are not in BASIC's
  ROM either: the MSX-MUSIC ROM in slot 0-2 answers them, like any other ROM with `CALL` statements
  ([results](../evidence/basic_where_turbor.out)). The kanji statements are not measured.

## The size of each part

The bytes are label spans, every file counted; when the shrinking began they were 46,596 ([basic_sizes.py](../probes/basic/basic_sizes.py), [output](../evidence/basic_sizes.out)). How the targets are divided
is an estimate, as no reference ROM was read. The room on MSX1 was 21,300 bytes when this began; C-BIOS's start-up and mode code have become smaller since. Files and tape had 1,500 at first; the published
addresses of the file routines ($6A0E to $73E5) say about 2,500, so 1,000 bytes are still to be found in the other parts.

| Part | Today | Target |
|---|---|---|
| Running a program: dispatch, `FOR`, `IF`, program store | 3,765 | 3,100 |
| Typing and listing: editor, tokeniser, `LIST`, keyword table | 2,210 | 2,800 |
| Expressions, variables, arrays, `DEF FN` | 2,357 | 2,300 |
| Strings and their storage | 1,662 | 1,600 |
| Numbers: arithmetic, conversion, text, `SIN` to `RND` | 3,769 | 3,300 |
| `PRINT`, `PRINT USING`, `INPUT`, `READ` | 1,283 | 1,500 |
| Drawing and sprites | 1,771 | 2,500 |
| Screen settings | 321 | 500 |
| `PLAY`, `SOUND`, `BEEP`, and the strings of `DRAW` | 1,475 | 1,000 |
| Files, tape and cartridge devices | 2,698 | 2,500 |
| Traps, error messages | 908 | 900 |
| Glue and the rest | 338 | 300 |
| **Total** | **22,557** | **22,300** |

The disk statements' own work is in the disk ROM already; the main ROM has only their heads, which call the disk ROM's hooks. The disk ROM
is full, so nothing more goes there.

The pass by job of 2026-12-22 ([basic synergy](../evidence/loaderbasic_synergy.md)) estimated about 4 KB from sharing routines
as they are. The rest has to come from simpler designs per part, so each part starts with measuring how the reference does it.

## Speed

Joost, 2026-12-24: where ours is faster than the reference the lead may go if that saves room; it never becomes slower. The probe's cycle
counts are the reference's times, one run each and with the interrupts in them.

Slower than the VG-8020 when this began, by more than 5% (cycles, VG-8020 and ours): `PUT SPRITE`,
`FRE(0)`, `CLOSE`, `ON INTERVAL`, `SPRITE$` in SCREEN 3, `MAXFILES`, `VDP(n)`. The sprites and `VDP(n)` now take about 0.7 of its time
([times](../evidence/drawspeed2_probe.out)).

## Order

Joost, 2026-12-24: the places before the shrinking.

1. **BASIC on an MSX2 machine**, so that every later choice is tested on both. A test
   machine; not shipped.
2. **The sub-ROM statements** to C-BIOS's sub-ROM on MSX2 and up, at the published entries, and the MSX2 statements with them.
3. **Smaller designs, one part at a time**, those furthest over target first: drawing, files and tape, running a program, strings,
   typing and listing.
4. Our overflow ROM goes when it is empty. Done on 2026-12-26.

Since then the same BASIC also runs on test machines for the MSX2+ and the turbo R, each in 32 KB with its BIOS. On the turbo R the work of `PCMPLY` and
`PCMREC` moved to the sub-ROM to make room; their published entries stay in the main ROM.

Step 3 goes on after it: the parts still over target.

## Step 3: smaller designs

| Part | What the reference does | Room |
|---|---|---|
| `PSET`, `PRESET`, `LINE`, `CIRCLE` | every dot through the BIOS's `SCALXY`, `MAPXYC`, `SETC` and cursor moves; `CIRCLE` numbers its dots, in published cells ([calls](../evidence/drawcalls_probe.out), [cells](../evidence/circcount_probe.out)) | about 1,700 bytes became 1,010, and 125 more by leaving `SETC` to C-BIOS |
| `DRAW`, `PLAY` | one way of reading for both strings, the state in published cells and voice blocks ([reading](../evidence/mclread_probe.out), [waiting](../evidence/playwait_probe.out), [cells](../evidence/vcbstate_probe.out)) | two readers became one: 2,290 bytes less |
| `PAINT` | a stretch of a row at a time with the BIOS's `SCANR` and `SCANL`; what waits is on the stack, 6 bytes a stretch, the rest in published cells ([order](../evidence/paintorder_probe.out), [memory](../evidence/paintmem_probe.out)) | about 1,030 bytes less, with our own pixel routines |
| Sprites, `VDP(n)`, `BASE(n)` | the BIOS's `CALATR`, `CALPAT` and `GSPSIZ`, a byte at a time as each part is read; `WRTVDP`, `SETTXT`, `SETGRP`, `SETMLT` ([calls](../evidence/spritecalls_probe.out), [420 cases](../evidence/spritereg_probe.out)) | about 620 bytes less, and `sub/graphics.asm` is gone |
| Files, tape and devices | one name, one open, one reader of lines ([calls](../evidence/fileflow_probe.out)); a tape search that looks at one byte behind a tone ([calls](../evidence/tapeskip_probe.out)) | about 1,850 bytes less, then 1,040 |
| Running a program | the target of a statement is found or made once, first; a statement returns into the run loop; `FOR` stores its start as `LET` does ([calls](../evidence/progflow_probe.out)); it is entered behind its word, and whether it ended is looked at in one place ([135 statements](../evidence/stmtend_probe.out)) | about 1,570 bytes less |
| Functions and `FRE(0)` | the argument of a function is worked out before the function is looked at; what an expression has open is on the stack, and `FRE(0)` is the stack pointer less the end of the variables ([142 lines](../evidence/frestack_probe.out)) | about 1,450 bytes less |
| Typing a line | the BIOS reads it: `PINLIN` for the prompt, `QINLIN` for `INPUT`, `INLIN` for `LINE INPUT` ([calls](../evidence/linein_probe.out)) | about 1,150 bytes less |
| Keywords, numbers and `LIST` | a line is crunched from left to right into `KBUF` and listed through `BUF`, a whole line at a time; the state is one published byte ([calls](../evidence/crunchflow_probe.out), [long lines](../evidence/listlong_probe.out)) | about 2,200 bytes less, and up to a third faster than the VG-8020 ([times](../evidence/listspeed_probe.out)) |
| Storing, `DELETE`, `RENUM`, `AUTO` | the old line goes, room is made, the links are remade from there on; `RENUM` turns the numbers behind `GOTO` into addresses and back ([writes](../evidence/linestore_probe.out)) | about 850 bytes less, no work cells, and a third faster than the VG-8020 ([times](../evidence/storespeed_probe.out)) |
| The text of a number, `PRINT USING` | one routine for `PRINT`, `STR$` and `PRINT USING`, told by a format byte, the columns and the places ([entry](../evidence/pufout_probe.out), [983 cases](../evidence/usingmany_probe.out)) | about 1,550 bytes less, no work cells, and 14 to 41% faster than the VG-8020 ([times](../evidence/printspeed_probe.out)) |
| Strings | the collector looks through all descriptors for each string it moves ([times](../evidence/gcwalk_probe.out)) | about 600 bytes less; no sort list, and a quarter faster than the VG-8020, but far slower than ours was |

### Keywords, numbers and `LIST`

Measured on the VG-8020 and the NMS 8250, 12 typed lines and 11 listed ones ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/crunchflow_probe.py), [results](../evidence/crunchflow_probe.out)):

- A line is crunched in one pass into `KBUF`. `H.CRUN` is called for the line, `H.CRUS` at each word, then `H.ISRE` and `H.NTFN` for a keyword or
  `H.NOTR` for a name.
- `DONUM` says what a digit is: `$FF` inside a name, 0 a number, 1 a line number. `DORES` is 1 while `DATA` is copied, and else 0; in an expression
  it is the number of the last operator worked out on two numbers: 0 `+`, 1 `-`, 2 `*`, 3 `/`, 4 `^`, 5 a comparison.
- `LIST` calls `H.LIST`, writes a whole line into `BUF` and prints it from there. `H.BUFL` is called for each token that is a word or an operator.
  `BUF` holds 255 characters; what does not fit is not listed.

Ours does it the same way now, in the main ROM. The keyword table is packed: 718 bytes for 163 words, grouped by first letter, and it serves both
directions. One routine reads every number, for a typed line, `VAL`, `INPUT` and `READ`; there were three. The second ROM's copies of these routines, the
window that `LIST` went through and 27 cells of our own are gone.

### Storing lines, `DELETE`, `RENUM` and `AUTO`

Measured on the VG-8020 and the NMS 8250, 26 typed lines, by their writes to the program and the work area ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/linestore_probe.py), [results](../evidence/linestore_probe.out)):

- A stored line first takes the line of the same number out, then moves up what comes behind it and is written. The links are remade from that line on, not from the
  start. Then everything `CLEAR` does is done, `DEFINT` and its like included. `H.FINI` comes before the links and `H.FINE` at the end. `DELETE` is one
  move and then the same steps.
- `RENUM` makes the line numbers behind `GOTO` and its like into addresses, as a jump does while the program runs. Then it renumbers the lines, and makes the addresses into numbers
  again. No list of old and new numbers is needed.
- `LIST` and `DELETE` read their range in the same way: a last line that is left out is 65535.

Ours does the same now, in the main ROM. The finder of a line and the reader of tokens were there already and are no longer doubled in the overflow ROM. Two faults went with it: `DELETE` without
numbers removed line 0, and a stored line kept `DEFINT` and its like.

### The text of a number, and `PRINT USING`

Measured on the VG-8020 and the NMS 8250 at the published entry `PUFOUT` ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/pufout_probe.py), [results](../evidence/pufout_probe.out)):

- Every number that is shown passes there: `PRINT`, `STR$` and `PRINT USING`. A holds a format byte (commas, `**`, `$$`, `+`, sign behind, exponent), B the columns
  before the point, C the places. `PRINT` without `USING` is the same with A = 0. The text is made in `FBUFFR`.
- `PRINT USING` prints what stands before a field, then works out the value, then prints the number. From 1E14 on a number that does not fit its field is shown with an exponent, behind `%`.

Ours does the same now, in the main ROM; there were three formatters. The text is written from right to left, so commas and blanks fall into place. One fault went with it: a very small negative
number in `#.` lost its 0.

### Files, tape and devices

Measured on the VG-8020 and the NMS 8250, 62 typed lines ([probe](../probes/disk/fileflow_probe.py), [results](../evidence/fileflow_probe.out)):

- One routine reads a file name: the device's number goes in `D` (`$FF` tape, `$FE` printer, `$FD` text screen, `$FC` graphics screen, a drive
  from 0) and the name, filled up with spaces, in `FILNAM`.
- One routine opens a file of any kind: file number in `A`, device in `D`, mode in `E` (1 in, 2 out, 4 random, 8 append). `SAVE`, `LOAD`, `MERGE`
  and `RUN` use it with file 0. The device's number is in the block's byte 4, and `PTRFIL` and the mode are set only when it has worked.
- Each device has the same functions by number: 0 open, 2 close, 6 write a byte, 8 read a byte, 10 `LOC`, 12 `LOF`, 14 `EOF`. What a device
  cannot do is the function's own error.
- `SAVE` is open, `LIST`, close. `LOAD` and `MERGE` of a text open file 0 and go to the ordinary prompt, which takes its lines from the file until
  the end; there is no other reader. `RUN` does the same and leaves a mark in `FILNAM`'s first byte.

Ours does it the same way now: `file_name`, `file_open` and the prompt that takes its lines from file 0 are one routine each, in the main ROM
([names](../evidence/filename_probe.out), 93 of them on three references; [a `SAVE` that fails](../evidence/saveerr_probe.out)). About 1,850 bytes less,
and seven source files. A tape's own formats ([every tape call](../evidence/tapeskip_probe.out)): the
search reads one byte behind a tone and goes to the next tone if that is not the type; `CLOAD` ends at ten zeros. Ours read each unwanted file to its end. It
does the same as the references now, in the main ROM: about 1,040 bytes less, and eleven source files. Still our own: what each device does with a byte is chosen by the device's number in each routine, not by a table of functions, and H.GEND is
not called.

### Running a program

Measured on the VG-8020 and the NMS 8250, 58 short programs ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/progflow_probe.py), [results](../evidence/progflow_probe.out)):

- A statement returns: the word on the stack is `$4601`, the run loop, for every one of them. `IF` goes on with the statement behind `THEN` without passing the
  loop again.
- `LET`, `FOR`, `READ`, `SWAP`, `MID$` and `LINE INPUT` find their variable first, and make it if it is new. `FOR` calls the variable routine and the evaluator from the same
  places as `LET`: it stores its start value with `LET`'s code. `INPUT` makes its variables after the line is typed.
- Working out a value never moves an array that exists, so the address found first is still right when the value is stored.

Ours does the same now. `ptr_get` finds or makes a variable or an array element for every statement, and one store takes its address; before, a scalar was kept by name
and an element by address, each with its own stores. `READ`'s search for the next item and `RESUME NEXT`'s search for the statement's end are in the main ROM, beside the routine
they share with `GOSUB` and `IF`; the overflow ROM had a copy for each. `VAL`, `INPUT`, `READ` and a number in plain text enter one number reader with an address and a length.
A line's end is a jump to the next line, for a typed line too, so nothing of the run loop is on the stack.

A statement is entered as on the references ([registers](../evidence/subentry_probe.out)): HL is on the first character behind its word, A is that character
and the flags are CHRGTR's; C is the token. It works through its text with SYNCHR (`$0008`, this character and no other) and CHRGTR (`$0010`), and returns
where it stops. The run loop alone looks at whether the statement ended there: `A=1 B=2` sets A and is then a Syntax error, as on the VG-8020 and the NMS 8250
([135 statements](../evidence/stmtend_probe.out)); ours carried out both. The statements a disk ROM does (`FILES`, `KILL`, `FIELD` and so on) have their hook itself in
the table. `DEFINT` and its like are in the main ROM. This part is at 4,340 bytes against a target of 3,100.

The error texts are one list in the main ROM, walked from its start, as on the references; ours is packed, and written out in the line buffer to be printed ([registers and texts](../evidence/errtext_probe.out)): `H.ERRP` and `H.ERRF` are called for
every error with the list and the text in HL, so a handler can put its own text there. Ours had three tables in two ROMs and never called `H.ERRF`.

### Functions and `FRE(0)`

Measured on the VG-8020 and the NMS 8250, 142 expressions ([probe](../probes/basic/frestack_probe.py), [results](../evidence/frestack_probe.out)): every function of
one argument costs the same 10 bytes of stack, whichever it is, so its argument is read before the function is chosen. `FRE(0)` is the distance between the stack
pointer and the end of the variables.

Ours reads the arguments of all functions in one place now and `FRE(0)` is one subtraction; before, a part of 990 bytes in the overflow ROM worked out from the
program's text what the reference would have had on its stack. A `DEF FN` call takes the stack the reference's takes, to the byte
(`fnram-acceptance`); its arguments wait on the stack and become its variables when the last one is there. All 138 are
the reference's on an MSX1; two differ on an MSX2 ([spec-basic-frelive.md](archive/spec-basic-frelive.md)).

### Typing a line

Measured on the VG-8020 and the NMS 8250 ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/linein_probe.py), [results](../evidence/linein_probe.out)):

- The prompt reads a line with the BIOS's `PINLIN`, `INPUT` with `QINLIN`, which prints the `? ` itself, and `LINE INPUT` with `INLIN`. `AUTO` uses `PINLIN` with
  `AUTFLG` set, and that goes on as `INLIN`.
- `INPUT` goes back to the text screen first (`TOTEXT`); `LINE INPUT` does not, so in `SCREEN 2` it reads an empty line.
- A line holds 254 characters.

Ours had an editor of its own beside the BIOS's. It is gone, with its four source files and two RAM cells; what the BIOS's editor in C-BIOS did differently (255
characters, the hook of `INLIN`, `PINLIN` in `AUTO`, the column after Enter) is put right there.

### The overflow ROM's statements into the main ROM

`SQR` to `^`, `LINE`, `CIRCLE`, `PAINT`, `KEY`, the MSX1's `SCREEN`, `COLOR` and `WIDTH`, and `PRINT #` to `GRP:` are in the main ROM now. `DRAW` and `PLAY`
followed on 2026-12-26, and the overflow ROM is gone.

The main ROM has its free bytes in about fifty gaps between the fixed entries, none longer than a hundred bytes. So these routines are cut in parts
that fit a gap; one source file holds them all and is included once per part. `DRAW` and `PLAY` are 52 parts, placed by an exact search,
and each build has its own order.

- `PRINT #` to `GRP:` calls the BIOS's `GRPPRT` for every character, as the VG-8020 and the NMS 8250 do, a graphic character's CHR$(1) included
  ([results](../evidence/grpheader_probe.out)). The overflow ROM had a drawing routine of its own.
- `LOCATE` moves the cursor with the BIOS's `POSIT`; `SOUND` reads the mixer's two port bits with `RDPSG`.
- `SCREEN`, `COLOR`, `WIDTH` and `KEY` needed about 160 bytes less once they called the main ROM's routines directly.
- C-BIOS's start-up and its MSX1 screen set-up are about 310 bytes shorter: the work area's start values come from one table, the four screen modes share
  their common steps, and BASIC lays out its own memory. What the calls do and return is unchanged; BASIC gets the room.
- The build switches that could leave out `DRAW`, `SPRITE`, `VDP()`, the traps or `STICK` are gone: nothing used them.

## Step 2: how main and sub-ROM meet

Measured on the NMS 8250, FS-A1WSX and FS-A1GT, 33 statements each ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/subentry_probe.py), [results](../evidence/subentry_probe.out)):

- Main enters a statement at its published entry with `HL` as `CHRGTR` left it: on the first character behind the statement's word. It comes back with `HL` at the
  statement's end. When a number follows, `CHRGTR` has read it already and `HL` is its fixed ROM address `$46E6`.
- The functions `VDP()` and `BASE()` are entered with `HL` on the function's own word. `VPEEK` has its argument in `DAC` and no text pointer.
  All three leave the result in `DAC` and `VALTYP`.
- Main offers every `GET` to `$01B1`. The sub-ROM comes back with the carry flag set, and `HL` as it was, when it is not `DATE` or `TIME`; main then goes on
  with the file's `GET`.
- Main offers every `COPY` to `$018D` in the same way: the carry flag set means a file to a file, and main calls the disk ROM's hook.
- `WIDTH` is the exception: main has worked out the argument, and the sub-ROM gets it in `A`.
- The sub-ROM works out arguments by calling main's own routines: `IX` is `$521C` (a byte) after `COLOR`, `SCREEN`, `VDP` and `VPOKE`, `$520F` (an integer) after
  `BASE`. A refused value goes to main's `$475A`, so the error is raised in main, with main in page 0.

### Main's entries, as the sub-ROM statements show them

Every statement measured this way also shows which fixed places of main it uses, in `IX` at the return or at an error. Joost, 2026-12-24: they can be
used for other statements as well, but might be internal to one MSX2 ROM. So each was called from a small program of our own on nine machines, the VG-8020
and CF-3300 (MSX1) among them ([probe](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/mainentry_probe.py), [results](../evidence/mainentry_probe.out)): the six marked "nine machines" do the
same on all of them. They belong to MS-BASIC, not to one ROM, and ours has them at the same place on every generation once something uses them.

| Address | What it does there | Seen after | The same on | In our BASIC |
|---|---|---|---|---|
| `$406F` | raises the error in `E` | the return word `$4072` at each error | the three MSX2 and up | yes |
| `$475A` | Illegal function call | every refused value | the three MSX2 and up | yes |
| `$521C` | the expression at `HL` as a byte | `COLOR`, `SCREEN`, `VDP()=`, `VPOKE` | nine machines | yes |
| `$520F` | the expression at `HL` as an integer | `BASE()=`, `SET ADJUST` | nine machines | yes |
| `$579C` | `[STEP](x,y)` at `HL`: `BC` = x, `DE` = y, stored as the last point and in `GXPOS`/`GYPOS`; an `@` in front is allowed, and at a `-` it is the last point | `PUT SPRITE` | nine machines | yes |
| `$57AB` | the same without the `@` and the `-` | `PSET` | nine machines | yes |
| `$5432` | the value in `DAC` as an address in DE, HL kept | disk ROMs, for `GET` and `PUT` | six machines | yes |
| `$5439` | the value in `DAC` as an address | `VPEEK` | nine machines | yes |
| `$4FCF` | the byte in `A` becomes the function's value | `VDP()`, `VPEEK` | nine machines | not yet: the sub-ROM writes `DAC` itself |
| `$3236` | the word in `HL`, without a sign, becomes the function's value, a single | `BASE()` | nine machines | not yet: the same |
| `$3058` | lets a string pass, refuses anything else | `GET TIME A` | nine machines (a string passing) | when `GET TIME` comes |
| `$67D0` | the string's length and address, or Type mismatch | `SET DATE 1`, `SET TITLE` | the three MSX2 and up | yes |
| `$5EA4` | the variable at `HL`; with `SUBFLG` (`$F6A5`) = 1 the whole array of that name: `BC` = its number of dimensions, `DE` = the bytes from there on | `COPY A` | the variable: the three MSX2 and up; the array: nine machines | yes |
| `$4055` | Syntax error | `SET`, `SET FOO` | the three MSX2 and up | not at that place: the sub-ROM raises error 2 through `$406F` |
| `$6627` | room for a string | `GET DATE A$` | the three MSX2 and up | yes |

The same calls showed a fault in our `CHRGTR` (`$4666`), on MSX1 too: on the character `0` it answered "the statement ends here". Nine machines say it does not;
ours is right now.

`$4666` (`CHRGTR`), `$4C64` (`FRMEVL`) and `$542F` (the expression at `HL` as an address; the same on nine machines) are there as well.

So the sub-ROM needs no address of ours that is not at its MS-BASIC place. One sub-ROM then works with our BASIC whatever its build, and nothing in it has
to be generated from BASIC's labels.

Done so far, in `cbios/src/basic_sub.asm`, assembled only into a build with BASIC:

| Statements | Entries | Bytes in the sub-ROM | Judged by |
|---|---|---|---|
| `COLOR`, `SCREEN`, `WIDTH` with everything MSX2 BASIC adds to them | `$0155`, `$0159`, `$015D` | about 540 | `scrstmt2-acceptance`: 227 lines as the NMS 8250, FS-A1WSX and FS-A1GT answer |
| `VDP()`, `BASE()`, both ways, `VPOKE` and `VPEEK` with everything MSX2 BASIC adds | `$0161` to `$0175` | about 430 | `vdpstmt2-acceptance`: 342 lines, the same three |
| `SET` with ten words behind it, `GET DATE` and `GET TIME` | `$0179`, `$01B1` | 1,091 | `setstmt2-acceptance`: 335 lines, those three and the HB-F900 |
| `PUT SPRITE` in SCREEN 4 and up, `COLOR SPRITE`, `COLOR SPRITE$` | `$0151`, `$0155` | 284 | `sprstmt2-acceptance`: 247 lines, the first three |
| `COPY` between the screen, arrays and files | `$018D` | 627 | `copystmt2-acceptance`: 398 lines, the first three |
| `PSET`, `PRESET`, `LINE` and `PAINT` in SCREEN 5 to 8 | `$006D`, `$0075`, `$0069` | about 410 | `drawstmt2-acceptance`: 440 lines, the first three |

`POINT` reads through the BIOS on every machine now, MSX1 included. How long they take in SCREEN 5 next to the NMS 8250: [drawspeed2_probe.out](../evidence/drawspeed2_probe.out).

The MSX2+ has the same BASIC in its main ROM, byte for byte the MSX2's but for the addresses in C-BIOS it calls. Its sub-ROM adds `SCREEN` 10 to 12 and `SET SCROLL`:
`yjkstmt2-acceptance`, 186 lines as the FS-A1WX, FS-A1WSX and FS-A1GT answer. C-BIOS's own code is 158 bytes longer there than on the MSX2; its
start-up now leaves the screen to `INIT32`, 97 bytes less, and BASIC's gaps are laid out for the smaller of the two. The MSX1 build keeps its own three statements and has none of this.

Joost, 2026-12-24: C-BIOS built without BASIC has to stay **functionally** the same, not byte for byte. Its code may move and be shared with the
statements; the published entries keep their addresses, and `msx2stage-acceptance` and the BIOS suites say whether it still does the same.

## Open

