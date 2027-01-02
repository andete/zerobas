<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Adding to BASIC through its hooks

← [Concept pages](README.md) · [Slots](slots.md) · [The BIOS](bios.md)

A hook is five bytes of RAM that BASIC or the BIOS calls at a fixed moment.
At the start each holds `RET`, so nothing happens. A cartridge or a program can
put a jump or an inter-slot call there and do something of its own.

This page has the hooks for words of BASIC that wait for an extension, those BASIC
calls while it works, and those for the screen. `CALL` has a way of its own, through the header of a cartridge.

## Words that wait for an extension

| Word | Hook | Without an extension |
|---|---|---|
| [`CMD`](../keywords/CMD.md) | H.CMD, `$FE0D` | `Illegal function call` |
| [`IPL`](../keywords/IPL.md) | H.IPL, `$FE03` | `Illegal function call` |
| [`SET`](../keywords/SET.md) | H.SETS, `$FDF4` | MSX1: `Illegal function call`; from MSX2 on BASIC's own `SET` |
| `ATTR$` | H.ATTR, `$FE1C` | `Illegal function call` |

**A statement** (`CMD`, `IPL`, `SET`) gets `HL` on the first character behind the
word and that character in `A`, with the flags of `CHRGTR` (`Z`: the statement
ends there). To do the statement itself, the extension:

1. drops one word from the stack (`POP AF`);
2. reads what follows with BASIC's own routines, such as `GETBYT` (`$521C`) for a
   number from 0 to 255;
3. returns with `HL` at the end of the statement: the `:` or the 0 that ends the
   line. Anything else there is a `Syntax error`.

After a plain `RET`, with the stack as it was, BASIC goes on as without an
extension. On an MSX2 the hook comes before BASIC's own `SET`, so an extension can
add a form and leave the others alone.

**`ATTR$`** gets `HL` on the word itself. The extension drops one word from the
stack, puts its value in `DAC` (`$F7F6`) and the type in `VALTYP` (`$F663`), and
returns with `HL` behind what it read. An integer (type 2) goes in `DAC+2`; for a
string (type 3) `DAC+2` points to its descriptor. The value may be a number, in
spite of the `$`.

```
; CMD n prints the letter n: CMD 3 prints C
cmd:    POP  AF         ; this statement is ours
        CALL $521C      ; GETBYT: A = n
        PUSH HL
        ADD  A,64
        CALL $00A2      ; CHPUT
        POP  HL
        RET
```

A program can install it with `POKE`: `&HC3` and the address of `cmd` at `&HFE0D`.
Write the address first and the `&HC3` last.

## While BASIC works

These are called at fixed moments, whether an extension wants them or not. After a
plain `RET` BASIC goes on.

| Hook | Address | Called |
|---|---|---|
| H.GONE | `$FF43` | before every statement that is not empty: `HL` on its first character, that character in `A`. The `A` that comes back is what is done |
| H.NEWS | `$FF3E` | when a statement has ended, not before the first one of a typed line |
| H.PRGE | `$FEF8` | at the end of the program or of the typed line |
| H.FRME | `$FF66` | before every expression, and before what follows an operator or a minus; `HL` is one place before it, for `CHRGTR` |
| H.EVAL | `$FF70` | for every operand that is neither a number nor a variable: `HL` on it, its first byte in `A` |
| H.NTPL | `$FF6B` | at an operator that calculates (`+`, `AND`, `MOD`, …), not at a comparison or between two strings |
| H.PTRG | `$FFA2` | at every name of a variable: `HL` on its first letter |
| H.FING | `$FF7A` | at every function: `HL` = 2 × its number, counted from `LEFT$` |
| H.OKNO | `$FF75` | before H.FING, for the functions from `SQR` on. Not on a turbo R |
| H.FRQI | `$FF93` | when an address (`POKE`, `PEEK`) is no integer. Not on a turbo R |
| H.SCRE, H.PLAY, H.RETU | `$FFC0`, `$FFC5`, `$FF4D` | at the start of `SCREEN`, `PLAY`, `RETURN` |
| H.ONGO | `$FDEA` | in `ON`, but not for `ON ERROR` |
| H.WIDT | `$FF84` | in `WIDTH`: the width in `A` and `DE` |
| H.COMP | `$FF57` | at a comma in `PRINT` |
| H.PRTF | `$FF52` | before a number is printed |
| H.CRDO | `$FEE9` | before a new line |
| H.FINP | `$FF5C` | when `PRINT` is done, and when the files are closed |
| H.CLEA, H.LOPD | `$FED0`, `$FED5` | when the variables are cleared; before every letter's type goes back to double |
| H.DIRD | `$FF11` | when a typed line has been turned into tokens |
| H.MAIN | `$FF0C` | at the prompt, before each line is read |
| H.TRMN | `$FF61` | in `INPUT` and `READ`, at an item that is no number where one is wanted |
| H.SETF | `$FE53` | when a statement begins to use an open file: `HL` = its block, `A` = its mode |
| H.SAVE, H.MERG | `$FE6C`, `$FE67` | behind the name in `SAVE`; behind it in `MERGE`, `LOAD` and `RUN` |
| H.DSKC | `$FEEE` | before each line that `LOAD` or `MERGE` reads from a program saved as text |
| H.RSLF | `$FE8F` | when `INPUT$` has read its characters |
| H.SAVD | `$FE94` | in `LOC`, `LOF`, `EOF` and `FPOS`, before their argument |
| H.DOGR | `$FEF3` | before each line that `DRAW` draws |
| H.ISMI | `$FF7F` | at a statement that begins with a function's name and is none of BASIC's, before the `Syntax error` |

