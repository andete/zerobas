<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PRESET` — erase one pixel on the graphics screen

> **Compared with the real machines:** no difference known.

## Summary

`PRESET (x,y)` erases the pixel at `(x,y)` by drawing it in the background colour. Given a colour, `PRESET (x,y),c` does
exactly what [`PSET`](PSET.md)`(x,y),c` does. The two statements differ only in the colour they use when none is given:
`PSET` uses the foreground colour, `PRESET` the background colour.

## Syntax

```
PRESET [STEP](<x>,<y>)[,<colour>]
```

The same shape as `PSET`: `x` 0 to 255, `y` 0 to 191, `STEP` makes the pair
an offset from the last point.

## Details

- **Without a colour, the background colour is used** — the one `COLOR` set.
  On a normal screen that clears the pixel's bit, so `POINT` then reads the
  background colour and the pixel's neighbours keep theirs.
- **With a colour, it is `PSET`.** `PRESET(3,3),9` sets the pixel in colour 9,
  colour clash and all; see [`PSET`](PSET.md) for how SCREEN 2's 8-pixel
  colour groups behave.
- **`STEP`, off-screen points, SCREEN 3, the colour range and the order of
  the checks** are all as for `PSET`: an off-screen point is skipped without
  an error, and in SCREEN 0 or 1 the statement is `Illegal function call`.

| you write | you get |
|---|---|
| `PRESET(10,10)` in SCREEN 0 or 1 | error 5, `Illegal function call` |
| `PRESET(10,10),16` | error 5, `Illegal function call` |
| `PRESET("A",10)`, `PRESET(10,10),"A"` | error 13, `Type mismatch` |
| `PRESET(10,10`, `PRESET STEP 1,1` | error 2, `Syntax error` |

A coordinate out of range (error 6) and a comma with nothing behind it (error 24) were measured for `PSET` only.

## Example

```
10 SCREEN 2
20 PSET(10,10),15:PSET(20,10),15
30 PRESET(10,10)
40 PRESET(30,10),9
50 A=POINT(10,10):B=POINT(20,10)
60 C=POINT(30,10)
70 SCREEN 0:PRINT A;B;C
80 ON ERROR GOTO 110
90 PRESET(1,1)
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
 4  15  9
Error 5
```

The erased pixel reads 4, the background; its neighbour keeps 15; the
`PRESET` with a colour drew in 9. Line 90 runs in SCREEN 0, where graphics
statements are refused.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_preset.out)).

## Differences from the reference

None known.

## On MSX2 and up

As [`PSET`](PSET.md#on-msx2-and-up): `SCREEN 4` to `8`, and in `SCREEN 5` and up an operation behind the colour, `PRESET(10,20),,XOR`. The
background colour is still what it takes when none is given.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_preset` in [basic/graphics.asm](../../basic/graphics.asm), which differs
from `ex_pset` only in where the default colour comes from; the rest is on the [`PSET`](PSET.md#in-zerobas) page.

The tests are `make graphics-acceptance lineerr-acceptance kwsweep kwram`.
