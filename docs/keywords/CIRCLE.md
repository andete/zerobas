<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `CIRCLE` — draw a circle, an ellipse or an arc

> **Compared with the real machines:** no difference known.

## Summary

`CIRCLE (x,y),r,c` draws a circle of radius `r` around `(x,y)` on the graphics screen. Optional arguments turn it into
an arc (a start and an end angle) or an ellipse (an aspect ratio).

## Syntax

```
CIRCLE [STEP](<x>,<y>),<radius>[,[<colour>][,[<start>][,[<end>][,<aspect>]]]]
```

Any optional argument can be skipped with an empty comma:
`CIRCLE(100,100),20,,,,.5` is a default-colour ellipse.

## Details

- An `@` may stand in front of the centre, `CIRCLE @(50,50),10`: it changes nothing.

- **A circle is pixel-round.** With the default aspect, a radius of 20 is
  41 pixels wide and 41 high. A radius of 0 sets just the centre.
- **A negative radius loses its sign bit.** `-1` is drawn as 32767 (a huge
  circle, entirely off the screen, which takes a long time to draw and shows
  nothing), and `-32768` as 0, the centre dot. A radius beyond -32768..32767
  is `Overflow`.
- **The aspect squashes one axis.** Below 1 the circle keeps its width and
  gets flatter (`.5` halves the height); above 1 it keeps its height and gets
  narrower. An aspect of 0 or below is error 5.
- **Angles are in radians, counter-clockwise from 3 o'clock.** `0,1.57` draws
  the upper-right quarter; `0,3.14` the top half. If the end is smaller than
  the start, the arc runs through 0. A *negative* angle also draws a radius
  line from the centre to that end of the arc, so `-0.1,-1.57` draws a pie
  slice.
- **The angle limit is just above 2π.** An angle whose size is 6.283245 or
  more is `Illegal function call`; 6.28319 and everything near 2π below that
  boundary still draw. 
- **Off the screen is not an error.** A centre at `(300,300)` or `(-5,-5)`
  draws whatever part is visible, and large radii work too.
- **The colour defaults to the foreground colour** and is checked, 0 to 15;
  each pixel takes the SCREEN 2 colour clash as [`PSET`](PSET.md) does.
- **After `CIRCLE`, the last point is the centre**, so `STEP` and
  `LINE -(x,y)` continue from there.
- **A stray argument after a complete list** (`CIRCLE(50,50),20,5,0.1,6.2,1,`)
  draws the circle first and *then* raises `Syntax error`, as.
- **SCREEN 3 works too;** in SCREEN 0 or 1 `CIRCLE` is
  `Illegal function call`, checked after the centre and radius.

| you write | you get |
|---|---|
| `CIRCLE(100,100),20` in SCREEN 0 or 1 | error 5, `Illegal function call` |
| `CIRCLE(99,99),5,16` (colour) | error 5, `Illegal function call` |
| `CIRCLE(99,99),5,1,7` (angle) | error 5, `Illegal function call` |
| `CIRCLE(99,99),5,1,,,-1` (aspect) | error 5, `Illegal function call` |
| `CIRCLE(32768,0),10`, `CIRCLE(0,0),32768` | error 6, `Overflow` |
| `CIRCLE(99,99),"A"` | error 13, `Type mismatch` |
| `CIRCLE(99,99)`, `CIRCLE STEP 1,1,5` | error 2, `Syntax error` |
| `CIRCLE(99,99),5,` (comma, nothing after) | error 24, `Missing operand` |

## Example

```
10 SCREEN 2
20 CIRCLE(50,50),10,15
30 A=POINT(60,50):B=POINT(50,50)
40 CIRCLE(150,50),10,7,0,1.57
50 C=POINT(160,50):D=POINT(140,50)
60 CIRCLE(100,120),20,13,,,.5
70 E=POINT(120,120):F=POINT(100,140)
80 ON ERROR GOTO 110
90 CIRCLE(99,99),5,16
100 SCREEN 0:PRINT A;B;C;D;E;F;G:END
110 G=ERR:RESUME NEXT
RUN
 15  4  7  4  13  4  5
```

The circle's rim is drawn and its centre is not (15, 4); the arc reaches its
right-hand point but not its left (7, 4); the flattened ellipse reaches out
20 to the side but not 20 down (13, 4).

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_circle.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## On MSX2 and up

`CIRCLE` also draws in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up).

- **In `SCREEN 6` and `7` it is flattened to half its height**, because dots are half as wide there. The default comes from the work area:
  `ASPCT2` (`$F40D`) is the height out of 256, and from 256 on `ASPCT1` (`$F40B`) is the width out of 256.
- **It takes no operation.** The dots replace what is there, whatever the operation of the statement before was. The radius lines of a negative angle
  do use that one: after `PSET(1,1),1,XOR` they are drawn with `XOR`. In `SCREEN 10` and `11` a dot sets the operation back to the plain one.
- **A radius line is drawn where the arc's end comes up, instead of that dot.** This shows with `XOR`, and in the last point: the centre in `SCREEN 5` and up.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The code is the one of `SCREEN 2`: the BIOS's `SETC` sets the dots, and `DOGRPH` (`$0085`) in the sub-ROM draws the radius lines.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_circle` in [basic/circle.asm](../../basic/circle.asm) reads the arguments and draws, with the BIOS's `SCALXY`, `MAPXYC` and `SETC` for each
dot. It works in the published cells, `ASPECT` (`$F931`) to `CSCLXY` (`$F941`):

- `CNPNTS` is the number of dots in an eighth of the circle, the radius times .707107. The dots are numbered from the right,
  counterclockwise, so 8 × `CNPNTS` go round.
- `CSTCNT` and `CENCNT` are the numbers of the arc's two ends: the angle times .159155 times 8 × `CNPNTS`. A dot is drawn when its number is between them. If the end
  comes before the start they change places and `CPLOTF` is 255: then the dots outside are drawn.
- `CLINEF` says which of the two is a radius line, `ASPECT` is the shorter axis in 256ths, and `CSCLXY` which of the two axes that is.

After each statement these cells hold what the VG-8020 and the NMS 8250 have there
([`circcount_probe.out`](../../evidence/circcount_probe.out), 126 circles; [`circcells_probe.out`](../../evidence/circcells_probe.out)).

The tests are `make screensweep-acceptance circcount-acceptance circgrp1-acceptance graphics-acceptance lineerr-acceptance kwsweep kwram missing-acceptance`.
