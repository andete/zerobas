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
| `M x,y` | line to the point `(x,y)`; with a sign on `x` (`M+20,-5`) it is relative |
| `B` before a command | move without drawing |
| `N` before a command | draw, then return to where the pen was |
| `C n` | colour 0–15 |
| `S n` | scale, in quarters: `S4` is 1:1, `S8` doubles, `S0` means 4 |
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
  `C` in a `DRAW` stays in force for the next `DRAW`. A `LINE` without a
  colour sets it back to the foreground colour.
- **Rotation applies to relative moves only** — the eight letters and a
  signed `M` — never to an absolute `M`.
- **`C` and `A` look at the low byte of their number only**: `C257` is `C1`, `C-251` is `C5`
  and `A256` is `A0`. `S` takes 0 to 255 and nothing else.
- **Large counts wrap.** Once an `S` has run, the
  distance is the count times the scale in 16-bit arithmetic, divided by 4.
  From power-on, before any `S`, the count is used as it is.
- **Off-screen moves are not errors.** Each segment's ends are moved onto the
  screen edge before drawing, exactly as [`LINE`](LINE.md) does; the pen
  position keeps the real, unmoved coordinates.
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

`DRAW` also draws in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up); in `SCREEN 8` `C` takes 0 to 255.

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

The tests are `make mclread-acceptance graphics-acceptance lineerr-acceptance kwsweep kwram`.
