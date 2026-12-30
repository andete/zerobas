<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PAINT` — fill an area with a colour

> **Compared with the real machines:** no difference known.

## Summary

`PAINT (x,y),c` fills the area around the point `(x,y)` with colour `c`, spreading until it meets pixels of the border
colour. The border colour defaults to the fill colour, so the everyday use is: draw a shape in a colour, then `PAINT`
inside it in the same colour.

## Syntax

```
PAINT [STEP](<x>,<y>)[,[<colour>][,<border>]]
```

`PAINT(x,y),,b` keeps the default colour and names a border.

## Details

- An `@` may stand in front of the point, `PAINT @(15,15)`: it changes nothing.

- **Colour defaults to the foreground colour; the border defaults to the
  fill colour.** The fill spreads up, down, left and right, never diagonally.
- **In SCREEN 2 the border is always the fill colour.** A border you give is
  checked (0 to 255) and then ignored: `PAINT(50,60),15,3` stops at lines in 15
  and paints over lines in 3 and every other colour. Use the same colour for
  the shape and the fill.
- **In SCREEN 3 (multicolour) a separate border colour works**: a box drawn in
  15 stops a fill in 11.
- **When there is nothing to do, nothing happens** — but the rule differs by mode: in SCREEN 2 a start point that already
  shows the fill colour fills nothing; in SCREEN 3 a start point that shows the
  *border* colour fills nothing, while one already in the fill colour floods
  as usual.
- **The start point must be on the screen.** Unlike [`PSET`](PSET.md), an
  off-screen start is error 5; (255,191) is the last point accepted. The last
  point moves to the start point either way, before the error.
- **A fill can run out of memory** (error 7, `Out of memory`), when free memory
  is cut very low with `CLEAR` or the picture has very many pockets. The
  stretches that wait are kept on the machine stack, 6 bytes each. A comb of 90
  teeth needs 671 free bytes ([measured](../../evidence/paintmem_probe.out)).
- **In SCREEN 3 a row that is wholly in the paint's colour already stops it**: what
  lies behind it stays as it was.
- **A pocket in the last column can stay unpainted.** Where a stretch reaches the
  right edge of the screen and sticks out beyond the row it came from, the way back
  starts one pixel too far to the left, so a dot at X 255 next to a line at X 254
  may be left. It is the same in every screen mode; in `SCREEN 6` and `7` the last column is X 511.
- **SCREEN 0 or 1** is `Illegal function call`.

| you write | you get |
|---|---|
| `PAINT(1,1)` in SCREEN 0 or 1 | error 5, `Illegal function call` |
| `PAINT(1,1),16` (colour) | error 5, `Illegal function call` |
| `PAINT(300,100)` (start off screen) | error 5, `Illegal function call` |
| border 256 in SCREEN 2, or 16 in SCREEN 3 | error 5, `Illegal function call` |
| a coordinate past 32767 | error 6, `Overflow` |
| `PAINT("A",1)`, `PAINT(1,1),"A"`, `PAINT(1,1),1,"A"` | error 13, `Type mismatch` |
| `PAINT(1)` | error 2, `Syntax error` |
| `PAINT(1,1),1,1,1` (a fourth argument) | fills first, then error 2 |
| `PAINT(1,1),` (comma, nothing after) | error 24, `Missing operand`, nothing filled |

## Example

```
10 SCREEN 2
20 LINE(10,10)-(20,20),11,B
30 PAINT(15,15),11
40 A=POINT(15,15):B=POINT(5,5)
50 ON ERROR GOTO 80
60 PAINT(300,100),11
70 SCREEN 0:PRINT A;B;E:END
80 E=ERR:RESUME NEXT
RUN
 11  4  5
