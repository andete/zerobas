<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `LINE` — draw a line, a box or a filled box

> **Compared with the real machines:** no difference known.

## Summary

`LINE (x1,y1)-(x2,y2),c` draws a straight line between two points on the graphics screen. Add `,B` and it draws the
outline of the box with those two corners; add `,BF` and it fills the box.

This page is about the graphics statement. `LINE INPUT` is a different
statement that happens to start with the same word: when `INPUT` follows
`LINE`, the line is read from the keyboard or a file instead.

## Syntax

```
LINE [[STEP](<x1>,<y1>)]-[STEP](<x2>,<y2>)[,[<colour>][,B|,BF]]
```

The `-` and the second point are required. The colour may be skipped with an
empty comma (`LINE(0,0)-(9,9),,B`). With one comma, `LINE(0,0)-(9,9),B`,
the `B` is a variable: a line in colour B.

## Details

- An `@` may stand in front of the first point, `LINE @(10,10)-(20,20)`: it changes nothing. In front of the second it is error 2.

- **The first point is optional.** `LINE -(x2,y2)` continues from the last
  point, so a series of `LINE -` statements draws a connected path.
- **Two `STEP`s chain.** In `LINE STEP(a,b)-STEP(c,d)` the first offset counts
  from the last point and the second from the first end: after `PSET(10,10)`,
  `LINE STEP(2,2)-STEP(3,3)` draws from (12,12) to (15,15).
- **Direction does not matter.** `LINE(20,7)-(0,0)` draws exactly the pixels
  `LINE(0,0)-(20,7)` draws. Only where dots of another colour stand in the same group of eight can the order count: a sloped line is
  drawn from its upper end, a level one from the second point back ([measured](../../probes/basic/answers/drawing_order.out)).
- **After `LINE`, the last point is the second point**, for boxes too, and after a refused colour (`LINE(10,10)-(20,20),16`) ([measured](../../probes/basic/answers/drawedges.bas)). `CLS` and `SCREEN` leave it where it is.
- **Off-screen ends are moved onto the screen edge, not cut off.** Each end
  point is first pulled to the nearest edge (x to 0–255, y to 0–191) and the
  line is drawn between the results, so a steep line running off the top
  can land a column away from where the "ideal" line would cross the edge.
  A line that is entirely off screen therefore still lights one pixel:
  `LINE(300,300)-(400,400)` sets (255,191). No error either way. The last
  point keeps the original, unmoved coordinates.
- **A filled box writes whole 8-pixel groups as background colour.** Where a
  `,BF` fill covers all 8 pixels of a group, it is stored as
  "background = c" rather than as 8 set pixels. It looks the same, but a later
  `PSET` into that group behaves differently: after `LINE(0,0)-(7,7),15,BF:PSET(0,0),6`, only one pixel turns 6.
- **The colour defaults to the foreground colour** and is checked, 0 to 15.
  Each pixel takes the SCREEN 2 colour clash exactly as [`PSET`](PSET.md)
  does.
- **In SCREEN 3 a line runs in blocks** of 4 by 4 dots: where in its block an end point lies makes no
  difference. In SCREEN 0 or 1 `LINE` is `Illegal function call`,
  checked after the two points and before the colour.

| you write | you get |
|---|---|
| `LINE(0,0)-(9,9)` in SCREEN 0 or 1 | error 5, `Illegal function call` |
| `LINE(0,0)-(1,1),16` | error 5, `Illegal function call` |
| `LINE(0,0)-(32768,0)` | error 6, `Overflow` |
| `LINE(0,0)-("A",1)` | error 13, `Type mismatch` |
| `LINE(0,0)-`, `LINE(5,5)`, `LINE -(9)` | error 2, `Syntax error` |
| `LINE(0,0)-(9,9),1,C`, `…,BX`, `…,,` | error 2, `Syntax error` |
| `LINE(0,0)-(9,9),` (comma, no colour) | error 24, `Missing operand` |

## Example

```
10 SCREEN 2
20 LINE(10,10)-(20,10),15
30 LINE(30,30)-(40,40),7,B
40 LINE(50,50)-(60,60),13,BF
50 A=POINT(15,10):B=POINT(40,35)
60 C=POINT(35,35):D=POINT(55,55)
70 LINE -(100,60),15
80 E=POINT(80,60)
90 SCREEN 0:PRINT A;B;C;D;E
100 ON ERROR GOTO 130
110 LINE(0,0)-(9,9)
120 END
130 PRINT "Error";ERR:RESUME NEXT
RUN
 15  7  4  13  15
Error 5
```

