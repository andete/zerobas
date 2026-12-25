<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `CIRCLE` — draw a circle, an ellipse or an arc

> **Status (2026-10-09):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. A negative radius is
> drawn as on the VG-8020 (since 2026-10-27).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`CIRCLE (x,y),r,c` draws a circle of radius `r` around `(x,y)` on the graphics
screen. Optional arguments turn it into an arc (a start and an end angle) or
an ellipse (an aspect ratio). zerobas draws the same pixels as the Philips
VG-8020 — circles, ellipses, arcs and their radius lines — and raises the same
errors in every case we have measured.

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
  boundary still draw. The boundary was measured on the VG-8020.
- **Off the screen is not an error.** A centre at `(300,300)` or `(-5,-5)`
  draws whatever part is visible. Large radii work too: a radius of 256 or
  more is drawn exactly as on the reference.
- **The colour defaults to the foreground colour** and is checked, 0 to 15;
  each pixel takes the SCREEN 2 colour clash as [`PSET`](PSET.md) does.
- **After `CIRCLE`, the last point is the centre**, so `STEP` and
  `LINE -(x,y)` continue from there.
- **A stray argument after a complete list** (`CIRCLE(50,50),20,5,0.1,6.2,1,`)
  draws the circle first and *then* raises `Syntax error`, as on both
  references.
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

The errors measured for `CIRCLE` are {2, 5, 6, 13, 24}, the same on both
machines.

## On MSX2 and up

`CIRCLE` also draws in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up).

- **In `SCREEN 6` and `7` it is flattened to half its height**, because dots are half as wide there. The default comes from the work area:
  `ASPCT2` (`$F40D`) is the height out of 256, and from 256 on `ASPCT1` (`$F40B`) is the width out of 256.
- **It takes no operation.** The dots replace what is there, whatever the operation of the statement before was. The radius lines of a negative angle
  do use that one: after `PSET(1,1),1,XOR` they are drawn with `XOR`.
- **A radius line is drawn where the arc's end comes up, instead of that dot.** This shows with `XOR`, and in the last point: the centre in `SCREEN 5` and up.

