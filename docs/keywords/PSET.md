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
  moved to `(x,y)` when the error is raised. The colour is looked at last.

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

`PSET` also draws in `SCREEN 4` to `8` and [10 to 12](SCREEN.md#on-msx2-and-up). `SCREEN 4` works as `SCREEN 2`. In `SCREEN 5` and up every dot has its own colour, so there is no colour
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

The tests are `make fullclash-acceptance graphics-acceptance lineerr-acceptance kwsweep statesweep-acceptance`.

## Not measured

- The modes of the MSX2 and up: the section on them above has other sources.
- The colour table's bytes that an empty screen holds after another `COLOR`.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/pset_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/pset_rules.py --write` -->

**8 rules; 8 hold on the reference. Of the 936 recorded outputs (each case's error, V, the last point's cells with the colour and the mode, and the picture): 936 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The dot

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PSET-PLACE** PSET(x,y) sets a dot. The numbers are cut to whole ones. Without a colour it takes the foreground of COLOR. | 8 | ✓ | ✓ |
| **R-PSET-OFF** x from 0 to 255 and y from 0 to 191 are inside the picture. PSET outside sets nothing, without an error. | 7 | ✓ | ✓ |
| **R-PSET-STEP** The last point moves to (x,y) before the mode and the colour are looked at, also outside the picture. STEP counts from it, and the sum wraps at 65536. | 9 | ✓ | ✓ |

#### 2. The colours

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PSET-COLOUR** Eight dots side by side share two colours. A dot in the colour of the background is cleared, one in the colour of the foreground set. A dot in another colour gives the foreground that colour, for all dots of the eight that are set. If all eight would be set by it, the dot is cleared instead and the background gets the colour. | 13 | ✓ | ✓ |
| **R-PSET-MODE** In SCREEN 3 a dot is a block of 4 by 4 with a colour of its own. In SCREEN 0 and 1 PSET is error 5, after errors in the coordinates and before those in the colour. | 11 | ✓ | ✓ |

#### 3. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PSET-NUMBER** A coordinate is -32768 to 32767, others are error 6; a string is error 13. The colour is 0 to 15, cut to a whole number: others are error 5, and from 32768 on error 6. | 32 | ✓ | ✓ |
| **R-PSET-FORM** A comma with nothing behind it in the colour's place is error 24. Any other wrong form is error 2, `@` in front of the pair too. With something behind the colour, a comma too, the dot is set first. | 16 | ✓ | ✓ |
| **R-PSET-ORDER** The errors come from left to right: x, y, the mode, the colour, its range. | 8 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kgfx.py`](../../probes/basic/spec/kgfx.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty `SCREEN 2` in `COLOR 15,4,4`, with the last point at (100,50), `A$` = `AB`, `A%` = 3 and `V` = -1. Afterwards it prints the error, `V`, the two pairs of the last point in the work area (`GXPOS`, `GYPOS`, `GRPACX`, `GRPACY`), the drawing colour and the mode, and a routine of our own prints every byte of the picture that is not as on an empty screen.
[Its results](../../evidence/KGF_run1.out) are compared with what the model in [`kgfx_model.py`](../../probes/basic/spec/kgfx_model.py) says must come out.
The cases, `[KGF PSET 0]` and on:

- 0: `PSET(10,10)`, 1: `PSET(0,0)`, 2: `PSET(255,191)`, 3: `PSET(7,7),8`, 4: `PSET(8,64),8`, 5: `PSET(100,130),2`, 6: `PSET@(10,10),8`, 7: `PSET (10,10)`
- 8: `PSET(256,10),8`, 9: `PSET(255,191),8`, 10: `PSET(10,192),8`, 11: `PSET(-1,10),8`, 12: `PSET(10,-1),8`, 13: `PSET(300,300),8`, 14: `PSET(-300,-300),8`
- 15: `PSETSTEP(3,4),8`, 16: `PSETSTEP(0,0),8`, 17: `PSETSTEP(-3,-4),8`, 18: `PSET(20,20),8:PSETSTEP(5,5),8`, 19: `PSET(300,20),8:PSETSTEP(-100,0),8`, 20: `PSETSTEP(32767,0),8`, 21: `PSET@STEP(3,4),8`, 22: `PSETSTEP(-200,0),8`, 23: `PSET(32767,0):PSETSTEP(32767,0),8`
- 24: `PSET(0,0),15:PSET(1,0),6`, 25: `PSET(0,0),4`, 26: `PSET(0,0),8:PSET(0,0),4`, 27: `PSET(0,0),8:PSET(1,0),4`, 28: `LINE(40,40)-(47,40),2:PSET(40,40),3`, 29: `LINE(40,40)-(46,40),2:PSET(47,40),3`, 30: `LINE(40,40)-(47,40),2,BF:PSET(40,40),3`, 31: `LINE(40,40)-(47,40),2,BF:PSET(40,40),2`, 32: `LINE(40,40)-(46,40),2:PSET(47,40),2`, 33: `COLOR3,7:PSET(9,9)`, 34: `COLOR3,7:PSET(9,9),7`, 35: `LINE(40,40)-(47,40),2:PSET(40,40),4`, 36: `LINE(40,40)-(47,40),2:PSET(41,40)`
- 37: `SCREEN3:PSET(0,0),7`, 38: `SCREEN3:PSET(5,5),7`, 39: `SCREEN3:PSET(255,191),7`, 40: `SCREEN3:PSET(0,0),7:PSET(4,0),8`, 41: `SCREEN3:PSET(9,9)`, 42: `SCREEN3:PSET(300,9),7`, 43: `SCREEN0:PSET(5,6),7`, 44: `SCREEN1:PSET(5,6),7`, 45: `SCREEN0:PSET(5,6),99`, 46: `SCREEN0:PSET("A",6)`, 47: `SCREEN0:PSET(99999,6)`
- 48: `PSET(32767,10),8`, 49: `PSET(32768,10),8`, 50: `PSET(-32768,10),8`, 51: `PSET(-32769,10),8`, 52: `PSET(1.9,10),8`, 53: `PSET(-1.9,10),8`, 54: `PSET("A",10),8`, 55: `PSET(A$,10),8`, 56: `PSET(1/0,10),8`, 57: `PSET(A%,10),8`, 58: `PSET(10,32767),8`, 59: `PSET(10,32768),8`, 60: `PSET(10,-32768),8`, 61: `PSET(10,-32769),8`, 62: `PSET(10,1.9),8`, 63: `PSET(10,-1.9),8`, 64: `PSET(10,"A"),8`, 65: `PSET(10,A$),8`, 66: `PSET(10,1/0),8`, 67: `PSET(10,A%),8`, 68: `PSET(10,10),0`, 69: `PSET(10,10),15`, 70: `PSET(10,10),15.9`, 71: `PSET(10,10),16`, 72: `PSET(10,10),255`, 73: `PSET(10,10),256`, 74: `PSET(10,10),-1`, 75: `PSET(10,10),-.9`, 76: `PSET(10,10),32768`, 77: `PSET(10,10),"A"`, 78: `PSET(10,10),1/0`, 79: `PSET(10,10),A%`
- 80: `PSET`, 81: `PSET10,10`, 82: `PSET(10)`, 83: `PSET(10,10`, 84: `PSET(,10)`, 85: `PSET(10,)`, 86: `PSET()`, 87: `PSET(10,10),`, 88: `PSET(10,10)8`, 89: `PSET(10,10),8,1`, 90: `PSET(10,10),8,`, 91: `PSETSTEP`, 92: `PSETSTEP1,1`, 93: `PSET=1`, 94: `PSET(10,10,10)`, 95: `PSET((10),(10)),(8)`
- 96: `PSET(99999,1/0)`, 97: `PSET(10,10),16,1/0`, 98: `PSET(20,20),16`, 99: `PSET(20,20)X`, 100: `PSET(20,99999)`, 101: `PSET(20,20),1/0`, 102: `SCREEN0:PSET(5,6),1/0`, 103: `SCREEN0:PSET(5,6)X`
