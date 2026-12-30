<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `DRAW` — draw with a string of pen commands

> **Compared with the real machines:** no difference known.

## Summary

`DRAW "R10D10"` moves an invisible pen over the graphics screen, drawing as it goes: here 10 pixels right, then 10 down,
starting at the last point. The string is a small command language with directions, moves, colour, scale, rotation and
sub-strings.

## Syntax

```
DRAW <string expression>
```

The commands, each a letter followed by an optional number:

| command | meaning |
|---|---|
| `U` `D` `L` `R` | up, down, left, right `n` pixels (`n` defaults to 1) |
| `E` `F` `G` `H` | diagonally up-right, down-right, down-left, up-left, `n` in each axis |
| `M x,y` | line to the point `(x,y)`; with a sign on `x` (`M+20,-5`) it is relative; an `x` left out is 0, the `y` can't be left out |
| `B` before a command | move without drawing |
| `N` before a command | draw, then return to where the pen was |
| `C n` | colour 0–15 |
| `S n` | scale, in quarters: `S4` is 1:1, `S8` doubles, `S0` as at power-on: the count itself |
| `A n` | rotate later relative moves by 0, 90, 180 or 270 degrees (`n` 0–3) |
| `X var$;` | run the commands in a string variable, then continue |
| `=var;` | use a variable as a command's number: `R=L;` |

## Details

- **Scale and angle are remembered between statements — and between
  programs.** `S` and `A` survive `RUN`, `NEW`, `CLEAR`, `CLS`, `COLOR` and
  `SCREEN`; only switching the machine off resets them. A program that
  depends on them should set them itself, which is why the example starts with
  `S4A0`.
- **The pen colour is shared with the other graphics statements.** A `DRAW`
  without `C` draws in the colour the previous graphics statement used, and a
  `C` in a `DRAW` stays in force for the next `DRAW`, also after `CLS` and `SCREEN`. A `LINE` without a
  colour and `COLOR` set it back to the foreground colour; `PUT SPRITE` and a refused colour leave it ([measured](../../probes/basic/answers/drawing_order.out)).
- **Rotation applies to relative moves only** — the eight letters and a
  signed `M` — never to an absolute `M`.
- **`C` and `A` look at the low byte of their number only**: `C257` is `C1`, `C-251` is `C5`
  and `A256` is `A0`. `S` takes 0 to 255 and nothing else.
- **Large counts wrap.** Once an `S` has run, the
  distance is the count times the scale in 16-bit arithmetic, divided by 4 as a number with a sign: with `S4`, `BR10000` goes to −6384.
  From power-on, before any `S`, and after `S0` the count is used as it is ([measured](../../probes/basic/answers/drawedges.bas)).
- **Off-screen moves are not errors.** Each segment's ends are moved onto the
  screen edge before drawing, exactly as [`LINE`](LINE.md) does; the pen
  position keeps the real, unmoved coordinates.
- **`B` and `N` wait for the next line.** `C`, `S` and `A` may stand in between: `BC8R20` moves without drawing. At the end of the text a waiting `B` or `N` is gone.
- **A negative count goes the other way**: `U-5` goes down, and `R=X;` with `X` at -5 goes left. The sign of a variable stands in front of the `=`: `R-=X;`. `R=-X;` is error 5.
- **A `;` right behind a letter makes its number 0**: `R;` draws a single dot, `R` alone goes one to the right.
- **`M` needs its y.** `M,5` is `M0,5`; `M5,` is error 5.
- **Spaces are ignored anywhere in the string**, `;` may end a command, and
  lower-case letters work. A leading `;`, a doubled `;;`, or a `,` between
  commands is an error.
- **The screen mode is checked first.** In SCREEN 0 or 1 `DRAW` is error 5 —
  even `DRAW 5`, which is error 13 in SCREEN 2.

| you write | you get |
|---|---|
| `DRAW"Q"`, `DRAW"BQ"` (unknown letter) | error 5, `Illegal function call` |
| `DRAW"M"`, `DRAW"M+5"`, `DRAW"X"` (missing part) | error 5, `Illegal function call` |
| `DRAW"C16"`, `DRAW"S256"`, `DRAW"A4"` | error 5, `Illegal function call` |
| `DRAW"U="` (no `;`) | error 5, `Illegal function call` |
| any `DRAW` in SCREEN 0 or 1 | error 5, `Illegal function call` |
| `DRAW 5` in SCREEN 2 | error 13, `Type mismatch` |
| `DRAW"XA;"`, `DRAW"U=A$;"` (wrong variable type) | error 13, `Type mismatch` |
| `DRAW` alone, in SCREEN 2 | error 24, `Missing operand` |
| `DRAW"U=E;"` with `E` past 32767 | error 6, `Overflow` |
| `DRAW"U=F(9);"`, outside the array | error 9, `Subscript out of range` |
| a string that runs itself (`A$="XA$;"`) | error 7, `Out of memory` |

