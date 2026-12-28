<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The graphics calls — points, characters and `PAINT` in the BIOS

`PSET`, `LINE`, `CIRCLE`, `PAINT` and `DRAW` reach the screen through a small set of BIOS calls. They work on one current position and one colour. You turn a
coordinate into the position, step it a point at a time, and read or set the point there.

This page is about `SCREEN 2` (256 x 192 points, two colours in each row of 8) and `SCREEN 3` (64 x 48 blocks of 4 x 4 points, any colour each). The
screens of MSX2 and up are drawn by [calls of the sub-ROM](../msx2/index.md).

## The position and the colour

| Address | Name | Holds |
|---|---|---|
| `$F92A` | `CLOC` | the address in video memory of the byte with the point |
| `$F92C` | `CMASK` | which bits of that byte are the point. `SCREEN 2`: one bit, `$80` the leftmost. `SCREEN 3`: `$F0` or `$0F` |
| `$F3F2` | `ATRBYT` | the colour |

| Call | Does |
|---|---|
| [`SCALXY`](../bios/SCALXY.md) | keeps a coordinate inside the screen; in `SCREEN 3` also divides it by 4 |
| [`MAPXYC`](../bios/MAPXYC.md) | makes a coordinate the position |
| [`FETCHC`](../bios/FETCHC.md), [`STOREC`](../bios/STOREC.md) | read, set the position itself |
| [`SETATR`](../bios/SETATR.md) | sets the colour; the carry is set for 16 and up |

## Moving

| Call | Does |
|---|---|
| [`RIGHTC`](../bios/RIGHTC.md), [`LEFTC`](../bios/LEFTC.md), [`UPC`](../bios/UPC.md), [`DOWNC`](../bios/DOWNC.md) | one point; they do not look for the edge of the screen |
| [`TUPC`](../bios/TUPC.md), [`TDOWNC`](../bios/TDOWNC.md) | one point up, down; at the edge they stay and set the carry |

## Reading and setting points

| Call | Does |
|---|---|
| [`READC`](../bios/READC.md) | the colour of the point |
| [`SETC`](../bios/SETC.md) | sets the point |
| [`NSETCX`](../bios/NSETCX.md) | sets a row of points to the right |

In `SCREEN 2` the eight points of a byte share two colours, a foreground and a background. So setting a point can recolour its neighbours. `SETC` goes by the first of these rules that fits:

1. The colour is the background already: the point becomes background.
2. The colour is the foreground already: the point becomes foreground.
3. All seven other points are foreground: the point becomes background, and the background takes the colour.
4. Otherwise the point becomes foreground, and the foreground takes the colour.

The colour byte is looked up at the address of the pattern byte with bit 13 flipped (`XOR $2000`), wherever the tables are. That fits the usual place of the tables, patterns at
`$0000` and colours at `$2000`. When you move the tables another way, the colours go to the wrong place.

## Characters

[`GRPPRT`](../bios/GRPPRT.md) draws the character in A at `GRPACX` and `GRPACY` (`$FCB7`, `$FCB9`), with the font that `CGPNT` points at, in the foreground colour `FORCLR`. It
moves 8 points to the right, 32 in `SCREEN 3`, and goes to a new line at the edge. `PRINT #` to [`"GRP:"`](files-and-devices.md#devices) uses it.

## `PAINT`

| Call | Does |
|---|---|
| [`PNTINI`](../bios/PNTINI.md) | sets the border colour. In `SCREEN 2` that is always the colour you paint with |
| [`SCANR`](../bios/SCANR.md) | to the right: skips points of the border colour, then counts the points before the next one, and paints them if asked |
| [`SCANL`](../bios/SCANL.md) | the same to the left, always painting |

## Interrupts

Every call that touches video memory returns with the interrupts **on**. The others leave them as they were.

## Differences from the reference

Two flag bits after `SETC` that no document describes. On MSX2 and up, a `CMASK` with several bits set, which only a program that uses `STOREC` can make, sets other points
([details](../bios/NSETCX.md)).

## Where this comes from

The addresses and names come from the published MSX2 Technical Handbook. What a call does with them was measured by calling it on the
original machines in openMSX and on zerobas; the original is the VG-8020, alone and with a disk interface. Each call's own page has the measurements.

See also [the BIOS](bios.md), [screen modes](screen-modes.md) and [`GTASPC`](../bios/GTASPC.md), the size of a point for `CIRCLE`.