`B` is on the box's edge and `C` inside it, so the outline box reads 7 and 4;
the filled box reads 13 inside. Line 70 starts where the filled box ended,
at (60,60).

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_line.out)).

## Differences from the reference

None known.

## On MSX2 and up

`LINE` also draws in `SCREEN 4` to `8` and [10 to 12](SCREEN.md#on-msx2-and-up), with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up). In `SCREEN 5` and up an operation may
follow, behind the place of `B` or `BF`:

```
LINE [[STEP](<x1>,<y1>)]-[STEP](<x2>,<y2>)[,[<colour>][,[B|BF][,<operation>]]]
```

- `LINE(1,2)-(30,40),5,,XOR` is a line with an operation; without the empty place, `,5,XOR`, it is a `Syntax error`.
- An end outside the screen is moved to the edge before the line is drawn, as in `SCREEN 2`. The last point stays where it was asked for.
- **A box's corners are drawn once**, so `XOR` leaves the whole outline. Only when its top and bottom are next to each other are the two sides
  drawn twice, and `XOR` makes them disappear.
- A comma at the end is error 24, `Missing operand`, except in the place of `B`: `LINE(1,2)-(30,40),5,` is a `Syntax error`.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_line` in [basic/files.asm](../../basic/files.asm) looks at the token after
`LINE`: `INPUT` goes to `LINE INPUT`, anything else to `ex_line_gfx` in
[basic/graphics.asm](../../basic/graphics.asm). The statement itself is `gr_line` in
[basic/line.asm](../../basic/line.asm), with [basic/lineseg.asm](../../basic/lineseg.asm) and
[basic/linefill.asm](../../basic/linefill.asm). It draws with the BIOS's own pixel calls, as the
VG-8020, NMS 8250 and FS-A1WSX do
([`drawcalls_probe.out`](../../evidence/drawcalls_probe.out)): `SCALXY` for both ends,
`MAPXYC` for the first dot, then `SETC` and a cursor move (`RIGHTC`, `LEFTC`, `DOWNC`) per dot. A box
is four such lines; a filled one takes `NSETCX` once per row. In `SCREEN 5` and up C-BIOS's sub-ROM
does the whole statement.

The tests are `make graphics-acceptance hrun-acceptance lineerr-acceptance unit-test kwsweep statesweep-acceptance`.

## Not measured

- The modes of the MSX2 and up: the section on them above has other sources.
- The colour table's bytes that an empty screen holds after another `COLOR`.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/line_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/line_rules.py --write` -->

**10 rules; 10 hold on the reference. Of the 1323 recorded outputs (each case's error, V, the last point's cells with the colour and the mode, and the picture): 1323 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The line

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LINE-LINE** The line has one dot for each step along its longer side. It is worked out from its upper end, so both directions give the same dots. They are set from that end on, and those of a level line from the second point back. A sum starts at half the longer side, cut to a whole number, and grows by the shorter side after each dot. When it reaches the longer side, that is taken off again and the line moves one to the side. | 38 | ✓ | ✓ |
| **R-LINE-PATH** Without a first point the line starts at the last point. A STEP counts from the point before it; the last point becomes the second one. | 7 | ✓ | ✓ |

#### 2. Boxes

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LINE-BOX** B draws the four sides of the box between the two points. | 7 | ✓ | ✓ |
| **R-LINE-FILL** BF fills the box. Eight dots that share their colours and lie inside in full are all cleared, with the colour as the background and 0 as the foreground; others are set one by one. | 12 | ✓ | ✓ |

#### 3. Outside the picture

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LINE-OFF** An end outside the picture goes to the nearest edge, each coordinate by itself, and the shape is drawn between the new ends. The last point keeps the numbers given. | 14 | ✓ | ✓ |

#### 4. The colours

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LINE-COLOUR** Each dot is set as PSET does it, which has the rule for the eight dots that share two colours. Without a colour it is the foreground of COLOR. | 6 | ✓ | ✓ |
| **R-LINE-MODE** In SCREEN 3 a dot is a block of 4 by 4 with a colour of its own. A line there runs from block to block. In SCREEN 0 and 1 LINE is error 5, after the two points and before the colour. | 10 | ✓ | ✓ |

#### 5. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LINE-NUMBER** A coordinate is -32768 to 32767, others are error 6; a string is error 13. The colour is 0 to 15, cut to a whole number: others are error 5, and from 32768 on error 6. | 24 | ✓ | ✓ |
| **R-LINE-FORM** A comma with nothing behind it in the colour's place is error 24. Other wrong forms are error 2, a comma behind the colour too; an `@` is allowed in front of the first point only. Nothing is drawn, unless the wrong part stands behind BF. | 21 | ✓ | ✓ |
| **R-LINE-ORDER** The errors come from left to right: the points, the mode, the colour, its range, the letters. | 8 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kgfx.py`](../../probes/basic/spec/kgfx.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty `SCREEN 2` in `COLOR 15,4,4`, with the last point at (100,50), `A$` = `AB`, `A%` = 3 and `V` = -1. Afterwards it prints the error, `V`, the two pairs of the last point in the work area (`GXPOS`, `GYPOS`, `GRPACX`, `GRPACY`), the drawing colour and the mode, and a routine of our own prints every byte of the picture that is not as on an empty screen.
[Its results](../../evidence/KGF_run1.out) are compared with what the model in [`kgfx_model.py`](../../probes/basic/spec/kgfx_model.py) says must come out.
The cases, `[KGF LINE 0]` and on:

- 0: `LINE(0,0)-(9,9),8`, 1: `LINE(0,0)-(20,7),8`, 2: `LINE(20,7)-(0,0),8`, 3: `LINE(0,7)-(20,0),8`, 4: `LINE(0,0)-(7,20),8`, 5: `LINE(3,3)-(3,3),8`, 6: `LINE(0,5)-(30,5),8`, 7: `LINE(5,0)-(5,30),8`, 8: `LINE(30,5)-(0,5),8`, 9: `LINE(0,0)-(100,3),8`, 10: `LINE(10,100)-(200,140),8`, 11: `LINE(0,0)-(255,191),8`, 12: `LINE(255,0)-(0,191),8`, 13: `LINE(13,50)-(90,170),8`, 14: `LINE(200,3)-(180,190),8`, 15: `LINE(0,191)-(255,100),8`, 16: `LINE(180,190)-(200,3),8`, 17: `LINE(77,20)-(30,161),8`, 18: `LINE(0,0)-(6,2),8`, 19: `LINE(0,0)-(2,6),8`, 20: `LINE(0,2)-(6,0),8`, 21: `LINE(2,0)-(0,6),8`, 22: `LINE(0,0)-(4,2),8`, 23: `LINE(0,0)-(2,4),8`, 24: `LINE(4,2)-(0,0),8`, 25: `LINE(0,0)-(8,3),8`, 26: `LINE(0,0)-(9,9)`, 27: `LINE@(0,0)-(9,9),8`, 28: `LINE(0,0)-(50,50),8`, 29: `LINE(0,0)-(50,51),8`, 30: `LINE(0,0)-(51,50),8`, 31: `LINE(10,0)-(0,3),8`, 32: `LINE(10,3)-(0,0),8`, 33: `LINE(0,0)-(3,10),8`, 34: `LINE(3,0)-(0,10),8`, 35: `LINE(0,0)-(1,9),8`, 36: `LINE(0,0)-(9,1),8`, 37: `LINE(0,0)-(2,9),8`
- 38: `LINE-(110,60),8`, 39: `LINE(10,10)-(20,20),8:LINE-(30,15),6`, 40: `PSET(10,10):LINESTEP(2,2)-STEP(3,3),8`, 41: `LINE-STEP(5,5),8`, 42: `LINESTEP(5,5)-(110,60),8`, 43: `LINE(10,10)-STEP(-5,5),8`, 44: `LINE(5,5)-(9,9),8,B:LINE-(20,9),6`
- 45: `LINE(0,0)-(9,9),8,B`, 46: `LINE(9,9)-(0,0),8,B`, 47: `LINE(3,3)-(3,9),8,B`, 48: `LINE(3,3)-(9,3),8,B`, 49: `LINE(3,3)-(3,3),8,B`, 50: `LINE(0,0)-(20,5),,B`, 51: `LINE(5,5)-STEP(10,10),8,B`
- 52: `LINE(0,0)-(9,9),8,BF`, 53: `LINE(9,9)-(0,0),8,BF`, 54: `LINE(3,3)-(20,5),8,BF`, 55: `LINE(0,0)-(7,7),8,BF`, 56: `LINE(0,0)-(6,3),8,BF`, 57: `LINE(1,0)-(7,3),8,BF`, 58: `LINE(3,3)-(3,3),8,BF`, 59: `LINE(0,0)-(31,3),4,BF`, 60: `LINE(0,0)-(7,1),8,BF:PSET(0,0),6`, 61: `LINE(0,0)-(7,1),8:LINE(0,0)-(7,1),6,BF`, 62: `PSET(3,0),9:LINE(0,0)-(5,1),6,BF`, 63: `LINE(5,5)-(12,8),,BF`
- 64: `LINE(300,300)-(400,400),8`, 65: `LINE(-5,5)-(5,5),8`, 66: `LINE(250,5)-(260,5),8`, 67: `LINE(10,-5)-(12,5),8`, 68: `LINE(10,185)-(20,200),8`, 69: `LINE(-50,-50)-(9,3),8`, 70: `LINE(250,185)-(300,300),8,B`, 71: `LINE(250,185)-(300,300),8,BF`, 72: `LINE(-9,-9)-(3,3),8,B`, 73: `LINE(-9,-9)-(3,3),8,BF`, 74: `LINE(300,10)-(300,20),8`, 75: `LINE(200,250)-(300,100),8`, 76: `LINE(-40,90)-(70,-30),8`, 77: `LINE(300,-9)-(200,60),8,BF`
- 78: `LINE(0,0)-(9,0),8:LINE(4,0)-(6,0),6`, 79: `LINE(0,0)-(9,0),4`, 80: `LINE(0,0)-(9,0),8:LINE(2,0)-(5,0),4`, 81: `LINE(0,0)-(6,0),8:LINE(7,0)-(7,3),6`, 82: `COLOR3,7:LINE(0,0)-(9,0)`, 83: `PSET(0,0),8:LINE(1,1)-(5,5)`
- 84: `SCREEN3:LINE(0,0)-(20,20),8`, 85: `SCREEN3:LINE(3,3)-(20,9),8`, 86: `SCREEN3:LINE(0,0)-(20,20),8,B`, 87: `SCREEN3:LINE(3,3)-(20,20),8,BF`, 88: `SCREEN3:LINE(20,7)-(0,0),8`, 89: `SCREEN3:LINE(0,0)-(30,3),8`, 90: `SCREEN0:LINE(1,2)-(3,4),8`, 91: `SCREEN1:LINE(1,2)-(3,4),8`, 92: `SCREEN0:LINE(1,2)-(3,4),99`, 93: `SCREEN0:LINE(1,2)-(99999,4)`
- 94: `LINE(0,0)-(32768,3),8`, 95: `LINE(0,0)-(-32769,3),8`, 96: `LINE(0,0)-(1.9,3),8`, 97: `LINE(0,0)-(-1.9,3),8`, 98: `LINE(0,0)-("A",3),8`, 99: `LINE(0,0)-(A$,3),8`, 100: `LINE(0,0)-(1/0,3),8`, 101: `LINE(0,0)-(A%,3),8`, 102: `LINE(32768,0)-(3,3),8`, 103: `LINE(-32769,0)-(3,3),8`, 104: `LINE("A",0)-(3,3),8`, 105: `LINE(1/0,0)-(3,3),8`, 106: `LINE(0,0)-(3,3),0`, 107: `LINE(0,0)-(3,3),15`, 108: `LINE(0,0)-(3,3),15.9`, 109: `LINE(0,0)-(3,3),16`, 110: `LINE(0,0)-(3,3),255`, 111: `LINE(0,0)-(3,3),256`, 112: `LINE(0,0)-(3,3),-1`, 113: `LINE(0,0)-(3,3),-.9`, 114: `LINE(0,0)-(3,3),32768`, 115: `LINE(0,0)-(3,3),"A"`, 116: `LINE(0,0)-(3,3),1/0`, 117: `LINE(0,0)-(3,3),A%`
- 118: `LINE`, 119: `LINE(0,0)`, 120: `LINE(0,0)-`, 121: `LINE-`, 122: `LINE-(9)`, 123: `LINE(0,0)-(9,9),`, 124: `LINE(0,0)-(9,9),,`, 125: `LINE(0,0)-(9,9),8,`, 126: `LINE(0,0)-(9,9),8,C`, 127: `LINE(0,0)-(9,9),8,BX`, 128: `LINE(0,0)-(9,9),8,B F`, 129: `LINE(0,0)-(9,9),8,F`, 130: `LINE(0,0)-(9,9),B`, 131: `LINE(0,0)-(9,9),8,B,1`, 132: `LINE(0,0)-(9,9)8`, 133: `LINE(0,0)(9,9)`, 134: `LINE(0,0)-@(9,9)`, 135: `LINE(0,0)TO(9,9)`, 136: `LINE(0,0)-(9,9),8,BF1`, 137: `LINE(0,0)-(9,9),,BF`, 138: `LINE=1`
- 139: `LINE(0,0)-(9,9),16,C`, 140: `LINE(0,0)-(9,9),16`, 141: `LINE(99999,1/0)-(9,9)`, 142: `LINE(20,20)-(99999,9)`, 143: `LINE(20,20)-(9,9),1/0`, 144: `SCREEN0:LINE(1,2)-(3,4),1/0`, 145: `SCREEN0:LINE(1,2)-(3,4)X`, 146: `LINE(20,20)-(9,9),8,1/0`
