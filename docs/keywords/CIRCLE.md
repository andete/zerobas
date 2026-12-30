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
  the upper-right quarter; `0,3.14` the top half. A start left out is 0, an end left out is the full circle, 2π ([measured](../../probes/basic/answers/edges4.bas)). If the end is smaller than the start, the arc runs through 0. A *negative* angle also draws a radius
  line from the centre to that end of the arc, so `-0.1,-1.57` draws a pie
  slice. When that end is off the screen, the line goes to the nearest dot on the edge, as [`LINE`](LINE.md) does it.
- **An angle is that of the round circle**, before the aspect flattens it: with aspect `.5`, 0.7854 ends the arc at the dot that
  would be at 45 degrees on the circle ([measured](../../probes/basic/answers/circle_ends.out)).
- **The angle limit is just above 2π.** An angle whose size is 6.283245 or
  more is `Illegal function call`; 6.28319 and everything near 2π below that
  boundary still draw. 
- **Off the screen is not an error.** A centre at `(300,300)` or `(-5,-5)`
  draws whatever part is visible, and large radii work too.
- **The colour defaults to the foreground colour** and is checked, 0 to 15;
  each pixel takes the SCREEN 2 colour clash as [`PSET`](PSET.md) does.
- **After `CIRCLE`, the last point is the centre**, also when the radius or the colour is refused ([measured](../../probes/basic/answers/drawedges.bas)), so `STEP` and
  `LINE -(x,y)` continue from there.
- **A stray argument after a complete list** (`CIRCLE(50,50),20,5,0.1,6.2,1,`)
  draws the circle first and *then* raises `Syntax error`.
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

The order of the dots shows where two of them share eight pixels. For each x of the rule below they are, counted from the centre to the right and down:
(y,-x), (-x,-y), (-y,x), (x,y), then (x,-y), (-y,-x), (-x,y), (y,x) ([compared](../../evidence/circgrp1_probe.out)).

## On MSX2 and up

