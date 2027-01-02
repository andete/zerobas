<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# BASIC's fixed addresses

Disk ROMs, cartridges with BASIC statements of their own and programs compiled from BASIC call routines in the middle of the BASIC ROM. MSX BASIC has those routines at the same
address on every machine, so software came to count on it. Few of them were ever published. zerobas's code is its own and laid out differently, but it keeps an entry with the same job at each address
on this page.

Use this page to see what such a call does, or, when you change zerobas's BASIC, what has to stay where it is. For a program of your own, the published calls in
[the BIOS](bios.md) are the safer choice.

## How they are called

- `$4000` and up needs the BASIC ROM in page 1. A disk ROM is in that page itself, so it calls through `CALBAS` (`$0159`) with the address in IX.
- `$2683` to `$3FFF` is in page 0, next to the BIOS. The entries marked **0** work with any ROM in page 1; the others may need BASIC there.
- HL is usually the place in the program's text, and comes back behind what was read.
- An error does not come back: BASIC prints it, or goes to `ON ERROR`.
- `DAC` (`$F7F6`) holds the current value and `VALTYP` (`$F663`) its type: 2 integer, 3 string, 4 single, 8 double. `ARG` is at `$F847`.

Registers that are not named may change.

## Reading a statement's text

| Address | Name | What it does |
|---|---|---|
| `$4666` | `CHRGTR` | goes to the next character: A = it, Z at the end of the statement, carry on a digit. [More](interpreter-entries.md) |
| `$46E6` | | no routine: the text HL points to after `CHRGTR` has read a number |
| `$4C5F` | | reads an `=` and then an expression, as `$4C64` |
| `$4C64` | `FRMEVL` | works out the expression at HL: `DAC` and `VALTYP` |
| `$520F` | | an integer, -32768 to 32767: DE = it, A and the flags as from `CHRGTR` |
| `$521B` | | skips one character, then as `$521C` |
| `$521C` | `GETBYT` | a byte, 0 to 255: A = E = it, D = 0 |
| `$542F` | `FRMQNT` | an address, -32768 to 65535: DE = it |
| `$4756` | | a number from 0 to 32767: DE = it |
| `$579C` | | a coordinate `[STEP](x,y)`: BC = x, DE = y. An `@` in front is skipped, and at a lone `-` it is the last point |
| `$57AB` | | a coordinate without the `@` and the `-` |
| `$5EA4` | `PTRGET` | a variable's name: DE = the place of its value. It is made if it does not exist yet |
| `$5F5D` | | the same without making it: DE = 0 if there is none. An array is made |
| `$7810` | | the event behind `ON`, A = its token: B = its first place in `TRPTBL`, C = how many it has; carry if it is no event |
| `$42B2` | | turns the text at HL into tokens in `KBUF`: HL = the byte before them, DE = the last zero, BC = the length of the program line |

## The current value

| Address | Name | What it does |
|---|---|---|
| `$5597` | `GETYPR` | the type of the value, as [`$0028`](../bios/GETYPR.md) |
| `$517A` | | turns it into the type in A: 2, 4 or 8. A and HL are kept |
| `$521F` | `CONINT` | the value as a byte: A = E = it, D = 0 |
| `$5432` | | the value as an address: DE = it, HL kept |
| `$5439` | | the value as an address: HL = it |
| `$2F8A` | `FRCINT` | makes it an integer: HL = it |
| `$2FB2` | `FRCSNG` | makes it a single |
| `$3042` | | makes a single a double by clearing its last four bytes |
| `$2F99` **0** | `MAKINT` | the value becomes the integer in HL. BC, DE and HL are kept |
| `$46FF` | | the value becomes HL, 0 to 65535, as a single. IX and `ARG` are kept |
| `$2F08` | | copies a value of type `VALTYP` from (HL) to `DAC` |
| `$2F10` | | copies it from `DAC` to (HL) |
| `$2EF3` | | copies a value of that type from (DE) to (HL) |
| `$3425` | `FOUT` | the number in `DAC` as text: HL = the text |
| `$3426` | | the same in a format of `PRINT USING`, in A, B and C |

## Arithmetic

"Double" means that `DAC` and `ARG` hold doubles. The MSX2 Technical Handbook publishes about 70 addresses of this part, the math pack. zerobas has only those on this page; a
program that calls another one goes wrong.

| Address | Name | What it does |
|---|---|---|
| `$268C` | `DECSUB` | double: `DAC` = `DAC` - `ARG` |
| `$269A` | `DECADD` | double: `DAC` = `DAC` + `ARG` |
| `$26FA` | | brings the number in `DAC` into its normal form and rounds it |
| `$289F` **0** | `DECDIV` | double: `DAC` = `DAC` / `ARG` |
| `$325C` | | `DAC` = `DAC` times the single in BC and DE; the result is a double |
| `$2F5C` | `XDCOMP` | compares the doubles: A = `$FF`, 0 or 1 when `DAC` is below, equal to or above `ARG` |
| `$30D1` **0** | | `INT`: the largest whole number that is not above `DAC` |
| `$3193` **0** | `IMULT` | HL = DE * HL |
| `$31E6` **0** | `IDIV` | HL = DE / HL |
| `$323A` **0** | `IMOD` | HL = the remainder of DE / HL. DE = twice the remainder |

## Strings

| Address | Name | What it does |
|---|---|---|
| `$6627` | `STRINI` | makes room for a new string of A bytes: DE = the room, HL = its descriptor |
| `$668E` | | makes room for A bytes without a descriptor: DE = the room |
| `$67D0` | `FRESTR` | gives back the string that is the current value: HL = its descriptor. `Type mismatch` if it is none |