`X` sub-strings may nest as deep as the memory allows; 60 deep draws. Behind `=` and `X` comes the name of a variable or an array element, `R=B(1);`. A number, a
sum or a text in quotes there is error 5.

## Example

```
10 SCREEN 2
20 PSET(10,10),15
30 DRAW"S4A0C15R10D10"
40 A=POINT(15,10):B=POINT(20,15)
50 DRAW"BM100,100C7U10"
60 C=POINT(100,95):D=POINT(60,60)
70 M$="R5":DRAW"C13BM50,150XM$;"
80 E=POINT(53,150)
90 ON ERROR GOTO 120
100 DRAW"Q"
110 SCREEN 0:PRINT A;B;C;D;E;F:END
120 F=ERR:RESUME NEXT
RUN
 15  15  7  4  13  5
```

The pen draws right and down from (10,10); `BM` jumps to (100,100) without
leaving a trace at (60,60); `XM$;` runs the commands held in `M$`.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_draw.out)).

## Differences from the reference

None known.

## Where colours meet

In `SCREEN 2` and `4`, 8 dots next to each other share two colours, so the order in which a line's dots are set decides how the 8 are stored.
`DRAW` sets a line from its upper end down, and a level line from the pen on. [`LINE`](LINE.md) sets a level line from its second point back.

## How the string is read

`DRAW` and [`PLAY`](PLAY.md) read their strings the same way ([373 strings](../../evidence/mclread_probe.out)):

- A space is skipped anywhere, also inside a number: `R1 2` is `R12`. A tab is an error.
- Signs toggle: `R--9` is `R9`.
- A `;` ends the number in front of it, so a second `;` or one at the start is an error.
- The name behind `=` or `X` goes up to the `;`; what stands behind the name there is not looked at.

## On MSX2 and up

