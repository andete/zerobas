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

`PAINT` also fills in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up). `SCREEN 4` works as `SCREEN 2`. In
`SCREEN 5` and up, as in `SCREEN 3`, the border may have another colour than the paint: `PAINT(30,30),7,5` fills up to colour 5. Without it the
border is the paint's own colour.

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

The tests are `make screensweep-acceptance graphics-acceptance paintorder-acceptance paintbios-acceptance lineerr-acceptance kwsweep kwram`.