## Files

A file's block is in the table that [`MAXFILES`](files-and-devices.md) makes. Its first byte is the mode, 0 for closed.

| Address | Name | What it does |
|---|---|---|
| `$6A0E` | | reads a file name at HL, an expression: `FILNAM` = the name, D = the device |
| `$6A6D` | | A = a file's number: HL = its block, A = its mode, Z if it is closed. BC is kept |
| `$6AFA` | | opens file 0, which `LOAD`, `SAVE` and the like use. Called by a disk ROM for `BLOAD`, `BSAVE` and `COPY` |
| `$6B24` | | closes file A. HL is kept |
| `$6C1C` | | closes every file and ends the use of a file for output |
| `$4AFF` | | output goes to the screen again: `PTRFIL` = 0, A = 0. BC, DE and HL are kept |
| `$7E6B` | | lays the memory out for A files, as `MAXFILES` does: HL = `NULBUF`. The stack is new |
| `$72E9` | | starts reading from tape, with `Device I/O error` on a failure. BC, DE and HL are kept |
| `$72D4` | | reads a byte from tape: A = it, the rest as above |
| `$7323` | | a new line, unless the cursor's column in `TTYPOS` is 0 |
| `$7328` | | a new line |

### Where a disk ROM goes on

A disk ROM takes the hooks for its statements. When it is done, or when it leaves the rest to BASIC, it jumps to one of these.

| Address | Comes from | What BASIC does there |
|---|---|---|
| `$6F1D` | H.POSD | looks for a device name in front of the `:` |
| `$6E41` | H.BAKU | goes on with the byte in C, which has been given back |
| `$6E92` | | the `BSAVE` statement, HL = its text. Its `call` for the name has the return address `$6E95`, which a disk ROM finds on the stack |
| `$6EC6` | | the `BLOAD` statement, in the same way with `$6EC9` |
| `$6F0B` | | one of the addresses behind `BSAVE` or `BLOAD`: DE = it |
| `$6EF4` | `BLOAD` | ends the statement, and starts the program with `,R` |
| `$739A` | H.BINL | closes file 0 and runs the program that was loaded |
| `$54F7` | `SAVE` | on the originals, turns line addresses in the program back into line numbers. In zerobas `SAVE` has already done that, so it is one `RET` |
| `$7D17` | H.RUNC | BASIC's start, from that hook on |
| `$7D2F` | H.RUNC | no routine: a word with the address of the routine that sets up the screen. [The start](disk-rom-host.md) tells how it is used |
| `$4173` | H.RUNC | runs the line in `BUF`, HL = `BUF` + 9 |

## Running and stopping

| Address | Name | What it does |
|---|---|---|
| `$406F` | `ERROR` | raises the error in E |
| `$475A` | | raises `Illegal function call`. `USR` goes here until `DEF USR` |
| `$409B` | `READYR` | goes to the prompt, with a new stack |
| `$4601` | `NEWSTT` | runs the statements at HL, which is on a `:` or on the end of a line |
| `$4253` | | makes the links between the program's lines anew, from `TXTTAB` |
| `$629A` | | clears everything as `RUN` does. The caller has set `TXTTAB`, `VARTAB`, `MEMSIZ` and `STKTOP`. HL = `TXTTAB` - 1 |
| `$73AC` | | runs the program in memory from its first line |
| `$6B9C` | | the end of a loader in a cartridge: reads what is left of file 0, usually nothing, and goes to the prompt |
| `$6CF3` | | the end of `BLOAD` with `,R` |

## The table of statements

From `$392E` there is a word for each statement, the address of its routine, in the order of the tokens from `$81` (`END`). Cartridges fetch two of them: `$39AE` for `PLAY` and `$39C0` for
`CALL`. The routine gets HL at the text behind the word.

`PLAY`'s own routine is at `$73E5`, which some programs call directly, and `WAIT`'s at `$401C`.

## Drawing

Programs compiled from BASIC call these with the coordinates already worked out. The colour is in `ATRBYT` (`$F3F2`), a point is in BC (x) and DE (y), and the other corner of a line is
in `GXPOS` (`$FCB3`) and `GYPOS` (`$FCB5`).

| Address | What it draws |
|---|---|
| `$57F5` | a point, `PSET` |
| `$58FC`, `$593C` | a line |
| `$5912` | a box, `LINE` with `B` |
| `$58C1` | a filled box, `LINE` with `BF` |
| `$59E3` | `PAINT`, with the border's colour in `BRDATR` (`$FCB2`) |
| `$5B19` | `CIRCLE`, from its radius on: HL is in the text there |

## Small pieces

Some programs use a few instructions of BASIC as if they were a routine. zerobas has the same effect at the same place:

| Address | Effect |
|---|---|
| `$3297` | takes HL from the stack and returns |
| `$401B` | returns, with every register kept |
| `$4D86` | goes to the address in HL |
| `$4EF8` | exchanges DE and HL, and A = NOT (A - C) |

## Where this comes from

Each entry was called on original machines in openMSX, and what came out of it written down: registers, the published work area and the screen. Nothing was read from the ROMs. Which programs need which address is in
[game programs that call undocumented addresses](../game-internal-addresses.md).

The list of addresses that the build holds in place is `PINS` in [pin_plan.py](../../tools/pin_plan.py). `make pin-check` fails when one of them is not at its address, or not on this page.

See also [BASIC's helpers in the BIOS table](interpreter-entries.md), [adding to BASIC](extension-hooks.md), [what BASIC offers a disk ROM](disk-rom-host.md) and
[where BASIC's code is](../basic-placement.md).