```

Inside the box is filled (11), outside is not (4), and an off-screen start
point is refused.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_paint.out)).

## Differences from the reference

None known. 448 random pictures are the same to the byte in video memory ([measured](../../evidence/paint_random.out)).

## On MSX2 and up

`PAINT` also fills in `SCREEN 4` to `8` and [10 to 12](SCREEN.md#on-msx2-and-up), with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up). `SCREEN 4` works as `SCREEN 2`. In
`SCREEN 5` and up, as in `SCREEN 3`, the border may have another colour than the paint: `PAINT(30,30),7,5` fills up to colour 5. Without it the
border is the paint's own colour.

- **A border above 15** is error 5 in `SCREEN 5`, 6 and 7. `SCREEN 8` and up take 0 to 255; in `SCREEN 10` only the lower four bits count, so 17 is colour 1.
  In `SCREEN 6` only the lower two bits of the border count ([measured](../../probes/basic/answers/paintborder.msx2.bas), [on the MSX2+](../../probes/basic/answers/paintborder10.msx2p.bas)).
- **A row that is wholly in the paint's colour already stops it.** Where a band in the paint's colour crosses the area from border to border, what lies
  behind it stays as it was.
- There is no operation. Text behind the border colour is a `Syntax error`, after the area is filled.
- A start outside the screen is error 5, `Illegal function call`; a start on the border fills nothing.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## How it goes through a picture

`PAINT` works in stretches: the pixels of one row between two border pixels.

1. From the start, `SCANR` paints to the right and `SCANL` to the left. That stretch waits for
   the way down, and the fill goes up.
2. One row further it looks at the pixels next to the stretch, from its left end.
   The run it finds may be longer than what it came from on either side.
   - **It sticks out to the left** by two pixels or more, and they did not all have the
     paint's colour already: that part goes back the other way, at once.
   - **It sticks out to the right**: that part waits, to go back the other way too.
   - **It ends early**: the run waits, and the rest of the pixels are looked at first.
3. A stretch in which nothing changed is not followed. At the edge of the screen, or with
   nothing left to do, it takes the stretch that waited last.

## In zerobas

[basic/paint.asm](../../basic/paint.asm), for `SCREEN 2` to `4`; from `SCREEN 5` on it is the BIOS's sub-ROM's, which goes through a
picture in the same order. It reads the
arguments, sets the border with `PNTINI`, puts the cursor with `SCALXY` and `MAPXYC`, and does the rest with the calls above, in
[cbios/src/video_msx1.asm](../../cbios/src/video_msx1.asm). These tell in C whether they met another colour than the paint.

It has no memory of its own. What it keeps is in the published cells `LOHMSK` (`&HF949`) to `RTPROG` (`&HF955`), with the
reference's meaning: the way it goes (`PDIREC`), the stretch's length (`MOVCNT`), what is left to look at (`SKPCNT`), the
part to the left (`LOHADR`, `LOHMSK`, `LOHCNT`, `LOHDIR`), and whether something was painted (`LFPROG`, `RTPROG`).

The tests are `make screensweep-acceptance graphics-acceptance paintorder-acceptance paintbios-acceptance lineerr-acceptance kwsweep statesweep-acceptance`.

## Not measured

- The modes of the MSX2 and up: the section on them above has other sources.
- What stands on the screen after a fill that ran out of memory.
- The pocket that can stay unpainted in the last column, and the memory a fill takes: [`paintorder_probe`](../../evidence/paintorder_probe.py) and [`paintmem_probe`](../../evidence/paintmem_probe.py) have those.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/paint_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/paint_rules.py --write` -->

**9 rules; 9 hold on the reference. Of the 873 recorded outputs (each case's error, V, the last point's cells with the colour and the mode, and the picture): 873 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The area

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PAINT-FILL** PAINT fills all dots that can be reached from (x,y) up, down, left and right without a dot of the border; in the last column a dot may be left (see Details). In each row eight dots that share their colours and lie inside in full are all cleared, with the colour as the background and 0 as the foreground; others are set as PSET does it. | 12 | ✓ | ✓ |
| **R-PAINT-BORDER** In SCREEN 2 the border is always the colour of the paint; another one is checked and has no effect. Lines in other colours are painted over. | 5 | ✓ | ✓ |
| **R-PAINT-NOTHING** If the first dot has the border's colour nothing happens. | 3 | ✓ | ✓ |

#### 2. The first dot

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PAINT-LAST** (x,y) becomes the last point before the mode is looked at; STEP counts from the old one, and an `@` may stand in front of it. | 4 | ✓ | ✓ |
| **R-PAINT-OFF** It must be inside the picture, else it is error 5, after the errors in the arguments. | 8 | ✓ | ✓ |

#### 3. Other screens

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PAINT-MODE** In SCREEN 3 the border may be a colour of its own, and the fill goes from block to block. A row that has the paint's colour already between its borders is not crossed, unless it is the first one. In SCREEN 0 and 1 PAINT is error 5, before the colour. | 13 | ✓ | ✓ |