`DRAW` also draws in `SCREEN 4` to `8` and [10 to 12](SCREEN.md#on-msx2-and-up), with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up); in `SCREEN 8` `C` takes 0 to 255.

- **It draws with the operation of the statement before it**: after `PSET(1,1),1,XOR`, `DRAW"R10"` is drawn with `XOR`.

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers, to the byte in video memory
([results](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements). The code is the one of `SCREEN 2`, with the lines by the VDP.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

[basic/mcl.asm](../../basic/mcl.asm): the reader shared with `PLAY` (`mcl_...`) and the commands of `DRAW` (`dr_...`). The lines are
`gr_c_line`'s, which `CIRCLE` draws its spokes with, in [basic/circle.asm](../../basic/circle.asm). The scale, angle and the flags of `B` and `N` are the published cells `DRWSCL`, `DRWANG`
and `DRWFLG`.

The tests are `make mclread-acceptance graphics-acceptance lineerr-acceptance kwsweep statesweep-acceptance`.

## Not measured

- The modes of the MSX2 and up: the section on them above has other sources.
- How deep `X` can go: that depends on the free memory.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/draw_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/draw_rules.py --write` -->

**10 rules; 10 hold on the reference. Of the 1584 recorded outputs (each case's error, V, the last point's cells with the colour and the mode, and the picture): 1584 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. Lines

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-DRAW-LETTER** U, D, L and R go up, down, left and right, E, F, G and H to the upper right, lower right, lower left and upper left, one dot without a number. The line has both its ends. Small letters and blanks are allowed, and a `;` ends the number: behind a letter without one it makes the number 0. | 28 | ✓ | ✓ |
| **R-DRAW-MOVE** Mx,y goes to a point, and with a sign in front of x it is a step from the last one; x may be left out and is 0, y not. B in front of a line moves without drawing, N comes back afterwards; both wait for the next line in the same text. | 19 | ✓ | ✓ |
| **R-DRAW-OFF** Each end outside the picture goes to the nearest edge, as LINE does it. The last point keeps its real place. | 6 | ✓ | ✓ |

#### 2. Settings

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-DRAW-SCALE** S makes each step n/4 as long, cut towards 0 to a whole number: the product wraps at 65536. S0 and S4 are full size. M to a point keeps its numbers. S stays for the DRAWs after it. | 15 | ✓ | ✓ |
| **R-DRAW-ANGLE** A turns each step by n quarters, counterclockwise, but not M to a point. It stays for the DRAWs after it. | 15 | ✓ | ✓ |
| **R-DRAW-COLOUR** The lines have the colour of the last graphics statement or COLOR, but not PUT SPRITE's; C sets another, which stays. | 10 | ✓ | ✓ |

#### 3. Variables

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-DRAW-VARIABLE** `=` with a variable or an array's element and a `;` gives a number, X with a string variable and a `;` runs its text and goes on. The settings B and N hold across it. | 17 | ✓ | ✓ |

#### 4. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-DRAW-MODE** In SCREEN 3 the lines are drawn in blocks. In SCREEN 0 and 1 DRAW is error 5, before the text is worked out. | 6 | ✓ | ✓ |
| **R-DRAW-NUMBER** A number of more than 65535 is error 5, and a variable's from 32768 on error 6. S is 0 to 255; C is 0 to 15 and A 0 to 3 of the number's low byte: others are error 5. An X that runs itself is error 7. | 27 | ✓ | ✓ |
| **R-DRAW-FORM** No text is error 24, a number error 13. A wrong letter or a missing number is error 5, once the commands before it are drawn; what stands behind the text is error 2 after that. | 33 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kshp.py`](../../probes/basic/spec/kshp.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty `SCREEN 2` in `COLOR 15,4,4`, with the last point at (100,50), `A$` = `AB` and `A%` = 3. Afterwards it prints the error, the two pairs of the last point in the work area (`GXPOS`, `GYPOS`, `GRPACX`, `GRPACY`), the drawing colour and the mode, and a routine of our own prints every byte of the picture that is not as on an empty screen.
[Its results](../../evidence/KSH_run1.out) are compared with what the model in [`kshp_model.py`](../../probes/basic/spec/kshp_model.py) says must come out.
The cases, `[KSH DRAW 0]` and on:

- 0: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U"`, 1: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U10"`, 2: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"D"`, 3: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"D10"`, 4: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"L"`, 5: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"L10"`, 6: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R"`, 7: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R10"`, 8: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"E"`, 9: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"E10"`, 10: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"F"`, 11: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"F10"`, 12: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"G"`, 13: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"G10"`, 14: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"H"`, 15: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"H10"`, 16: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U5R5D5L5"`, 17: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"u5r5"`, 18: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U5;R5;"`, 19: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U 1 0 R 5"`, 20: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW""`, 21: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R0"`, 22: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"E3F3G3H3"`, 23: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U+5"`, 24: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"U-5"`, 25: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5"+"D5"`, 26: `POKE&HFCBC,0:POKE&HFCBD,0:DRAWA$`, 27: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R300"`
- 28: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M50,60"`, 29: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M+10,5"`, 30: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M-10,-5"`, 31: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M+10,-5"`, 32: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M10,-5"`, 33: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M+0,5"`, 34: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M300,60"`, 35: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM50,60R5"`, 36: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM+5,5R5"`, 37: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BR5R5"`, 38: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"NR5D5"`, 39: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"NM50,60D5"`, 40: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BNR5D5"`, 41: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"NBR5D5"`, 42: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"NNR5D5"`, 43: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BBR5D5"`, 44: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"B"`, 45: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BC8R5"`, 46: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M 5 0 , 6 0"`
- 47: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S4R10"`, 48: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8R10"`, 49: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S1R10"`, 50: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S2R5"`, 51: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S0R10"`, 52: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S255R3"`, 53: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8M+10,5"`, 54: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8M50,60"`, 55: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S3E5"`, 56: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8BR3R3"`, 57: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8R9999"`, 58: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S1R3"`, 59: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S4R32767"`, 60: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8":DRAW"R5"`, 61: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8R2":CLS:DRAW"R5"`
- 62: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A0R10"`, 63: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1R10"`, 64: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A2R10"`, 65: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A3R10"`, 66: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1U10"`, 67: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1E5"`, 68: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1M+10,5"`, 69: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1M50,60"`, 70: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A2M+10,5"`, 71: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A3M-10,5"`, 72: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S8A1R5U5"`, 73: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1R5A0R5"`, 74: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A256R5"`, 75: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A257R5"`, 76: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A1":DRAW"R5"`
- 77: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C8R5"`, 78: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C0R5"`, 79: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C4R5"`, 80: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C257R5"`, 81: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C8":DRAW"R5"`, 82: `POKE&HFCBC,0:POKE&HFCBD,0:PSET(9,9),6:DRAW"R5"`, 83: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C8R5C9D5"`, 84: `POKE&HFCBC,0:POKE&HFCBD,0:COLOR3,7:DRAW"R5"`, 85: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C8":LINE(1,1)-(5,1)`, 86: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C-251R5"`
- 87: `POKE&HFCBC,0:POKE&HFCBD,0:X=5:DRAW"R=X;D=X;"`, 88: `POKE&HFCBC,0:POKE&HFCBD,0:A%=7:DRAW"R=A%;"`, 89: `POKE&HFCBC,0:POKE&HFCBD,0:X=5:DRAW"R=-X;"`, 90: `POKE&HFCBC,0:POKE&HFCBD,0:X=5.9:DRAW"R=X;"`, 91: `POKE&HFCBC,0:POKE&HFCBD,0:X=-5:DRAW"R=X;"`, 92: `POKE&HFCBC,0:POKE&HFCBD,0:X=30:DRAW"M=X;,=X;"`, 93: `POKE&HFCBC,0:POKE&HFCBD,0:X=5:DRAW"M+=X;,=X;"`, 94: `POKE&HFCBC,0:POKE&HFCBD,0:A$="R5":DRAW"XA$;D5"`, 95: `POKE&HFCBC,0:POKE&HFCBD,0:A$="R5":DRAW"XA$;XA$;"`, 96: `POKE&HFCBC,0:POKE&HFCBD,0:A$="XB$;R5":B$="U5":DRAW"XA$;"`, 97: `POKE&HFCBC,0:POKE&HFCBD,0:A$="B":DRAW"XA$;R5D5"`, 98: `POKE&HFCBC,0:POKE&HFCBD,0:B(1)=5:DRAW"R=B(1);"`, 99: `POKE&HFCBC,0:POKE&HFCBD,0:A$="":DRAW"XA$;R5"`, 100: `POKE&HFCBC,0:POKE&HFCBD,0:X=8:DRAW"C=X;R5"`, 101: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=Q;D5"`, 102: `POKE&HFCBC,0:POKE&HFCBD,0:A$="R5":DRAW"BXA$;D5"`, 103: `POKE&HFCBC,0:POKE&HFCBD,0:A$="R5":DRAW"NXA$;D5"`
- 104: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM250,10R20"`, 105: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM250,10R20D5"`, 106: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM300,300R5"`, 107: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM-5,5R9"`, 108: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M300,300"`, 109: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"BM5,5U20R5"`
- 110: `POKE&HFCBC,0:POKE&HFCBD,0:SCREEN3:DRAW"C8R20"`, 111: `POKE&HFCBC,0:POKE&HFCBD,0:SCREEN3:DRAW"C8R3"`, 112: `SCREEN0:DRAW"R5"`, 113: `SCREEN1:DRAW"R5"`, 114: `SCREEN0:DRAW5`, 115: `SCREEN0:DRAW`
- 116: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R32767"`, 117: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R32768"`, 118: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R99999"`, 119: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R1.5"`, 120: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C15R3"`, 121: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C16"`, 122: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C255"`, 123: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C256R3"`, 124: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S255R1"`, 125: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S256"`, 126: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S-1"`, 127: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A3R3"`, 128: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A4"`, 129: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A255"`, 130: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=A$;"`, 131: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=1/0;"`, 132: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=5;"`, 133: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=(5);"`, 134: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"XA;"`, 135: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"X=5;"`, 136: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C-1"`, 137: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A-1"`, 138: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M99999,1"`, 139: `POKE&HFCBC,0:POKE&HFCBD,0:X=32768:DRAW"R=X;"`, 140: `POKE&HFCBC,0:POKE&HFCBD,0:X=-32769:DRAW"R=X;"`, 141: `POKE&HFCBC,0:POKE&HFCBD,0:A$="XA$;":DRAW"XA$;"`, 142: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=B(11);"`
- 143: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW`, 144: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW5`, 145: `POKE&HFCBC,0:POKE&HFCBD,0:DRAWA%`, 146: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW=1`, 147: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5"X`, 148: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5",`, 149: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5","D5"`, 150: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW1/0`, 151: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"Q"`, 152: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5Q"`, 153: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW";"`, 154: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5;;D5"`, 155: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5,D5"`, 156: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M"`, 157: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M5"`, 158: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M5,"`, 159: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M,5"`, 160: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M+5"`, 161: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"M+,5"`, 162: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"X"`, 163: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"XA$"`, 164: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=X"`, 165: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R="`, 166: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R=;"`, 167: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5+"`, 168: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"C"`, 169: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"S"`, 170: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"A"`, 171: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"SR5"`, 172: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"5"`, 173: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"+R5"`, 174: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"B;R5"`, 175: `POKE&HFCBC,0:POKE&HFCBD,0:DRAW"R5 ;D5"`
