<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `DRAW` — draw with a string of pen commands

> **Status (2026-12-25):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`DRAW "R10D10"` moves an invisible pen over the graphics screen, drawing as it
goes: here 10 pixels right, then 10 down, starting at the last point. The
string is a small command language with directions, moves, colour, scale,
rotation and sub-strings. zerobas draws the same pixels as the Philips
VG-8020 and raises the same errors in every case we have measured.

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
  and `A256` is `A0`, on the VG-8020 and the NMS 8250. `S` takes 0 to 255 and nothing else.
  ([`mclrange_measure.bas`](../../evidence/mclrange_measure.bas), `make argspace-acceptance`)
- **Large counts wrap the way the reference's do.** Once an `S` has run, the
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

`X` sub-strings may nest as deep as the memory allows; 60 deep draws on both machines. How the commands are read (spaces, signs, lower case,
`=name;`, `X`) is measured with 373 strings for `DRAW` and `PLAY` ([`mclread_probe.py`](../../evidence/mclread_probe.py),
[`mclread_probe.out`](../../evidence/mclread_probe.out); `make mclread-acceptance`).

## On MSX2 and up

`DRAW` also draws in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up); in `SCREEN 8` `C` takes 0 to 255.

- **It draws with the operation of the statement before it**: after `PSET(1,1),1,XOR`, `DRAW"R10"` is drawn with `XOR`.

