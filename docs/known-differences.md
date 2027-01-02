<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Known differences from an original MSX

← [zerobas](../README.md) · [Keyword pages](keywords/README.md) · [Concept pages](concepts/README.md)

What zerobas's BASIC does differently from the original machine of the same generation, with the reason. Both were run in openMSX. Where original machines differ among
themselves is another page: [Generations and countries](concepts/generations.md).

A difference that is not here and not on the page of its statement is a fault. Please
[report it](https://github.com/andete/zerobas/issues).

## You can see it

| What | A real machine | zerobas | Why |
|---|---|---|---|
| The start-up text | the maker's version line and copyright | `C-BIOS BASIC version` and the licence, in the same layout | so that it is clear which one is running |
| `SET TIME`, `SET DATE` and MSX-DOS's `TIME` and `DATE` in openMSX: `SET TIME "05:43:00"` between 20:00 and 24:00 | sets 01:43. 48 of the 576 changes from one hour to another go wrong ([measured](../evidence/clockset_probe.out)), and months 3 to 9 set from October to December | sets what was asked | the originals write the ones first, and openMSX's clock chip changes an hour like 25 at once. A real chip does not |
| Kanji in file names under MSX-DOS 2, on a Japanese MSX2 or MSX2+ | taken as two separate letters | [one character](../disk2/docs/files.md#characters-of-two-bytes), as on the FS-A1GT | the later kernel is the one that has it right |
| The letters on the screen | the maker's font | C-BIOS's font. A game that finds the font by looking for the shape of a letter in the ROM shows wrong letters | a font can be copyrighted |
| The last digit of some results: `PRINT 2/1.4142135623731#` | `1.4142135623729` | `1.4142135623731` | zerobas's is the more exact one; so too for [`SQR`, `EXP`, `LOG`, `TAN`](concepts/numbers.md) |
| A negative result just too small to exist: `PRINT 1E-64-1.1E-64` | `-1E-65`, and `Overflow` for `1E-64-1.01E-64` | 0 | a positive result that small is 0 on both |
| [`VAL`](keywords/VAL.md) of 192 digits or more | 0 or a very small number | `Overflow` | the real machine counts the digits in one byte |
| `VAL("-32768%")`, and `DATA -32768%` | -32768 | `Overflow` | rare; not repaired |
| [A blank behind a `&B` number](../evidence/ampb_blank.out): `PRINT &B101 +1` | prints 5 and 1; `IF &B1 THEN` is `Syntax error` | prints 6, and accepts the `IF` | a program that works there works here |
| [Ten pieces of text waiting inside brackets](../evidence/tempd10_run.out) | `String formula too complex` when the last one is a constant | gives the text | a program that works there works here |
| `LSET` or `RSET` of a joined text into a constant: `10 A$="HELLOHELLO":LSET A$="abcdefghijkl"+"mn"` | A$ is `abcdabcdab` | A$ is `abcdefghij` | the originals overwrite the new text while they copy it |
| [`GET`](keywords/GET.md) and `PUT` with a record number of six digits or more in a single-precision variable: `N!=123457:GET #1,N!` | can read another record: digits left over from an earlier calculation count as well | reads the record asked for | reading the wrong record helps nobody |
| [`PUT`](keywords/PUT.md) of a record that ends just before 4 GB: `PUT #1,536870911` with `LEN=8` | no error, and the directory says that the file is 4294967288 bytes long | `Disk full` | the original damages the file |
| A `,` or `TAB` in [`PRINT #`](keywords/PRINT.md) to a file on disk, `CRT:`, `GRP:` or `LPT:`: `PRINT #1,"A","B"` | 3 to 15 blanks, or `TAB` writes none: the column to count from is what the file's block in memory happened to hold: 0 on one machine, 2, 3 or 6 on others | always counts from column 0: `,` is 14 blanks | |
| [`CLOAD`](keywords/CLOAD.md) on an MSX1, of a program that ends in a number with zeros, such as `10 A=1#` | the program's end is set inside its last line, and the first variable damages it. After any other program `FRE(0)` is one less than after typing it | the end is where it belongs | MSX2 machines do it as zerobas |
| [`RENUM`](keywords/RENUM.md) of a line with two numbers and only a space between them, `10 GOTO 57000 30` | leaves the first number and renumbers the second | renumbers both | on the originals the jump then goes to the wrong line |
| A line that ends in the character 255 (`ÿ` on a European MSX), in a [`REM`](keywords/REM.md), in [`DATA`](keywords/DATA.md) or in a string without its closing quote, when BASIC passes over it | runs on into the next line: `Syntax error` in a line that does not exist | goes on with the next line | inside a line, 255 takes the character behind it along on both, also a closing quote |
| [`RESUME NEXT`](keywords/RESUME.md) after a line with a number too many, `20 X=(1)10` | `RESUME without error` | goes on in the next line | rare; not repaired |
| [`PLAY`](keywords/PLAY.md) with computed strings in two or three voices | plays longer than the notes given | plays the notes given | |
| The start of the music after `PLAY` | after 126 ms, for 24 notes | after 45 ms | zerobas reads the string faster |
| [`LOAD`](keywords/LOAD.md) of a program that does not fit | reads it, then `Out of memory` | `Out of memory` at once | |
| [`COPY`](keywords/COPY.md) of a picture from an array or a file to the screen, in `SCREEN 6` on an MSX2 | the first dot has the colour of the third | draws it right | a mistake in the MSX2's ROM; the MSX2+ doesn't have it |
| [`COPY`](keywords/COPY.md) of a file over a longer one, when `&HF5E3` is not 0. A program line, or a line typed, of 134 characters or more leaves it so | the longer file keeps its length: behind the new text comes the rest of the old one | a true copy, with the source's length | a mistake in the original disk ROMs |
| [`COPY`](keywords/COPY.md) of a file onto itself with a small letter in the second name: `COPY "BIG.BIN" TO "big.bin"`, or `COPY "*" TO "new"`, which finds its own copy last | writes the file over itself; a file that does not fit in memory is lost, without an error | `Illegal function call`, as with capitals | the original loses the file |
| A number right behind `STRING$(`…`)` in `LPRINT` or `PRINT #`, with nothing between them: `LPRINT STRING$(26,88) 1/3;` | at some lengths (5, 26, 29 and 34 seen) prints another number, and often stops with `Syntax error` or never ends | prints the number, as both do with a `;` between them | the original's own fault |
| `LPRINT` of a number that ends exactly at column 255 of a row | `LPOS`, `,` and `TAB` go on as if the number began at column 0 | they go on from column 255 | |
| [`LSET`](keywords/LSET.md) or `RSET` of a string that is still a constant in the program onto itself: `10 X$="N":LSET X$=X$` | fills it with what the memory held | leaves it as it is | a mistake in the original disk ROMs |
| The first file opened `FOR INPUT` after a [`BLOAD`](keywords/BLOAD.md) that failed with 53 or 56 | the first byte of that file is missing | the whole file is read | the original loses a byte |
| [Inserting](concepts/screen-editor.md) in the top row of a line that fills the whole screen, once the screen has to scroll | the line loses one character | the line stays whole | rare; the original's own fault |
| `CONT` after a program has loaded a tokenised program with [`LOAD`](keywords/LOAD.md) | goes on in the new program at the old address: `Syntax error` | `Can't CONTINUE` | no program can use it |
| [`PUT SPRITE`](keywords/SPRITE.md#on-msx2-and-up) with combined planes up to the last one, 31 | moves them, and writes two more bytes, behind the sprite table | stops at plane 31 | a mistake in the originals |
| [`PAD(0)`](keywords/PAD.md) with a mouse in port 1 | never comes back | answers -1 | a program that hangs helps nobody |
| A disk statement after [`CLEAR 200,&HF000`](keywords/CLEAR.md): the program has taken the disk ROM's own memory, from `&HEC00` up | the machine starts again or hangs | `Disk offline`; the disk works again after a `CLEAR` to a lower top | protects the disk |
| `INPUT #` or `PRINT #` tried again (`RESUME`) after the disk was out of the drive | reading goes on 256 bytes back for each error, so a program gets some lines twice; what a failed `PRINT #` had to write is lost | reading goes on where it was; `PRINT #` loses about as much, at slightly other places |
| `DSKI$` and `DSKO$` on a disk whose first FAT sector cannot be read | `Disk I/O error` for every sector | the other sectors can be read and written | helps to save such a disk |
| `TYPE` or `COPY` under MSX-DOS of a file with a sector that cannot be read, answered with `I` (Ignore) | the question comes again and again | the question comes once, and you get the rest of the file | helps to save such a file |
| [`CLEAR 200,&HE800`](keywords/CLEAR.md) with a disk drive: a top from `&HE595` to `&HEBFF` | gives that memory to the program, and the disk goes on working | the disk works too, but BASIC stays below `&HE595` | zerobas keeps its copy of the FAT there. With MSX-DOS 2 as on the real machine |
| `CALL SYSTEM` after `MSXDOS.SYS` was deleted from a disk that the original formatted | `Boot error` | starts Disk BASIC again | rare |
| `CALL SYSTEM` with no disk in the drive, after MSX-DOS has been started | starts Disk BASIC again: the program and its variables are gone | `Syntax error`, and the program stays | losing the program helps nobody |
| [FM music](concepts/fm-music.md): the voices from the ROM | the maker's | C-BIOS's own, with the same names | the originals are copyrighted; the fifteen in the sound chip are the same |

## Rare ones

These need an unusual combination. The results on the disk and the screen are the same unless the line says otherwise.

BASIC:

- On an MSX1, right after `CLEAR 100,&HCFFF`, the originals have one byte more string memory: 101 for the 100 asked for. `FRE("")` takes it away again.
- A bad `DATA` item, a handler that does `RESTORE` and `RESUME`, and then a second error in the same line: `ERL` is the `DATA` line here, and the `READ` line on the originals.
- `FRE(0)` inside an argument of `VPOKE` or `COLOR` is 34 lower than on an MSX2.
- The function keys' line at a screen width of 0, 80 or 255, or with 30 rows, set with `POKE`.
- In `CALL KANJI`, two cells of the work area and VDP register 9 change with the first character on the originals, and at once here.
- Typing kanji on a machine without the dictionary ROM: the FS-A1FX then offers single kanji. Our MSX2+ and turbo R machines have it.

Disks:

- One drive as A: and B:. `GET` from an empty file on B: asks for its disk before the error, and with MSX-DOS 2 there is now and then one change of disks more.
- `COPY` to a write-protected disk under MSX-DOS, every question answered with `I`: 2 questions instead of 5. Nothing is written on either.
- `REN` with a wildcard on a disk with 16 files or fewer writes the directory once for each file.
- MSX-DOS 2: `LOF` after a failed write is 256 lower; `DSKF` reports a waiting write error of the other drive; `MOVE` to a name with a quote in it asks for a disk before it refuses the name.
- MSX-DOS 2: `MVDIR S1 S1\..\S2` moves the directory. The original refuses a path that passes through the directory itself.

## A program in machine code can see it

- **Addresses inside the original BASIC ROM.** Not all work. Of the 67 published math routines 8 are at their address. The other 59 are not;
  none of 843 cartridges and 130 disks calls one of them in its first minute ([D-BASICPUB](../todo/open/D-BASICPUB.md)); of the unpublished ones only some are there, and
  [this list](game-internal-addresses.md) says which programs use them.
- **[The hooks of BASIC](concepts/extension-hooks.md#differences-from-the-reference)** are called at the same places, some in another order.
- **A cartridge that lowers `HIMEM` by more than 473 bytes at its start** leaves a machine without its disk drives, as on the CF-3300; the original MSX2 machines
  take more ([table](concepts/cartridge-start.md#memory-for-an-extension)).
- **Some work is done sooner.** `INITXT` and `INIT32` take 0.3 s on an MSX1 and 0.5 to 0.7 s on the later machines, and 0.03 to 0.04 s here
  ([measured](../evidence/screentime_probe.out)); the timer interrupt with its key scan takes 1.5 ms there and 0.9 ms here. One translated game for the MSX2 is known to need the longer
  interrupt. `CLS`, `CLRSPR`, `INIGRP` and `FILVRM` take about as long as on the originals, because games count on that.
- **Registers a BIOS call is not documented to return** can hold something else. Each [BIOS page](bios/index.md) says so.
- **[The disk ROM](../disk/docs/overview/differences.md)** has its own page, entry by entry.
- **[Tape routines](concepts/cassette.md#differences-from-the-reference)** called in the middle of a block.

Twenty-one of the cases that a few typed lines can show are run regularly, and the answers of both sides are recorded
([`knowndiff_probe.out`](../evidence/knowndiff_probe.out)); the rest is measured on the pages it links to.