`CIRCLE` also draws in `SCREEN 4` to `8` and [10 to 12](SCREEN.md#on-msx2-and-up), with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up).

- **In `SCREEN 6` and `7` it is flattened to half its height**, because dots are half as wide there. The default comes from the work area:
  `ASPCT2` (`$F40D`) is the height out of 256, and from 256 on `ASPCT1` (`$F40B`) is the width out of 256.
- **It takes no operation.** The dots replace what is there, whatever the operation of the statement before was. The radius lines of a negative angle
  do use that one: after `PSET(1,1),1,XOR` they are drawn with `XOR`. In `SCREEN 10` and `11` a dot sets the operation back to the plain one.
- **A radius line is drawn where the arc's end comes up, instead of that dot.** This shows with `XOR`, and in the last point, which is the centre then too ([measured](../../probes/basic/answers/setforms.msx2.bas)).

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

The tests are `make screensweep-acceptance circcount-acceptance circgrp1-acceptance graphics-acceptance lineerr-acceptance kwsweep statesweep-acceptance missing-acceptance`.

## Not measured

- The modes of the MSX2 and up: the section on them above has other sources.
- Radii of 8192 and up, where the sum runs over: [`circsum_probe`](../../evidence/circsum_probe.py) has those.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/circle_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/circle_rules.py --write` -->

**12 rules; 12 hold on the reference. Of the 1503 recorded outputs (each case's error, V, the last point's cells with the colour and the mode, and the picture): 1503 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The circle

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CIRCLE-CIRCLE** The dots of an eighth are those of the midpoint method, in steps of half a dot: from x = 0, y = 2r and a sum of 0 on, each step adds 2x + 1 to the sum and 1 to x; if the sum is not below 0 then, 2y - 1 is taken off it and 1 off y. At every whole x with x/2 not past y/2 a dot is set at (x/2, y/2), a half rounded up, and at the seven places that mirror it. | 16 | ✓ | ✓ |
| **R-CIRCLE-ASPECT** Below 1 the aspect makes the vertical distances from the centre shorter, from 1 on its inverse the horizontal ones. It counts in 256ths, cut, and the distance is rounded to the nearest dot, a half away from the centre. From 255/256 up to 1 nothing changes. | 14 | ✓ | ✓ |
| **R-CIRCLE-NEGATIVE** A radius below 0 is drawn without its sign bit: -32758 as 10. GXPOS keeps the number given. | 3 | ✓ | ✓ |
| **R-CIRCLE-OFF** Dots outside the picture are left out, without an error. | 7 | ✓ | ✓ |

#### 2. The centre

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CIRCLE-LAST** The centre becomes the last point before the mode is looked at; STEP counts from the old one, and an `@` may stand in front of it. | 5 | ✓ | ✓ |

#### 3. Arcs

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CIRCLE-ARC** The dots are counted from the right, counterclockwise, 8 * E of them, where E is the radius * .707107, cut. An angle is rounded to six digits and times .159155 of the round, cut. The arc has the dots from the count of the start up to that of the end; if the end's is the smaller one, it goes on through 0. The two end dots belong to it. | 18 | ✓ | ✓ |
| **R-CIRCLE-SPOKE** An angle below 0 counts without its sign, and a line goes from the centre to its dot, drawn as LINE does it: an end outside the picture goes to the nearest edge. | 11 | ✓ | ✓ |

#### 4. The colours

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CIRCLE-COLOUR** Each dot is set as PSET does it. Without a colour it is the foreground of COLOR. | 6 | ✓ | ✓ |
| **R-CIRCLE-MODE** In SCREEN 3 the dots are worked out in the same way and set their blocks. In SCREEN 0 and 1 CIRCLE is error 5, after the centre and the radius and before the colour. | 8 | ✓ | ✓ |

#### 5. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CIRCLE-NUMBER** A coordinate or a radius is -32768 to 32767, cut to a whole number, others are error 6; a string is error 13. The colour is 0 to 15, cut to a whole number: others are error 5, and from 32768 on error 6. An angle of 6.283245 or more, with or without its sign, is error 5, and so is an aspect of 0 or below. | 50 | ✓ | ✓ |
| **R-CIRCLE-FORM** A comma with nothing behind it is error 24, but error 2 behind the aspect or in its place. Other wrong forms are error 2. What stands behind the aspect gives its error when the circle is drawn. | 22 | ✓ | ✓ |
| **R-CIRCLE-ORDER** The errors come from left to right, one argument after the other. | 7 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kshp.py`](../../probes/basic/spec/kshp.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty `SCREEN 2` in `COLOR 15,4,4`, with the last point at (100,50), `A$` = `AB` and `A%` = 3. Afterwards it prints the error, the two pairs of the last point in the work area (`GXPOS`, `GYPOS`, `GRPACX`, `GRPACY`), the drawing colour and the mode, and a routine of our own prints every byte of the picture that is not as on an empty screen.
[Its results](../../evidence/KSH_run1.out) are compared with what the model in [`kshp_model.py`](../../probes/basic/spec/kshp_model.py) says must come out.
The cases, `[KSH CIRCLE 0]` and on:

- 0: `CIRCLE(100,100),0`, 1: `CIRCLE(100,100),1`, 2: `CIRCLE(100,100),2`, 3: `CIRCLE(100,100),3`, 4: `CIRCLE(100,100),4`, 5: `CIRCLE(100,100),5`, 6: `CIRCLE(100,100),7`, 7: `CIRCLE(100,100),10`, 8: `CIRCLE(100,100),13`, 9: `CIRCLE(100,100),20`, 10: `CIRCLE(100,100),37`, 11: `CIRCLE(100,100),50`, 12: `CIRCLE(100,100),90`, 13: `CIRCLE@(50,50),10`, 14: `CIRCLE(50,50),10.9,8`, 15: `CIRCLE (50,50),6,2`
- 16: `CIRCLE(100,100),30,8,,,.5`, 17: `CIRCLE(100,100),30,8,,,2`, 18: `CIRCLE(100,100),30,8,,,1`, 19: `CIRCLE(100,100),30,8,,,.3`, 20: `CIRCLE(100,100),30,8,,,3`, 21: `CIRCLE(100,100),30,8,,,.99`, 22: `CIRCLE(100,100),30,8,,,1.01`, 23: `CIRCLE(100,100),30,8,,,.1`, 24: `CIRCLE(100,100),30,8,,,10`, 25: `CIRCLE(100,100),30,8,,,.004`, 26: `CIRCLE(100,100),30,8,,,.001`, 27: `CIRCLE(100,100),30,8,,,300`, 28: `CIRCLE(100,100),30,8,,,1.4`, 29: `CIRCLE(100,100),30,8,,,.75`
- 30: `CIRCLE(100,100),20,8,0,1.57`, 31: `CIRCLE(100,100),20,8,1,2`, 32: `CIRCLE(100,100),20,8,2,1`, 33: `CIRCLE(100,100),20,8,3`, 34: `CIRCLE(100,100),20,8,,3`, 35: `CIRCLE(100,100),20,8,0,3.14`, 36: `CIRCLE(100,100),20,8,.1,6.2`, 37: `CIRCLE(100,100),20,8,0,0`, 38: `CIRCLE(100,100),20,8,1,1`, 39: `CIRCLE(100,100),20,8,6.28319,0`, 40: `CIRCLE(100,100),20,8,0,6.28`, 41: `CIRCLE(100,100),20,8,5,.5`, 42: `CIRCLE(100,100),20,8,1.5708,3.1416,.5`, 43: `CIRCLE(100,100),20,8,.5,2.5,2`, 44: `CIRCLE(100,100),5,8,1,2`, 45: `CIRCLE(100,100),1,8,1,2`, 46: `CIRCLE(100,100),47,8,.7,4.1`, 47: `CIRCLE(100,100),0,8,1,2`
- 48: `CIRCLE(100,100),20,8,-.1,-1.57`, 49: `CIRCLE(100,100),20,8,-1,2`, 50: `CIRCLE(100,100),20,8,1,-2`, 51: `CIRCLE(100,100),20,8,-2,-1`, 52: `CIRCLE(100,100),20,8,-3`, 53: `CIRCLE(100,100),20,8,,-3`, 54: `CIRCLE(100,100),20,8,-.0001,3`, 55: `CIRCLE(100,100),20,8,-1,-1`, 56: `CIRCLE(100,100),20,8,-1,-3,.5`, 57: `CIRCLE(100,100),20,8,-1,-3,2`, 58: `CIRCLE(100,100),20,8,-6.28,-3`
- 59: `CIRCLESTEP(5,6),10`, 60: `CIRCLE@STEP(5,6),4`, 61: `CIRCLE(30,30),8:LINE-(60,60),8`, 62: `PSET(20,20):CIRCLESTEP(10,0),5`, 63: `CIRCLE(30,30),8,8,-1,-2:LINE-(60,60),8`
- 64: `CIRCLE(300,300),160`, 65: `CIRCLE(-5,-5),20`, 66: `CIRCLE(0,0),30`, 67: `CIRCLE(128,96),120`, 68: `CIRCLE(300,300),5`, 69: `CIRCLE(250,185),20,8,-1,-6`, 70: `CIRCLE(280,100),40,8,-3.2,-4`
- 71: `CIRCLE(100,100),-32768`, 72: `CIRCLE(100,100),-32758`, 73: `CIRCLE(100,100),-32738,8`
- 74: `CIRCLE(50,50),9,4`, 75: `COLOR3,7:CIRCLE(50,50),9`, 76: `LINE(40,40)-(60,60),8,BF:CIRCLE(50,50),9,6`, 77: `CIRCLE(50,50),9,,,,.5`, 78: `CIRCLE(50,50),9,,1`, 79: `CIRCLE(50,50),9,,,2`
- 80: `SCREEN3:CIRCLE(50,50),20,8`, 81: `SCREEN3:CIRCLE(50,50),20,8,-1,-3`, 82: `SCREEN3:CIRCLE(50,50),3,8`, 83: `SCREEN0:CIRCLE(5,6),7`, 84: `SCREEN1:CIRCLE(5,6),7`, 85: `SCREEN0:CIRCLE(5,6),7,99`, 86: `SCREEN0:CIRCLE(5,6),"A"`, 87: `SCREEN0:CIRCLE(5,6),7,1/0`
- 88: `CIRCLE(32768,50),5`, 89: `CIRCLE(-32769,50),5`, 90: `CIRCLE(1.9,50),5`, 91: `CIRCLE("A",50),5`, 92: `CIRCLE(A$,50),5`, 93: `CIRCLE(1/0,50),5`, 94: `CIRCLE(A%,50),5`, 95: `CIRCLE(50,32768),5`, 96: `CIRCLE(50,-32769),5`, 97: `CIRCLE(50,1.9),5`, 98: `CIRCLE(50,"A"),5`, 99: `CIRCLE(50,A$),5`, 100: `CIRCLE(50,1/0),5`, 101: `CIRCLE(50,A%),5`, 102: `CIRCLE(50,50),32768`, 103: `CIRCLE(50,50),-32769`, 104: `CIRCLE(50,50),1.9`, 105: `CIRCLE(50,50),"A"`, 106: `CIRCLE(50,50),A$`, 107: `CIRCLE(50,50),1/0`, 108: `CIRCLE(50,50),A%`, 109: `CIRCLE(50,50),5,15`, 110: `CIRCLE(50,50),5,15.9`, 111: `CIRCLE(50,50),5,16`, 112: `CIRCLE(50,50),5,256`, 113: `CIRCLE(50,50),5,-1`, 114: `CIRCLE(50,50),5,-.9`, 115: `CIRCLE(50,50),5,32768`, 116: `CIRCLE(50,50),5,"A"`, 117: `CIRCLE(50,50),5,1/0`, 118: `CIRCLE(50,50),5,8,6.28324`, 119: `CIRCLE(50,50),5,8,6.283244`, 120: `CIRCLE(50,50),5,8,6.283245`, 121: `CIRCLE(50,50),5,8,-6.283244`, 122: `CIRCLE(50,50),5,8,-6.283245`, 123: `CIRCLE(50,50),5,8,7`, 124: `CIRCLE(50,50),5,8,1E20`, 125: `CIRCLE(50,50),5,8,"A"`, 126: `CIRCLE(50,50),5,8,1/0`, 127: `CIRCLE(50,50),5,8,1E-20`, 128: `CIRCLE(50,50),5,8,1,6.283244`, 129: `CIRCLE(50,50),5,8,1,6.283245`, 130: `CIRCLE(50,50),5,8,1,"A"`, 131: `CIRCLE(50,50),5,8,1,1/0`, 132: `CIRCLE(50,50),5,8,,,0`, 133: `CIRCLE(50,50),5,8,,,-1`, 134: `CIRCLE(50,50),5,8,,,1E-20`, 135: `CIRCLE(50,50),5,8,,,1E20`, 136: `CIRCLE(50,50),5,8,,,"A"`, 137: `CIRCLE(50,50),5,8,,,1/0`
- 138: `CIRCLE`, 139: `CIRCLE(9,9)`, 140: `CIRCLE(9,9),`, 141: `CIRCLE(9,9)5`, 142: `CIRCLE9,9,5`, 143: `CIRCLE(9,9),,8`, 144: `CIRCLESTEP1,1,5`, 145: `CIRCLE(9),5`, 146: `CIRCLE(9,9),5,`, 147: `CIRCLE(9,9),5,8,`, 148: `CIRCLE(9,9),5,8,1,`, 149: `CIRCLE(9,9),5,8,1,2,`, 150: `CIRCLE(9,9),5,,,,`, 151: `CIRCLE(9,9),5,8,1,2,1,`, 152: `CIRCLE(9,9),5,8,1,2,1,1`, 153: `CIRCLE(9,9),5 8`, 154: `CIRCLE(9,9),5,8X`, 155: `CIRCLE(9,9),5,8,1X`, 156: `CIRCLE(9,9),5,8,1,2X`, 157: `CIRCLE(9,9),5,8,1,2,1X`, 158: `CIRCLE(9,9),5,,,,,`, 159: `CIRCLE=1`
- 160: `CIRCLE(99999,1/0),5`, 161: `CIRCLE(9,9),99999,16`, 162: `CIRCLE(9,9),5,16,7`, 163: `CIRCLE(9,9),5,8,7,1/0`, 164: `CIRCLE(9,9),5,8,1,7,0`, 165: `CIRCLE(9,9),5,8,1,2,0`, 166: `CIRCLE(9,9),1/0`