Measured line by line on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas's MSX2 test machine gives the same answers, to the byte in video memory
([`drawstmt2_probe.py`](../../evidence/drawstmt2_probe.py), [`drawstmt2_probe.out`](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements; `make drawstmt2-acceptance`). The code is the one of `SCREEN 2`, with the lines by the VDP.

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_draw.out`](../../evidence/kwdoc_draw.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**.

## How the string is read

`DRAW` and [`PLAY`](PLAY.md) read their strings the same way on the references, and zerobas has one reader for both:

- A space is skipped anywhere, also inside a number: `R1 2` is `R12`. A tab is an error.
- Signs toggle: `R--9` is `R9`.
- A `;` ends the number in front of it, so a second `;` or one at the start is an error.
- The name behind `=` or `X` goes up to the `;`; what stands behind the name there is not looked at.

## What we found, and how

- **`DRAW"C256"` and `DRAW"A256"` were errors here** (fixed 2026-12-26): the references look
  at the number's low byte only for these two letters. Found when all letters' numbers were
  compared at and past their limits; `PLAY`'s letters agreed already.
- **Where two colours meet, the VG-8020 keeps both** (fixed 2026-10-30,
  D-FULLCLASH). `DRAW` draws with the same pixel rule as `PSET`, so a stroke ending on a
  full row of another colour now leaves that row's colour alone, as on the
  reference; see [`PSET`](PSET.md).
- **A program that loaded data high in memory lost the scale and angle**
  (fixed 2026-10-15, D-WSZERO S8). `DRAW"S8A1"`, then a `BLOAD` over
  `&HECF8`–`&HF37F` (RAM a diskless VG-8020 leaves to programs), then a
  `DRAW` drew with whatever the load had put in zerobas's own copy of the
  two settings. They now live in the reference's own cells, `DRWSCL` and
  `DRWANG`, with the blank-move flag in `DRWFLG`
  ([`wszero_s8_rows.out`](../../evidence/wszero_s8_rows.out), row
  `persist`).
- **With a disk drive, any disk access forgot the scale set by `S`** (fixed
  2026-10-13, D-DSCALEDISK). `DRAW"S8"`, then reading the disk, then
  `DRAW"R10"` drew 5 dots where the CF-3300 draws 20: the disk system kept
  its count of FAT copies in the same bytes as `DRAW`'s remembered scale
  ([`diskalias_probe.out`](../../evidence/diskalias_probe.out),
  [`diskalias_after.out`](../../evidence/diskalias_after.out)).
- **Long sub-strings ran out of room** (fixed 2026-10-13, D-DRAWINPLACE).
  zerobas copied every `DRAW` string, and each `X` sub-string, into a 256-byte
  buffer, so two 132-character sub-strings were `Illegal function call`
  where the VG-8020 draws them. The VG-8020 keeps no such buffer: it reads the
  strings where they are. zerobas now does the same, which also gives that
  memory back ([`drawinplace_before.out`](../../evidence/drawinplace_before.out),
  [`drawinplace_after.out`](../../evidence/drawinplace_after.out)).
- **After `=` and `X`, a number, a parenthesis or a string literal was
  accepted** (fixed 2026-10-13, D-DRAWSUBVAR). Both machines take a variable
  name there, with subscripts for an array element — `DRAW"R=A+1;"` draws
  `R5` and `DRAW"R=ABS(A);"` reads the array element `AB(A)` on both — but
  `R=5;`, `R=(A);`, `X"R2";`, `R=;` and `R=-A;` are error 5 on the VG-8020,
  and zerobas drew the first three and gave other error numbers for the
  rest. A first reading said zerobas evaluated whole expressions; reading
  the pixels showed it did not
  ([`drawrest_probe.out`](../../evidence/drawrest_probe.out),
  [`drawsub_probe_fixed.out`](../../evidence/drawsub_probe_fixed.out)).
- **An array element after `=` or `X` hung the machine** (fixed 2026-10-13,
  D-ARYCUR). `DRAW"R=B(1);"` and `DRAW"XC$(1);"` never returned; the
  VG-8020 draws them in 10 ms. Looking up an array element parks a 2-byte
  pointer in RAM, and its second byte was the cell telling the graphics code
  which statement it is running, so `DRAW` restarted as a self-test, over
  and over ([`drawarr_mark.out`](../../evidence/drawarr_mark.out),
  [`drawarr_mark_after.out`](../../evidence/drawarr_mark_after.out)). Found
  while measuring where the reference keeps a `DRAW` string — on the stack,
  read in place ([`drawbuf_probe.out`](../../evidence/drawbuf_probe.out)).
- **`DRAW` arrived on 2026-07-22** (graphics slice G6), after its language
  was measured on the reference: the scale rule, the persistence of `S` and
  `A`, and the shared colour, which took three rounds to pin down
  ([spec-basic-graphics-g6.md](../spec-basic-graphics-g6.md)).
- **`DRAW A$` was a `Type mismatch`** (fixed 2026-08-11, D-DRAWERR): `DRAW`
  accepted a string written in quotes and nothing else. The same sweep found
  that spaces were accepted only *between* commands, so `DRAW"R 10"` was an
  error where both references draw
  ([spec-basic-lineerr.md](../spec-basic-lineerr.md) §11).
- **The power-on scale is not `S4`** (fixed 2026-08-11, D-DSCALE). It is a
  separate "never set" state in which the scale arithmetic does not run, and
  only a very large count can tell the two apart: `DRAW"BU40000"` from
  power-on moves the full 40000. The same work found a second rounding
  difference at one exact 16-bit value.
- **Off-screen moves were clipped instead of clamped** (fixed 2026-08-17,
  D-DRAWCLAMP), the same correction `LINE` had received that day. The one test
  that was meant to cover it drew a horizontal line, for which both rules give
  the same pixels
  ([drawclamp-msx1-characterization.md](../drawclamp-msx1-characterization.md)).
- **A bare `DRAW` in SCREEN 2 was error 13** (fixed 2026-08-26, D-DRAWOP);
  both references say `Missing operand` (24). An earlier test had run it in
  SCREEN 0, where the mode check answers first, and so could not see it.
- **The tests themselves met the persistence rule.** A test that set `A1`
  rotated every later test in the same run; every `DRAW` test now starts with
  `A0S4`.

## Where it lives

[basic/mcl.asm](../../basic/mcl.asm): the reader shared with `PLAY` (`mcl_...`) and the commands of `DRAW` (`dr_...`). The lines are
`gr_c_line`'s, which `CIRCLE` draws its spokes with, in [basic/circle.asm](../../basic/circle.asm). The scale, angle and the flags of `B` and `N` are the published cells `DRWSCL`, `DRWANG`
and `DRWFLG`.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make mclread-acceptance` — how the strings are read, on MSX1 and MSX2.
- `tests/test_mcl.py` — the scale and the angle, against the measured numbers.
- `make graphics-acceptance` — pixels against the VG-8020 for the commands,
  the colour rule and off-screen moves.
- `make lineerr-acceptance` — the error order and the scale state.
- `make kwsweep` — one row per command form (ten of them) and the error rows
  for {5, 13}.
- `make kwram` — the RAM-usage comparison.