Measured line by line on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas's MSX2 test machine gives the same answers, to the byte in video memory
([`drawstmt2_probe.py`](../../evidence/drawstmt2_probe.py), [`drawstmt2_probe.out`](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements; `make drawstmt2-acceptance`). The code is the one of `SCREEN 2`: the BIOS's `SETC` sets the dots, and `DOGRPH` (`$0085`) in the sub-ROM draws the radius lines.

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_circle.out`](../../evidence/kwdoc_circle.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

No known difference in what `CIRCLE` draws or answers. The one rung not yet
proven is **RAM usage**.

## What we found, and how

- **An arc's ends are counted, not computed** (2026-12-25). zerobas compared each dot with two boundaries it had worked out in 14 bits, in thirty
  work cells of its own. The references number the dots and keep two of those numbers in published cells. zerobas does the same now. `LINE` and
  `CIRCLE` together went from about 1,700 bytes to 1,010, and `CIRCLE` takes two thirds to four fifths of the VG-8020's time ([`drawspeed2_probe.out`](../../evidence/drawspeed2_probe.out)).
- **The details of a radius line** (fixed 2026-12-24). It comes instead of the arc's last dot, and it leaves the VDP's last point (`GXPOS`, `GYPOS`) at
  the line's lower end, in SCREEN 3 in blocks of 4 by 4. zerobas drew the dot as well and left the centre there. The default shape now comes from
  `ASPCT1` and `ASPCT2`, as on the VG-8020 ([`circgrp1_probe.out`](../../evidence/circgrp1_probe.out)).
- **A negative radius was error 5 here** (fixed 2026-10-27, D-CIRCNEGR). When
  the graphics slice was designed the reference seemed to hang on one, and
  Joost signed off on error 5 as a documented deviation on 2026-07-21
  ([spec-basic-graphics-g4.md](../spec-basic-graphics-g4.md) §9). Measured
  again, the VG-8020 finishes: it drops the radius's sign bit, so `-1` and
  `-5` take as long as 32767 and draw nothing on the screen, and `-32768` is
  the centre dot ([`circneg_run.out`](../../evidence/circneg_run.out), from
  [`circneg_probe.py`](../../evidence/circneg_probe.py)). Joost then ruled
  *"match the vg-8020"*.
- **`CIRCLE` arrived on 2026-07-21** (graphics slice G4), its pixel sets for
  circles of six sizes and four aspect ratios fitted against captures from the
  VG-8020 until every one matched. One belief did not survive: a "round on the
  screen" default aspect — the measured default is round in *pixels*
  ([spec-basic-graphics-g4.md](../spec-basic-graphics-g4.md)).
- **A radius of 256 or more drew pixels the reference does not** (fixed
  2026-08-16, D-CIRCOVF). A 16-bit product overflowed. Which answer is right
  had to be measured first: no circle centred on the screen can show it, so
  the test moves the centre off screen until the large part comes into view
  ([circovf-msx1-oracle.md](../circovf-msx1-oracle.md)).
- **The radius line of an arc ended one pixel off** near angle 0, and drew in
  a different column on a large off-screen arc (fixed 2026-08-17, D-ARCMASK
  and D-SPOKELINE). The second one turned out to be about `LINE`: the
  reference moves a line's off-screen end onto the screen before drawing
  ([spokeline-msx1-characterization.md](../spokeline-msx1-characterization.md)).
- **A dangling comma drew the circle and reported nothing** (fixed
  2026-08-23, D-CIRCMISS); both references raise `Missing operand` and draw
  nothing. The opposite case, a stray argument after a complete list, draws
  and then raises — that one was fixed the next day (D-CIRCTC,
  [spec-basic-circle-restructure.md](../spec-basic-circle-restructure.md)).
- **An angle past 2π was drawn** (fixed 2026-09-30, D-CIRCANGLE). The
  reference refuses it with error 5. The boundary took five rounds of
  measurement to pin down, because it is not 2π itself but 6.283245.

## Where it lives

`gr_circle` in [overflow/grstmt.asm](../../overflow/grstmt.asm) reads the arguments and draws, with the BIOS's `SCALXY`, `MAPXYC` and `SETC` for each
dot. It works in the published cells, `ASPECT` (`$F931`) to `CSCLXY` (`$F941`):

- `CNPNTS` is the number of dots in an eighth of the circle, the radius times .707107. The dots are numbered from the right,
  counterclockwise, so 8 × `CNPNTS` go round.
- `CSTCNT` and `CENCNT` are the numbers of the arc's two ends: the angle times .159155 times 8 × `CNPNTS`. A dot is drawn when its number is between them. If the end
  comes before the start they change places and `CPLOTF` is 255: then the dots outside are drawn.
- `CLINEF` says which of the two is a radius line, `ASPECT` is the shorter axis in 256ths, and `CSCLXY` which of the two axes that is.

After each statement these cells hold what the VG-8020 and the NMS 8250 have there
([`circcount_probe.out`](../../evidence/circcount_probe.out), 126 circles; [`circcells_probe.out`](../../evidence/circcells_probe.out)).

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make circcount-acceptance` — what `CIRCLE` leaves in its published cells, 126 circles against the VG-8020.
- `make circgrp1-acceptance` — radius lines, the last point and the default shape, against the VG-8020.
- `make graphics-acceptance` — whole bitmaps against the VG-8020: circles,
  ellipses, arcs, radius lines, large radii and off-screen centres.
- `make lineerr-acceptance` — the error order shared with the other drawing
  statements.
- `make kwsweep` — one row per form (circle, arc, `STEP`, aspect, default
  colour) and one error row per code.
- `make kwram` — the RAM-usage comparison.
- `make missing-acceptance`, row `cn-dot` — a radius of `-32768` is the
  centre dot.
