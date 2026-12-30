<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Generations and countries

← [Concept pages](README.md) · [What MSX2 adds](../msx2/index.md)

A BASIC program written on one MSX usually runs on every later one. This page
lists where the same program does something else: some differences come with the
generation (MSX1, MSX2, MSX2+, turbo R), others with the country the machine was
made for. zerobas has these differences too, so a program does what it
does on the original machine.

They were found by running the same 52 programs on a Philips VG-8020 (MSX1),
Philips NMS 8250 (MSX2), Panasonic FS-A1WSX (MSX2+) and Panasonic FS-A1GT
(turbo R). On all of them zerobas gives the result of the machine beside it.

For single statements there is the keyword list, about 1,000 short checks of every MSX1 word, on the same four machines. Fewer than 30 of
them answer differently on a newer machine, and all of those are in the tables below or are something new that works
([`genlist_probe.out`](../../evidence/genlist_probe.out) names each one).

## The country

Every MSX2+ and turbo R was sold in Japan, so these also separate an MSX2+ from a
European MSX2.

| What | European | Japanese |
|---|---|---|
| [`PRINT USING`](../keywords/PRINT.md): a string field | `\  \` | `&  &` |
| the whole string | `&` | `@` |
| currency sign | `$$###` | `¥¥###` (the character code of `\`) |
| Frames a second at the start: `TIME`, `ON INTERVAL` | 50 | 60 |
| [`PLAY`](../keywords/PLAY.md): a quarter note at `T120` | 25 ticks | 30 ticks, the same half second |
| The first screen | `SCREEN 0` (the Philips VG-8230: `SCREEN 1`) | `SCREEN 1` |
| `WIDTH` of `SCREEN 0` at the start | 37 | 39 |
| The start-up text names the free memory | on MSX1, not on MSX2 | yes |
| [`GET DATE`](../keywords/GET.md) | day/month/year (the NMS 8250: month/day/year) | year/month/day |
| Border colour at the start, and the text of F6 | 4, `color 15,4,4` | 7, `color 15,4,7` |

The currency sign can differ inside Europe too: the German Sony HB-F700P takes
neither `$$` nor the yen sign, and prints `$$` as text.

**To print a column of text on every machine**, leave the string fields out:
`PRINT LEFT$(A$+SPACE$(10),10);` does what `\        \` and `&        &` do. Number
fields (`#`, `.`, `,`, `+`, `-`, `**`, `^^^^`) and `!` are the same everywhere.

### Switching between 50 and 60 Hz

From MSX2 on, a program can switch at any time: `VDP(10)=VDP(10) OR 2` gives 50 Hz
and `VDP(10)=VDP(10) AND 253` gives 60 Hz. BASIC does not follow the switch. A note
of `PLAY` keeps the number of ticks its machine was built for, so a tune
plays a fifth faster on a European machine at 60 Hz, and a sixth slower on a
Japanese one at 50 Hz; `TIME` and `ON INTERVAL` go on counting frames
([`playswitch.out`](../../evidence/playswitch.out): five machines, and zerobas
the same).

To wait a time in seconds, a program has to know the rate of the moment. On MSX2
and up `VDP(10) AND 2` is 2 at 50 Hz and 0 at 60 Hz. An MSX1 cannot switch this way:
there bit 7 of `PEEK(&H2B)` is set on a 50 Hz machine. `PEEK(&H2D)` is 0 on an
MSX1.

### Which machines zerobas is made for

Four generations, and for each an international, a European, a Japanese and a
Brazilian machine. The international and the Brazilian one are as the European one,
at 60 Hz; the Brazilian one has some other characters on the screen.

No MSX2+ or turbo R was sold outside Japan, so for those there is nothing to compare
with. What the hardware decides is as on the FS-A1WSX and the FS-A1GT: the statements,
the kanji font, F7. What the country decides is as on the European MSX2: `PRINT
USING`, the colours, 50 or 60 Hz, the first screen, its width and its text.

## The generation

| What | MSX1 | MSX2 | MSX2+ and turbo R |
|---|---|---|---|
| F7 at the start | `cload"` | `cload"` | `load"` |
| `VDP(1)` in `SCREEN 1` | 224 | 96 | 96 |
| [`PAD(n)`](../keywords/PAD.md): the highest `n` | 7 | 19 | 19 |
| [`PDL(n)`](../keywords/PDL.md), paddles | works | works | MSX2+ works, turbo R always 0 |
| `SET` with something it does not know | `Illegal function call` | `Syntax error` | `Syntax error` |
| `VPEEK`, `VPOKE` from 16384 to 32767 (above that `Overflow` on an MSX1), `WIDTH` above 40, `SCREEN` above 3, `BASE` above 19, `VDP(-1)` | `Illegal function call` | work | work |
| `COPY 5 TO "B"` | `Type mismatch` | `Syntax error` | `Syntax error` |
| `COLOR ,` and `COLOR 7,` | work | `Missing operand` | `Missing operand` |
| The tape: `CSAVE`, `CLOAD`, `MOTOR`, `CAS:` | yes | yes | MSX2+ yes, turbo R no |
| The [RAM disk](ram-disk.md): `CALL MEMINI`, `MEM:` | no | yes | yes |
| Disk BASIC, from the disk ROM | 1 | 1 | MSX2+ 1, turbo R 2 |
| The processor | Z80 | Z80 | MSX2+ Z80, turbo R [Z80 or R800](turbor-statements.md#which-processor-basic-runs-on) |
| `CALL PAUSE`, `PCMPLAY`, `PCMREC` | no | no | only the [turbo R](turbor-statements.md) |

An MSX2 has BASIC 2.0 or 2.1. The NMS 8250 has 2.1, whose [RAM disk](ram-disk.md)
uses the memory mapper: it is larger, and refuses small sizes that 2.0 takes. zerobas
follows 2.0 there. That and a little less room for the stack in 2.1 are the only differences found between the two
([`basic20vs21.out`](../../evidence/basic20vs21.out)).

The disk ROM has a version of its own. Disk BASIC 2 comes with MSX-DOS 2, which the
turbo R has built in: `CALL RAMDISK` makes a drive `H:` in the memory mapper, and
`CALL MKDIR`, `CHDIR`, `RMDIR` and `CHDRV` work with directories and drives
([measured](../../evidence/diskbasic2_probe.out)). A turbo R that starts from an ordinary, older disk uses MSX-DOS 1, and its BASIC is then Disk BASIC 1 ([which it takes](turbor-statements.md#which-processor-basic-runs-on)). zerobas's turbo R machines have it too
([its pages](../../disk2/docs/disk-basic.md)). On the others these words are a `Syntax error`. This RAM disk is
not the one of [`CALL MEMINI`](ram-disk.md).

New statements, and old ones that take more, are in
[What MSX2 adds](../msx2/index.md); each [keyword page](../keywords/README.md)
has a section "On MSX2 and up" where its statement changed.

## Evidence

[`country_probe.out`](../../evidence/country_probe.out) ·
[`usingregion.out`](../../evidence/usingregion.out) ·
[`playrate60.out`](../../evidence/playrate60.out) ·
[`playswitch.out`](../../evidence/playswitch.out) · the programs in
[`probes/programs`](../../probes/programs/run_programs.py)
