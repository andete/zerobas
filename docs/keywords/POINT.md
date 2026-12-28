<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `POINT` — the colour of one pixel

> **Compared with the real machines:** no difference known.

## Summary

`POINT(x,y)` returns the colour number, 0 to 15, of the pixel at `(x,y)` on the graphics screen — the reading half of
[`PSET`](PSET.md). A point off the screen returns −1.

## Syntax

```
POINT([STEP](<x>,<y>))
```

A function: it is used inside an expression, `C=POINT(10,20)`. `STEP` makes
the pair an offset from the last point drawn.

## Details

- **A set pixel returns its group's foreground colour; an unset pixel returns
  the group's background colour.** In SCREEN 2 colours belong to rows of
  8 pixels, so after `PSET(50,50),9`, `POINT(50,50)` is 9 and its unset
  neighbour `POINT(51,50)` is 4, the background.
- **Off the screen, the answer is −1**, not an error: `POINT(300,300)` is −1.
- **`POINT STEP(0,0)`** reads the pixel at the last point; after
  `PSET(50,50),9` it is 9.
- **`POINT` does not move the last point.** Neither of the two last-point
  pairs in the work area changes, on screen, off screen or through `STEP` .
- **SCREEN 3** works too: there each 4×4 block of coordinates is one dot, so
  every point of a block reads the block's colour.
- **No screen-mode check.** Unlike the drawing statements, `POINT` raises no
  error in SCREEN 0; what it returns there depends on what is on the screen
  and is not meaningful.

| you write | you get |
|---|---|
| `POINT(300,300)` | −1 |
| `POINT(1)` | error 2, `Syntax error` |
| `POINT("A",1)` | error 13, `Type mismatch` |

The errors of `POINT` are 2 and 13.

## Example

```
10 SCREEN 2
20 PSET(50,50),9
30 A=POINT(50,50):B=POINT(51,50)
40 C=POINT(300,300)
50 D=POINT STEP(0,0)
60 SCREEN 0
70 PRINT A;B;C;D
80 ON ERROR GOTO 110
90 PRINT POINT("A",1)
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
 9  4 -1  9
Error 13
```

`D` is 9 because the `POINT(300,300)` before it did not move the last point
away from `(50,50)`.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_point.out)).

## Differences from the reference

None known.

## On MSX2 and up

`POINT` also reads in `SCREEN 4` to `8`: 0 to 15 in `SCREEN 5` and `7`, 0 to 3 in `SCREEN 6`, 0 to 255 in `SCREEN 8`, from the active page. Outside the
screen it is -1: from x = 256 (512 in `SCREEN 6` and `7`) and from y = 212.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The dot is read by the BIOS (`SCALXY`, `MAPXYC` and `READC`), on MSX1 as well.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ev_f_point` in [basic/graphics.asm](../../basic/graphics.asm) parses the point and answers −1 off screen; the BIOS's `MAPXYC` and
`READC` find the pixel and its colour.

The tests are `make graphics-acceptance lineerr-acceptance kwsweep kwram`.