H.DEVN (`$FEC1`) and H.SNGF (`$FF39`) have a name and a place, but zerobas never calls them, and no statement tried on the originals did either
([the statements](../../evidence/hooksweep.out)).

On a turbo R `$FF75` and `$FF93` are the hooks of MSX-MIDI, H.MDIN and H.MDTM. The
FS-A1GT, which has it, does not call them from BASIC, and zerobas's turbo R does not
either.

**A statement of your own.** At H.GONE an extension can take a statement that begins
in a way BASIC does not know, `!` for example. It works as for `CMD`: drop one word,
do it, return with `HL` at the end of the statement. A handler can also return another `A`: BASIC then does that word, with `HL`
where it was. With the token of `CMD` in `A` for a `|`, `|MOUSE 1,2` becomes `CMD MOUSE 1,2`, for a handler at H.CMD. The flags
that come back do not matter ([`goneword_probe.out`](../../evidence/goneword_probe.out)).

**An operand of your own.** At H.EVAL an extension can take an operand. It works as
for `ATTR$`: drop one word, put the value in `DAC` and its type in `VALTYP`, and
return with `HL` on the next character that is not a blank.

## Files on the screen, the printer and the tape

H.GEND (`$FEC6`) is called before each action on a file on `GRP:`, `CRT:`, `LPT:` or `CAS:`, not for a disk file,
`LPRINT` or `LLIST`. `HL` is the file's block and `A` says what is asked, with the numbers the
[handler of a cartridge's device](slots.md) gets:

| `A` | Action | Goes in | An extension that does it gives back |
|---|---|---|---|
| 0 | `OPEN`, `SAVE`, `LOAD`, `MERGE` | `D` = the device: `$FC` `GRP:`, `$FD` `CRT:`, `$FE` `LPT:`, `$FF` `CAS:`; `E` = the mode: 1 input, 2 output, 4 none given, 8 append | the mode in the first byte of the block, and `PTRFIL` (`$F864`) = `HL` |
| 2 | close, by `NEW`, `END`, `RUN` and `MAXFILES=` too | | |
| 4 | `GET`, `PUT` | `B` = 0 `GET`, `$80` `PUT`; `DE` = the text behind the file number | `HL` = the end of the statement |
| 6 | write a byte | `C` = the byte | |
| 8 | read a byte: `INPUT$`, `INPUT#`, `LINE INPUT#` | | `A` = the byte, `CF` = 0; `CF` = 1 at the end of the file |
| `$0A` `$0C` `$0E` `$10` | `LOC`, `LOF`, `EOF`, `FPOS` | | the value in `DAC`, its type in `VALTYP` |

To do the action itself the extension drops one word from the stack (`POP AF`) and returns. After a plain `RET` BASIC
goes on as without one: on the screen and the printer reading, appending and the four functions are errors then. So an extension can add what these devices lack,
such as `INPUT$` from the screen, or send what is written elsewhere:

```
; what is written to a file on GRP:, CRT:, LPT: or CAS: goes to the screen
gend:   CP   6
        RET  NZ         ; only the writing of a byte
        POP  AF         ; this one is ours
        LD   A,C
        JP   $00A2      ; CHPUT
```

## `RENUM`

H.SCNE (`$FF98`) is called by `RENUM` for each item in the program's lines, one that `CHRGTR` would stop at: a word, a
letter, a number as a whole. Blanks and the end of a line are left out; what stands in quotes or behind `REM` is not. `A` is
the item's first byte, `HL` its place and `DE` the number of the line.

The `A` that comes back decides: `$0E`, the token of a line number, is renumbered, anything else is passed over, and
`RENUM` goes on behind `HL`. `BC` may change; `DE` may not, as `Undefined line … in` shows it. An
extension that drops one word ends the renumbering on the original machines.

## The screen

| Hook | Address | Called |
|---|---|---|
| H.DSPC | `$FDA9` | before the cursor is drawn |
| H.ERAC | `$FDAE` | before the cursor is taken away |
| H.DSPF | `$FDB3` | at the start of `DSPFNK`, the function key line on |
| H.ERAF | `$FDB8` | at the start of `ERAFNK`, the function key line off |
| H.INIP | `$FDC7` | before the font is copied to video memory |
| H.ISFL | `$FEDF` | for each character BASIC prints, behind H.OUTD; and at the start of `ISFLIO` |

BASIC prints through `$0018`, so H.OUTD and H.ISFL see all of it: what `PRINT`, `LIST` and `FILES` show, the
texts of the errors, `Ok`, and the characters you type. They see these control codes too:

- `LOCATE` with a cursor argument prints `ESC x 5` or `ESC y 5`, and then `ESC Y` with the row and the column.
- `Enter` in the line editor prints `ESC Y` to the last row of the line, a line feed and a carriage return. `CTRL+STOP`
  and `CTRL+C` leave the carriage return out.
- `TAB` in the line editor prints blanks, one by one.

BASIC also asks `ISFLIO` whether a file is in use, and calls H.ISFL for that alone. It does so before it runs a typed
statement, before it lets you type a line, in the new line after a text, before a number, at a comma and at `TAB(` in
`PRINT`, at each line of `LIST`, and at each item of `READ` and `INPUT`.

From MSX2 on, H.INIP is called while the sub-ROM is in page 0, the others with the
main ROM there.

## Differences from the reference

The Philips VG-8020 and NMS 8250 and zerobas agree on the words, the statement and
the operand of your own, in 39 cases on each of the four generations. zerobas calls
the hooks of this page in the same order, but:

- What lies on the stack at H.FRME and H.PTRG differs, so an extension there should
  only look, and return with a plain `RET`.
- H.CHRG is called for each character the interpreter looks at. zerobas looks at some of
  them more or less often.
- `CALL SYSTEM` without a system disk, under MSX-DOS 2: BASIC starts again, and the original
  calls H.FRET for each of its start texts. zerobas does not.
- At H.SCNE, for a number, `HL` is on its token in the line. On the original machines it is a fixed address in the ROM.

## Evidence

[`devhook_probe.out`](../../evidence/devhook_probe.out) (H.GEND and H.SCNE: 49 cases on the VG-8020 and the
NMS 8250, with extensions that do the work; all four generations of zerobas answer the same) ·
[`hookadd_probe.out`](../../evidence/hookadd_probe.out) (an extension of our own on
the VG-8020, NMS 8250, HB-F700P and FS-A1GT) ·
[`hookregs_probe.out`](../../evidence/hookregs_probe.out) (the registers at each hook,
47 lines) ·
[`hooksweep.out`](../../evidence/hooksweep.out) (the hooks and their order for 403 typed lines, without and with a disk, with files on the
screen, the printer and the tape, and on the RAM disk; on the VG-8020, NMS 8250, CF-3300, FS-A1WSX and FS-A1GT. zerobas is checked against it with
`make hooksweep-acceptance`)
