<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# The memory map — where BASIC keeps things in RAM

> **Compared with the real machines:** program, variables and arrays sit at the same addresses and cost the same
> bytes. Without a disk, `HIMEM` is `&HF380`, `FRE(0)` 28815 and `FRE("")` 200, as on the VG-8020; with one `&HDE77`,
> 23430 and 200, as on the National CF-3300 ([measured](../../evidence/AE_diskhost_fre.out)). Who writes which part of
> high RAM, and when, is in the generated [high RAM atlas](../ram-atlas.md).

## Summary

BASIC's RAM starts at `&H8000`. The program
starts at the bottom, its variables and arrays follow it, the stack and the
string space hang down from the top, and what lies between them is the free
memory `FRE(0)` reports. Above BASIC's top (`HIMEM`) come file buffers, the
disk system's work area on a disk machine, and from `&HF380` the system work
area, where the BIOS and BASIC keep their published variables.

## How it works

### From the bottom up

| region | starts at (published cell) | grows | |
|---|---|---|---|
| program text | `TXTTAB` `$F676` | up | `$8001`, or higher when a cartridge has taken memory at the bottom |
| simple variables | `VARTAB` `$F6C2` | up | after the program |
| arrays | `ARYTAB` `$F6C4` | up | after the variables |
| free memory | `STREND` `$F6C6` | — | after the arrays |
| stack: `FOR` and `GOSUB`, expressions | `STKTOP` `$F674` | down | below the string space |
| string space (`CLEAR n`) | `MEMSIZ` `$F672` (its top) | down | below the file blocks |
| file blocks (`MAXFILES`) | `FILTAB` `$F860` | — | right under `HIMEM` |
| the top of BASIC's memory | `HIMEM` `$FC4A` | — | `$F380` without a disk, `$DE77` with one |
| system work area | `$F380` | — | used by the BIOS and BASIC |

A variable takes 3 bytes and its value: 2 for an integer, 4 for a single, 8 for a double, 3 for a string. An array takes only the value per element, plus 8 with one dimension.

At the start, without a disk, two file blocks of 265 bytes lie under `$F380`: file 1, and file 0 for `LOAD` and `SAVE`. Below them are a small table with their
addresses, 200 bytes of strings (`MEMSIZ` is `$F168`), and the stack (`STKTOP` is `$F0A0`).

### The stack

One region, growing down from `STKTOP`, holds the Z80
stack, the `FOR` and `GOSUB` frames and expression work. Reaching the arrays is
`Out of memory` (error 7). `STKTOP` is `HIMEM` − 2 − 267 × (`MAXFILES` + 1) − the string space.
`CLEAR` wants 160 bytes between the end of the program and `STKTOP`, `MAXFILES` 139; less is `Out of memory`.

A running `FOR` takes 25 bytes, a `GOSUB` 7, and a `DEF FN` call 14 ([measured](../../probes/basic/answers/datafn.bas)).
`GOSUB` runs out of memory after the same number of calls as on the VG-8020 and
CF-3300; the NMS 8250, with BASIC 2.1, keeps a little more in reserve.

**The stack hook.** Whenever BASIC sets up its stack anew it first calls the
published hook `H.STKE` (`&HFEDA`, normally a plain `RET`), so a program or
a cartridge can take over at that moment. `CLEAR`, `NEW`, `LOAD`, `RUN`, typing a program line and
an error each call it once, and so does the start of BASIC, after the
banner; a statement typed without a line number, `GOTO`, `STOP`, `CONT` and
the end of a program do not. An error that a handler gets keeps the open `FOR`s and `GOSUB`s all the same.

### What moves the boundaries

| statement | effect |
|---|---|
| `CLEAR n` | string space becomes n bytes; the stack top moves down by the difference, and `FRE(0)` with it |
| `CLEAR n,top` | `HIMEM` becomes `top`, `&H8000` to `&HF380` whatever it was at start-up; refused when the program and string space would not fit. |
| `MAXFILES=n` | 267 bytes of `FRE(0)` per channel, 0 to 15; `FRE("")` unchanged; open files are closed and variables cleared |
| `DIM`, a new variable | `ARYTAB`/`STREND` move up |
| a program edit | everything above the program moves; variables are cleared |
| `RUN`, `NEW`, `CLEAR` | variables cleared; the string-space size is kept |

### What things cost

