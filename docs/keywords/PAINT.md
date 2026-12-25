<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PAINT` — fill an area with a colour

> **Status (2026-10-09):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.

## Summary

`PAINT (x,y),c` fills the area around the point `(x,y)` with colour `c`,
spreading until it meets pixels of the border colour. The border colour
defaults to the fill colour, so the everyday use is: draw a shape in a colour,
then `PAINT` inside it in the same colour. zerobas fills the same pixels,
writes the same video-memory bytes and raises the same errors as the Philips
VG-8020 in every case we have measured — including the surprising SCREEN 2
case below.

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
- **When there is nothing to do, nothing happens** — but the rule differs by
  mode, and both halves are measured: in SCREEN 2 a start point that already
  shows the fill colour fills nothing; in SCREEN 3 a start point that shows the
  *border* colour fills nothing, while one already in the fill colour floods
  as usual.
- **The start point must be on the screen.** Unlike [`PSET`](PSET.md), an
  off-screen start is error 5; (255,191) is the last point accepted. The last
  point moves to the start point either way, before the error.
- **A fill can run out of memory** (error 7, `Out of memory`), when free memory
  is cut very low with `CLEAR` or the picture has very many pockets. The
  stretches that wait are kept on the machine stack, 6 bytes each. A comb of 90
  teeth needs `FRE(0)` 671 on the VG-8020 and on zerobas, and 711 on the NMS 8250
  ([`paintmem_probe.out`](../../evidence/paintmem_probe.out)).
- **In SCREEN 3 a row that is wholly in the paint's colour already stops it**: what
  lies behind it stays as it was.
- **A pocket in the last column can stay unpainted.** Where a stretch reaches the
  right edge of the screen and sticks out beyond the row it came from, the way back
  starts one pixel too far to the left, so a dot at X 255 next to a line at X 254
  may be left. The VG-8020 does this, and zerobas does too.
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

The errors measured for `PAINT` are {2, 5, 6, 13, 24}, the same on both
machines.

## On MSX2 and up

`PAINT` also fills in `SCREEN 4` to `8`, with the coordinates and colours of [`PSET`](PSET.md#on-msx2-and-up). `SCREEN 4` works as `SCREEN 2`. In
`SCREEN 5` and up, as in `SCREEN 3`, the border may have another colour than the paint: `PAINT(30,30),7,5` fills up to colour 5. Without it the
border is the paint's own colour.

- **A row that is wholly in the paint's colour already stops it.** Where a band in the paint's colour crosses the area from border to border, what lies
  behind it stays as it was.
- There is no operation. Text behind the border colour is a `Syntax error`, after the area is filled.
- A start outside the screen is error 5, `Illegal function call`; a start on the border fills nothing.

Measured line by line on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas's MSX2 test machine gives the same answers, to the byte in video memory
([`drawstmt2_probe.py`](../../evidence/drawstmt2_probe.py), [`drawstmt2_probe.out`](../../evidence/drawstmt2_probe.out), 440 lines for all the
drawing statements; `make drawstmt2-acceptance`). The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_paint.out`](../../evidence/kwdoc_paint.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known: 448 random pictures are the same, in what is seen and in the bytes of video
memory ([`paint_random.out`](../../evidence/paint_random.out)).

The one rung not yet proven is **RAM usage**.

## What we found, and how

- **`PAINT` arrived on 2026-07-22** (graphics slice G5). Measuring the VG-8020
  first is what showed the SCREEN 2 rule above; a textbook flood fill would
  have stopped at walls the reference fills straight through
  ([docs/archive/spec-basic-graphics-g5.md](../archive/spec-basic-graphics-g5.md)).
- **An off-screen start point** (2026-08-11, D-PAINTSEED): the error code was
  right, but both references move the last point *before* raising it, and
  zerobas did not ([spec-basic-lineerr.md](../spec-basic-lineerr.md) §9).
- **SCREEN 3 arrived on 2026-08-22** (D-PAINTMC), with its own border range
  (D-PAINTBORD) and the two mirror-image "nothing to do" rules
  (D-PAINTS2SEED) — each measured on both references before it was built
  ([spec-basic-paintmc.md](../spec-basic-paintmc.md)).
- **Commas** (2026-08-23 and 24, D-PAINTMISS and D-PAINT4): a dangling comma
  filled the shape and reported nothing; a fourth argument raised its error
  before filling. The references do the opposite in both cases.
- **The right colours, the wrong bytes** (fixed 2026-08-25, D-PAINTVRAM).
  Every `POINT` reading agreed, but reading video memory directly showed the
  references store a fully covered 8-pixel group as "background = colour",
  and zerobas stored 8 set pixels. Both tables now match byte for byte.
- **The SCREEN 2 whole-screen rule was only half implemented** (fixed
  2026-09-05, D-NTFLOOD). zerobas still stopped at walls drawn in the border
  colour; two walls in two different colours showed the references cross
  both.
- **One rule instead of two** (2026-12-24). zerobas painted over a line in the
  fill colour when another border was given, and could stop at a line in another
  colour: it painted while it was still looking for the end of a row, which
  turned the next line's pixels into the fill colour. In 448 random pictures
  about one in twelve looked different, after it 2.
- **The fill's work list moved** (2026-09-27, D-PAINTSP). It was a fixed
  table; it now grows down below the stack, as on the reference. Joost ruled
  on 2026-09-27: *"re-architect: grow below SP"*. Its first version kept too
  large a safety margin and ran out of memory on a simple fill the VG-8020
  completes; the test caught that before it shipped.

- **The same way through the picture** (2026-12-25). Both references go through a
  picture in one order, which the calls to `SCANR`, `SCANL`, `TUPC` and `TDOWNC`
  show: 44 pictures, on the VG-8020 and the NMS 8250, call by call the same
  ([`paintorder_probe.out`](../../evidence/paintorder_probe.out)). zerobas had a way
  of its own, which painted the last column's pockets and was half as slow again in
  `SCREEN 3`. It now takes the references' way, and the last 2 of the 448 pictures
  are the same too.

## How it goes through a picture

`PAINT` works in stretches: the pixels of one row between two border pixels.

1. From the start, `SCANR` paints to the right and `SCANL` to the left. That stretch waits for
   the way down, and the fill goes up.
2. One row further it looks at the pixels next to the stretch, from its left end.
   The run it finds may be longer than what it came from on either side.
   - **It sticks out to the left** by two pixels or more: that part goes back the other
     way, at once.
   - **It sticks out to the right**: that part waits, to go back the other way too.
   - **It ends early**: the run waits, and the rest of the pixels are looked at first.
3. A stretch in which nothing changed is not followed. At the edge of the screen, or with
   nothing left to do, it takes the stretch that waited last.

How long it takes, next to the reference
([`drawspeed2_probe.out`](../../evidence/drawspeed2_probe.out)): 0.94 of its time in `SCREEN 2`, 0.77 for a box and 0.69 for the whole screen
in `SCREEN 3`, 0.88 and 1.01 in `SCREEN 5`.

## Where it lives

[overflow/paint.asm](../../overflow/paint.asm), for `SCREEN 2` to `4`; from `SCREEN 5` on it is the BIOS's sub-ROM's. It reads the
arguments, sets the border with `PNTINI`, puts the cursor with `SCALXY` and `MAPXYC`, and does the rest with the calls above, in
[cbios/src/video_msx1.asm](../../cbios/src/video_msx1.asm). These tell in C whether they met another colour than the paint.

It has no memory of its own. What it keeps is in the published cells `LOHMSK` (`&HF949`) to `RTPROG` (`&HF955`), with the
reference's meaning: the way it goes (`PDIREC`), the stretch's length (`MOVCNT`), what is left to look at (`SKPCNT`), the
part to the left (`LOHADR`, `LOHMSK`, `LOHCNT`, `LOHDIR`), and whether something was painted (`LFPROG`, `RTPROG`).

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make graphics-acceptance` — fills in SCREEN 2 and SCREEN 3 read back
  against the VG-8020, including the whole-screen rule and the start-point
  rules.
- `make paintorder-acceptance` — the order, call by call, in 44 pictures, and the free
  memory it needs, on the MSX1 and the MSX2 machine.
- `make paintbios-acceptance` — `SCANR` and `SCANL` by themselves.
- `make lineerr-acceptance` — the off-screen start point and the work area.
- `make kwsweep` — the fill, a non-default colour, a separate border
  (in SCREEN 3), and one error row per code.
- `make kwram` — the RAM-usage comparison.