#### 4. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PAINT-NUMBER** A coordinate is -32768 to 32767, cut to a whole number, others are error 6; a string is error 13. The colour is 0 to 15, cut to a whole number: others are error 5, and from 32768 on error 6. The border is 0 to 255, in SCREEN 3 0 to 15. | 30 | ✓ | ✓ |
| **R-PAINT-FORM** A comma with nothing behind it in the place of the colour or the border is error 24, other wrong forms are error 2. What stands behind the border, a comma too, gives its error when the area is filled. | 15 | ✓ | ✓ |
| **R-PAINT-ORDER** The errors come from left to right; the place of the first dot is looked at last. | 7 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kshp.py`](../../probes/basic/spec/kshp.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty `SCREEN 2` in `COLOR 15,4,4`, with the last point at (100,50), `A$` = `AB` and `A%` = 3. Afterwards it prints the error, the two pairs of the last point in the work area (`GXPOS`, `GYPOS`, `GRPACX`, `GRPACY`), the drawing colour and the mode, and a routine of our own prints every byte of the picture that is not as on an empty screen.
[Its results](../../evidence/KSH_run1.out) are compared with what the model in [`kshp_model.py`](../../probes/basic/spec/kshp_model.py) says must come out.
The cases, `[KSH PAINT 0]` and on:

- 0: `LINE(10,10)-(40,30),,B:PAINT(20,20)`, 1: `LINE(10,10)-(40,30),8,B:PAINT(20,20),8`, 2: `LINE(7,7)-(24,12),8,B:PAINT(10,10),8`, 3: `LINE(6,7)-(25,12),8,B:PAINT(10,10),8`, 4: `CIRCLE(50,50),12,8:PAINT(50,50),8`, 5: `LINE(20,10)-(30,20):LINE-(20,30):LINE-(10,20):LINE-(20,10):PAINT(20,20)`, 6: `LINE(10,10)-(40,40),8,B:LINE(20,20)-(30,30),8,B:PAINT(12,12),8`, 7: `LINE(10,10)-(40,40),8,B:LINE(25,10)-(25,30),8:PAINT(12,12),8`, 8: `LINE(10,10)-(40,40),8,B:LINE(25,20)-(25,40),8:PAINT(12,12),8`, 9: `LINE(10,10)-(40,40),8,B:LINE(20,10)-(20,35),8:LINE(30,15)-(30,40),8:PAINT(12,12),8`, 10: `PAINT@(20,20),8:PSET(1,1)`, 11: `LINE(10,10)-(12,12),8,B:PAINT(11,11),8`
- 12: `LINE(5,5)-(45,35),15,B:LINE(10,10)-(40,30),3,B:PAINT(20,20),15,3`, 13: `LINE(10,10)-(40,30),8,B:LINE(12,15)-(20,15),3:PAINT(20,20),8`, 14: `LINE(10,10)-(40,30),8,B:PAINT(20,20),8,255`, 15: `LINE(10,10)-(40,30),15,B:PAINT(20,20),,3`, 16: `LINE(10,10)-(40,30),8,B:PAINT(20,20),8,0`
- 17: `PAINT(20,20),4`, 18: `LINE(10,10)-(40,30),8,B:PAINT(10,10),8`, 19: `PSET(20,20),4:PAINT(20,20),4,8`
- 20: `LINE(90,40)-(120,60),,B:PAINTSTEP(2,2)`, 21: `LINE(90,40)-(120,60),,B:PSET(100,50):PAINT@STEP(2,2)`, 22: `PAINT(300,300)`, 23: `PAINTSTEP(200,0)`
- 24: `PAINT(256,10)`, 25: `PAINT(10,192)`, 26: `PAINT(-1,10)`, 27: `PAINT(10,-1)`, 28: `PAINT(300,300)`, 29: `PAINT(-300,-300)`, 30: `LINE(250,180)-(255,180):LINE(250,180)-(250,191):PAINT(255,191)`, 31: `LINE(0,10)-(9,10):LINE-(9,0):PAINT(0,0)`
- 32: `SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(40,40),15`, 33: `SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(40,40),11,15`, 34: `SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(20,20),11,15`, 35: `SCREEN3:LINE(20,20)-(60,60),15,B:PSET(40,40),11:PAINT(40,40),11,15`, 36: `SCREEN3:LINE(20,20)-(60,60),15,B:LINE(20,40)-(60,40),11:LINE(20,40)-(20,40),15:LINE(60,40)-(60,40),15:PAINT(30,30),11,15`, 37: `SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(40,40),11,16`, 38: `SCREEN3:PAINT(300,1)`, 39: `SCREEN3:LINE(20,20)-(60,60),,B:PAINT(40,40)`, 40: `SCREEN0:PAINT(1,2)`, 41: `SCREEN1:PAINT(1,2)`, 42: `SCREEN0:PAINT(1,2),99`, 43: `SCREEN0:PAINT(1,2),1/0`, 44: `SCREEN0:PAINT("A",2)`
- 45: `LINE(0,0)-(20,20),8,B:PAINT(32768,10),8`, 46: `LINE(0,0)-(20,20),8,B:PAINT(-32769,10),8`, 47: `LINE(0,0)-(20,20),8,B:PAINT(1.9,10),8`, 48: `LINE(0,0)-(20,20),8,B:PAINT("A",10),8`, 49: `LINE(0,0)-(20,20),8,B:PAINT(A$,10),8`, 50: `LINE(0,0)-(20,20),8,B:PAINT(1/0,10),8`, 51: `LINE(0,0)-(20,20),8,B:PAINT(A%,10),8`, 52: `LINE(0,0)-(20,20),8,B:PAINT(10,32768),8`, 53: `LINE(0,0)-(20,20),8,B:PAINT(10,-32769),8`, 54: `LINE(0,0)-(20,20),8,B:PAINT(10,1.9),8`, 55: `LINE(0,0)-(20,20),8,B:PAINT(10,"A"),8`, 56: `LINE(0,0)-(20,20),8,B:PAINT(10,A$),8`, 57: `LINE(0,0)-(20,20),8,B:PAINT(10,1/0),8`, 58: `LINE(0,0)-(20,20),8,B:PAINT(10,A%),8`, 59: `LINE(0,0)-(20,20),15,B:PAINT(9,9),15`, 60: `LINE(0,0)-(20,20),15,B:PAINT(9,9),15.9`, 61: `LINE(0,0)-(20,20),8,B:PAINT(9,9),16`, 62: `LINE(0,0)-(20,20),8,B:PAINT(9,9),256`, 63: `LINE(0,0)-(20,20),8,B:PAINT(9,9),-1`, 64: `LINE(0,0)-(20,20),8,B:PAINT(9,9),32768`, 65: `LINE(0,0)-(20,20),8,B:PAINT(9,9),"A"`, 66: `LINE(0,0)-(20,20),8,B:PAINT(9,9),1/0`, 67: `LINE(0,0)-(20,20),3,B:PAINT(9,9),A%`, 68: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,255.9`, 69: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,256`, 70: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,-1`, 71: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,-.9`, 72: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,32768`, 73: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,"A"`, 74: `LINE(0,0)-(20,20),8,B:PAINT(9,9),8,1/0`
- 75: `LINE(0,0)-(20,20),8,B:PAINT`, 76: `LINE(0,0)-(20,20),8,B:PAINT(1)`, 77: `LINE(0,0)-(20,20),8,B:PAINT(1,1`, 78: `LINE(0,0)-(20,20),8,B:PAINT1,1`, 79: `LINE(0,0)-(20,20),8,B:PAINTSTEP1,1`, 80: `LINE(0,0)-(20,20),8,B:PAINT(1,1),`, 81: `LINE(0,0)-(20,20),8,B:PAINT(1,1),8,`, 82: `LINE(0,0)-(20,20),8,B:PAINT(1,1),,`, 83: `LINE(0,0)-(20,20),8,B:PAINT(1,1),8,8,`, 84: `LINE(0,0)-(20,20),8,B:PAINT(1,1),8,8,8`, 85: `LINE(0,0)-(20,20),8,B:PAINT(1,1),8,8X`, 86: `LINE(0,0)-(20,20),8,B:PAINT(1,1),8X`, 87: `LINE(0,0)-(20,20),8,B:PAINT(1,1)8`, 88: `LINE(0,0)-(20,20),8,B:PAINT(1,1),8,,8`, 89: `LINE(0,0)-(20,20),8,B:PAINT=1`
- 90: `LINE(0,0)-(20,20),8,B:PAINT(1,1),16,1/0`, 91: `LINE(0,0)-(20,20),8,B:PAINT(300,1),16`, 92: `LINE(0,0)-(20,20),8,B:PAINT(300,1),8,1/0`, 93: `LINE(0,0)-(20,20),8,B:PAINT(300,1),8,256`, 94: `LINE(0,0)-(20,20),8,B:PAINT(300,1),8X`, 95: `LINE(0,0)-(20,20),8,B:PAINT(99999,1/0)`, 96: `LINE(0,0)-(20,20),8,B:PAINT(300,1),8,8X`