`CLEAR 1000` takes 800 bytes of `FRE(0)`, `DIM A(100)` 816 and `DIM A%(100)` 210; a 100-character string 6, plus 100 of
the string space; a program of ten lines about 270
([measured](../../evidence/fremem_run.out)). `FRE(0)` also depends on how deep the expression is that
reads it, a few bytes for each level, so compare
readings taken by the same statement (see [`FRE`](../keywords/FRE.md)).

### The disk's work area

A disk ROM lowers `HIMEM` to `$DE77` when it starts, and uses the 5385 bytes above it. Two keys held during the start give memory back:

- **SHIFT** leaves the disk system out: `HIMEM` is `$F380`, and there is no Disk BASIC.
- **CTRL** keeps one drive instead of two: `HIMEM` is `$E48D`, 1558 bytes more.

MSX-DOS uses memory that is BASIC's otherwise. The two never run together (see [msx-dos.md](msx-dos.md)).

### The published variables

Programs `PEEK` and `POKE` the system work area by its documented addresses, and zerobas has the cells there: the
pointers above, `CURLIN` (`$F41C`), `ERRLIN`, `ERRFLG`, `ONELIN`,
`DEFTBL`, `USRTAB`, `VALTYP`, and the BIOS's own (cursor, colours,
`JIFFY`, the key buffer). [This list](../ram-map.md) has every cell and hook that has a name, with what it is for, and
[the high RAM atlas](../ram-atlas.md) shows who writes what, and when, on each machine.

Some cells that BASIC only uses while it works on a statement, such as `TEMP` and `DECCNT`, can hold something else than on the originals.

## Example

```
10 T=0:V=0:A=0:S=0
20 T=PEEK(&HF676)+256*PEEK(&HF677)
30 V=PEEK(&HF6C2)+256*PEEK(&HF6C3)
40 A=PEEK(&HF6C4)+256*PEEK(&HF6C5)
50 DIM Q(9)
60 S=PEEK(&HF6C6)+256*PEEK(&HF6C7)
70 PRINT T;A-V;S-A
80 X=PEEK(&HF678)+256*PEEK(&HF679)
90 PRINT HEX$(X)
100 CLEAR 500:PRINT FRE("")
RUN
 32769  44  88
F67A
 500
```

The program starts at `&H8001` (32769); four numeric variables take 44 bytes
and `Q(9)` 88; `TEMPPT` points at the empty temporary pool; `CLEAR 500` makes
a 500-byte string space. Nothing here depends on `HIMEM`.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_memory-map.out)).

## Differences from the reference

- **`DIM` leaves two bytes more unused**: the longest array that fits leaves 126 bytes of `FRE(0)` on the VG-8020, 128 here
  ([`freemem_probe.out`](../../evidence/freemem_probe.out)). A program line is stored to exactly the VG-8020's edge
  ([measured](../../probes/basic/basic_probe_dimedge.py)).

## In zerobas

Every cell is declared in [basic/sysvars.inc](../../basic/sysvars.inc) or [disk/equates.inc](../../disk/equates.inc). `mem_layout` in
[basic/main.asm](../../basic/main.asm) works out `MEMSIZ` and `STKTOP` when the machine starts and after `CLEAR` and `MAXFILES`. `CLEAR` is in
[basic/clear.asm](../../basic/clear.asm).

The tests are `make memedge-acceptance txtceil-acceptance ctllim-acceptance parennest-acceptance clearpool-acceptance binfre-acceptance fcb0-acceptance diskfre-acceptance`.

## Related pages

- Keywords: [`FRE`](../keywords/FRE.md), [`CLEAR`](../keywords/CLEAR.md),
  [`VARPTR`](../keywords/VARPTR.md), [`PEEK`](../keywords/PEEK.md),
  [`POKE`](../keywords/POKE.md), [`DIM`](../keywords/DIM.md),
  [`OPEN`](../keywords/OPEN.md) (`MAXFILES`), [`USR`](../keywords/USR.md),
  [`BLOAD`](../keywords/BLOAD.md).
- Concepts: [strings-and-string-space.md](strings-and-string-space.md),
  [variables.md](variables.md), [program-text.md](program-text.md),
  [files-and-devices.md](files-and-devices.md), [msx-dos.md](msx-dos.md).
- More keywords: [`GOSUB`](../keywords/GOSUB.md).
- Generated maps: [docs/ram-map.md](../ram-map.md) (zerobas's declared cells) and [docs/ram-atlas.md](../ram-atlas.md)
  (who writes each range of high RAM, at which moment, on each machine -- measured).
