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
  `LINE(0,0)-(20,7)` draws.
- **After `LINE`, the last point is the second point**, for boxes too.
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

`LINE` also draws in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up). In `SCREEN 5` and up an operation may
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

The tests are `make graphics-acceptance hrun-acceptance lineerr-acceptance unit-test kwsweep kwram`.
