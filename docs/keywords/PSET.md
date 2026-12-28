<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PSET` — set one pixel on the graphics screen

> **Compared with the real machines:** no difference known.

## Summary

`PSET (x,y),c` sets the pixel at `(x,y)` to colour `c` on a graphics screen (SCREEN 2 or SCREEN 3). Leave the colour out
and the current foreground colour is used. It is the basic drawing statement; [`PRESET`](PRESET.md) is its twin with a
different default colour, and [`POINT`](POINT.md) reads a pixel back.

## Syntax

```
PSET [STEP](<x>,<y>)[,<colour>]
```

`x` runs 0 to 255 and `y` 0 to 191, in SCREEN 2 and in SCREEN 3 alike. With
`STEP`, the pair is an offset from the *last point* — the last point any
graphics statement used.

## Details

- **The colour clash is real, and reproduced.** SCREEN 2 stores one
  foreground colour per row of 8 pixels (x 0–7, 8–15, …). Setting a second
  pixel in the same group with another colour recolours the pixels already set
  there: `PSET(0,0),15:PSET(1,0),6` leaves *both* pixels in colour 6.
- **A colour equal to the group's background clears the pixel** instead of
  setting it, and leaves the group's colours alone.
- **A pixel that would fill its group in another colour becomes the
  background instead.** When the other seven pixels are already set,
  recolouring the foreground would repaint all eight; so the pixel's bit is
  cleared and its colour goes into the background half, and the seven keep
  theirs. After `LINE (40,40)-(47,40),2:PSET (40,40),3` the pixel at 40 is
  colour 3 and 41 to 47 stay 2.
- **Off-screen points are skipped silently.** `PSET(300,100)` or `PSET(-1,0)`
  draws nothing and raises no error; nothing is drawn at the edge either. The
  last point still moves to the unclipped `(300,100)`, so a following
  `STEP` counts from there.
- **SCREEN 3** (multicolour) uses the same 0–255 × 0–191 coordinates; each
  4×4 block of them is one dot of one colour, so `PSET(0,0),7` makes
  `POINT(3,3)` read 7. There is no colour clash in that mode.
- **The colour is checked, 0 to 15.** A fractional colour is truncated
  (`,1.6` is colour 1).
- **The screen mode is checked after the coordinates.** In SCREEN 0 or 1,
  `PSET` is `Illegal function call` — but a fault inside the coordinates
  (a string, an overflow) is reported first, and the last point has already
  moved to `(x,y)` when the error is raised. Both reference machines do it in
  that order.

| you write | you get |
|---|---|
| `PSET(10,10),16` or `,-1` | error 5, `Illegal function call` |
| `PSET(10,10)` in SCREEN 0 or 1 | error 5, `Illegal function call` |
| `PSET(99999,1)` | error 6, `Overflow` |
| `PSET(10,10),"A"`, `PSET STEP("A",1)` | error 13, `Type mismatch` |
| `PSET(10)`, `PSET(10,10`, `PSET STEP 1,1` | error 2, `Syntax error` |
| `PSET(10,10),` (comma, no colour) | error 24, `Missing operand` |

The errors of `PSET` are 2, 5, 6, 13 and 24.

## Example

```
10 SCREEN 2
20 PSET(10,10),15
30 PSET STEP(10,0),7
40 A=POINT(10,10):B=POINT(20,10)
50 PSET(0,0),15:PSET(1,0),6
60 C=POINT(0,0):D=POINT(1,0)
70 ON ERROR GOTO 100
80 PSET(5,5),16
90 SCREEN 0:PRINT A;B;C;D;E:END
100 E=ERR:RESUME NEXT
RUN
 15  7  6  6  5
```

`C` and `D` are both 6: the second `PSET` recoloured the first pixel, which
shares its 8-pixel group.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_pset.out)).

## Differences from the reference

None known.

## On MSX2 and up

`PSET` also draws in `SCREEN 4` to `8`. `SCREEN 4` works as `SCREEN 2`. In `SCREEN 5` and up every dot has its own colour, so there is no colour
clash, and an operation may follow:

```
PSET [STEP](<x>,<y>)[,[<colour>][,<operation>]]
```

| screen | x | y | colours |
|---|---|---|---|
| 5 | 0 to 255 | 0 to 211 | 0 to 15 |
| 6 | 0 to 511 | 0 to 211 | 0 to 3; 4 to 31 are taken too, 32 is error 5 |
| 7 | 0 to 511 | 0 to 211 | 0 to 15 |
| 8 | 0 to 255 | 0 to 211 | 0 to 255 |

- **The operation** says what happens with the dot that is there: `PSET` (when left out) replaces it, `PRESET` replaces it by the colour's
  opposite, and `AND`, `OR` and `XOR` combine the two colours bit by bit. With a `T` in front (`TPSET`, `TXOR`) colour 0 draws nothing.
- **It draws in the active page**, the second number of `SET PAGE`.
- A comma with nothing behind it is error 24, `Missing operand`. In `SCREEN 4` and below an operation is a `Syntax error`, after the dot is drawn.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_pset` in [basic/graphics.asm](../../basic/graphics.asm) parses the point
and colour, moves the last point and checks the screen mode. The BIOS sets the dot: `SCALXY`, `MAPXYC` and
[`SETC`](../bios/SETC.md). In `SCREEN 5` and up C-BIOS's sub-ROM does the whole statement.

The tests are `make fullclash-acceptance graphics-acceptance lineerr-acceptance kwsweep kwram`.
