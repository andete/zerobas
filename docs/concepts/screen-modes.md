<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# Screen modes

> **Compared with the real machines:** no difference known in what the statements draw or answer.

## Summary

An MSX1 has one video chip, a TMS9918-family VDP with its own 16 KB of video
memory (VRAM), and four ways of using it, chosen with `SCREEN`:

| mode | what it is | size | text | drawing | sprites |
|---|---|---|---|---|---|
| `SCREEN 0` | text | up to 40 columns × 24 rows | yes | no | no |
| `SCREEN 1` | text | up to 32 columns × 24 rows | yes | no | yes |
| `SCREEN 2` | high-resolution graphics | 256 × 192 pixels | — | yes | yes |
| `SCREEN 3` | multicolour graphics | 64 × 48 blocks of 4 × 4 | — | yes | yes |

You type, `PRINT` and edit in a text mode, and draw in a graphics mode; when
a program ends or stops on an error, the machine goes back to the last text
mode for the message and the prompt. zerobas behaves like the Philips VG-8020
in every case measured.

An MSX2 has a newer chip and five more modes, `SCREEN 4` to `8`; an MSX2+ and a turbo R add `SCREEN 10`, `11`
and `12`. They are [described below](#the-modes-of-the-msx2-and-up).

## How it works

### The text modes

- **`SCREEN 0`** takes `WIDTH 1` to `40`. The text area is centred: a
  narrower width leaves a margin on both sides. The VG-8020 powers on at
  width 37, and so does zerobas; the National CF-3300 starts at 39.
- **`SCREEN 1`** takes `WIDTH 1` to `32` and powers on at 29, on the VG-8020
  and on zerobas.
- **Each text mode remembers its width**: `LINL40` (`&HF3AE`) and `LINL32`
  (`&HF3AF`); the width in force is `LINLEN` (`&HF3B0`). A `WIDTH` given in a
  graphics mode takes 1 to 40 and is kept for `SCREEN 0`.
- **The function-key line** labels F1 to F5 on the bottom row of both text
  modes; while it is on (`KEY ON`, the power-on state) that row is not part of
  the text screen. Its labels follow the width.
- **Changing to a text mode clears the screen**, as does a `WIDTH` to a new
  value. The current mode is in `SCRMOD` (`&HFCAF`), 0 to 3.

### The graphics modes

Both graphics modes use the same coordinates, x 0 to 255 and y 0 to 191, and
the same statements. A point off the screen is skipped without an error by
`PSET`; `LINE` moves each end onto the screen edge; `POINT` answers −1.

- **`SCREEN 2`** stores one bit per pixel in the pattern table and one colour
  byte — foreground in the high four bits, background in the low four — for
  each row of 8 pixels. Setting a pixel in a new colour therefore recolours
  every set pixel in its 8-pixel group: the *colour clash*, reproduced
  exactly. One exception, measured (D-FULLCLASH): a pixel that would complete
  its group in another colour becomes the group's background instead, so the
  other seven keep their colour. `SCREEN 2` clears every group to the
  background colour.
- **`SCREEN 3`** has no pattern bits: each 4 × 4 block of coordinates is one
  dot with its own colour, so there is no clash. `PSET(0,0),7` colours the
  whole block, and `POINT(3,3)` reads 7. An unset dot or pixel reads back as
  the background colour, in both modes.

### What each mode allows

| | `SCREEN 0` | `SCREEN 1` | `SCREEN 2` | `SCREEN 3` |
|---|---|---|---|---|
| `PSET`, `PRESET`, `LINE`, `CIRCLE`, `PAINT`, `DRAW` | error 5 | error 5 | draws | draws |
| `POINT` | no error, no meaning | no error, no meaning | the pixel's colour | the block's colour |
| `PUT SPRITE`, `SPRITE$(n)=` (reading `SPRITE$` works everywhere) | error 5 | works | works | works |
| `WIDTH` | 1–40 | 1–32 | 1–40, kept for `SCREEN 0` | 1–40, kept for `SCREEN 0` |
| `VPEEK`, `VPOKE`, `BASE`, `VDP` | every mode | | | |

Drawing statements check the mode *after* their coordinates (`PSET("A",1)` in
`SCREEN 0` is `Type mismatch`). `PRINT` in a graphics mode shows nothing, without an error. To write text on a
drawing, open the graphics screen as a file: `OPEN "GRP:" AS #1`, then `PRINT #1,"text"`
([files and devices](files-and-devices.md)). The example switches back to `SCREEN 0` before printing.

### The tables in video memory: `BASE(n)`

The chip draws from up to five tables in VRAM. `BASE(n)` gives their
addresses: `n \ 5` is the mode and `n MOD 5` the table. The power-on values
are the same on the VG-8020 and on zerobas:

| table (`n MOD 5`) | `SCREEN 0` | `SCREEN 1` | `SCREEN 2` | `SCREEN 3` |
|---|---|---|---|---|
| 0 — names (what goes where) | `&H0000` | `&H1800` | `&H1800` | `&H0800` |
| 1 — colours | — | `&H2000` | `&H2000` | — |
| 2 — patterns (the font, pixels or blocks) | `&H0800` | `&H0000` | `&H0000` | `&H0000` |
| 3 — sprite attributes | — | `&H1B00` | `&H1B00` | `&H1B00` |
| 4 — sprite patterns | — | `&H3800` | `&H3800` | `&H3800` |

(— : the slot reads 0.) In `SCREEN 2` the byte for pixel (x,y) is at
`(y\8)*256 + (x\8)*8 + (y MOD 8)` from the pattern table, and its colour byte
at the same offset from the colour table; the leftmost pixel is the byte's
top bit. A table can be moved by assigning to `BASE(n)`, below 16384 and on
the step the chip requires ([`BASE`](../keywords/BASE.md)).

### The modes of the MSX2 and up

| mode | machine | size | colours | pages | in short |
|---|---|---|---|---|---|
| `SCREEN 4` | MSX2 | 256 × 192 | 16 | — | `SCREEN 2` with the MSX2's sprites |
| `SCREEN 5` | MSX2 | 256 × 212 | 16 | 0–3 | every dot its own colour |
| `SCREEN 6` | MSX2 | 512 × 212 | 4 | 0–3 | narrow dots |
| `SCREEN 7` | MSX2 | 512 × 212 | 16 | 0–1 | narrow dots |
| `SCREEN 8` | MSX2 | 256 × 212 | 256 | 0–1 | a dot is a byte with a fixed colour; no palette |
| `SCREEN 10` | MSX2+ | 256 × 212 | 12,499 | 0–1 | photograph colours and the 16 of the palette; the statements draw with those 16 |
| `SCREEN 11` | MSX2+ | 256 × 212 | 12,499 | 0–1 | as 10, but the statements write the byte itself |
| `SCREEN 12` | MSX2+ | 256 × 212 | 19,268 | 0–1 | photograph colours only |

- **From `SCREEN 5` on there is no colour clash**: a dot is 2, 4 or 8 bits of its own. In `SCREEN 10` to `12` four
  dots beside each other share part of their colour (YJK); [`SCREEN`](../keywords/SCREEN.md#on-msx2-and-up) has the details.
- **A page is a whole picture in video memory.** `SET PAGE shown,active` chooses the one on the screen and the one the statements
  draw in ([`SET`](../keywords/SET.md)); a page number that is too high, or `SET PAGE` in `SCREEN 4` and lower, is error 5.
- **The 16 colours come from a palette** that you can change: `COLOR=(number,red,green,blue)`, each 0 to 7
  ([`COLOR`](../keywords/COLOR.md)).
- **Off the screen** the drawing statements and `POINT` behave as in `SCREEN 2`: `POINT(256,0)` in `SCREEN 5` is −1.
- **`COPY` moves pieces of a picture** between places, pages, arrays and files, from `SCREEN 5` on ([`COPY`](../keywords/COPY.md)).
- **`SCREEN 0` goes up to `WIDTH 80`.** A width above 40 switches to 80 columns.
- **Sprites from `SCREEN 4` on** can have a colour per line, and eight can stand beside each other instead of four
  ([`SPRITE`](../keywords/SPRITE.md), [`PUT`](../keywords/PUT.md)).
- **`SCREEN 9`** is error 5: it belongs to Korean machines.

`BASE(n)` for these modes, on every machine measured:

| table (`n MOD 5`) | `SCREEN 4` | `SCREEN 5`, `6` | `SCREEN 7` to `12` |
|---|---|---|---|
| 0 — names, or the picture itself | `&H1800` | `&H0000` | `&H0000` |
| 1 — colours | `&H2000` | `&H0000` | `&H0000` |
| 2 — patterns | `&H0000` | `&H0000` | `&H0000` |
| 3 — sprite attributes | `&H1E00` | `&H7600` | `&HFA00` |
| 4 — sprite patterns | `&H3800` | `&H7800` | `&HF000` |

From `SCREEN 5` on the addresses count from the start of a page. The sizes, pages and addresses are measured on the
HB-F700P, the NMS 8250, the FS-A1WSX and the FS-A1GT, and zerobas gives the same answers
([`modes_probe.out`](../../evidence/modes_probe.out), from [`modes_probe.py`](../../evidence/modes_probe.py)); the
numbers of photograph colours are the chip's, as published.

### Colours

`COLOR fg,bg,border` takes palette numbers 0 to 15 and stores them in
`FORCLR` (`&HF3E9`), `BAKCLR` (`&HF3EA`) and `BDRCLR` (`&HF3EB`); a rejected
`COLOR` changes nothing. The foreground is also the drawing colour (`ATRBYT`)
for statements given none; `PRESET` defaults to the background.

### Sprites

Sprites are shapes the chip draws over the screen by itself, in every mode
but `SCREEN 0`. Each of the 32 planes has a 4-byte entry in the sprite
attribute table — y, x, pattern number, colour — set by `PUT SPRITE`; the
shapes come from `SPRITE$(n)`. `SCREEN`'s second argument sets the size of
all of them:

| `SCREEN m,s` | shape | `SPRITE$` length | pattern numbers |
|---|---|---|---|
| `s = 0` | 8 × 8 | 8 bytes | 0–255 |
| `s = 1` | 8 × 8, magnified | 8 bytes | 0–255 |
| `s = 2` | 16 × 16 | 32 bytes | 0–63 |
| `s = 3` | 16 × 16, magnified | 32 bytes | 0–63 |

The size is the two low bits of VDP register 1 (bit 1: 16 × 16, bit 0: the
magnify bit) and lasts through later `SCREEN` statements that leave it out.
Entering `SCREEN 1` or `2` puts every plane at y = 209, which hides it and
the planes after it. Two sprites touching set the collision flag in `VDP(8)`,
which `ON SPRITE GOSUB` watches ([`SPRITE`](../keywords/SPRITE.md)).

### The VDP registers: `VDP(n)`

The chip's eight control registers are write-only, so `VDP(0)`–`VDP(7)` read
the copies in `RG0SAV`–`RG7SAV` (`&HF3DF`–`&HF3E6`); a write updates copy and
chip. `VDP(8)`, read-only, is the status register as copied at the last frame
interrupt (`STATFL`, `&HF3E7`).

Measured: register 1 reads 240 in `SCREEN 0`, and clearing its bit 5 stops
the frame interrupt (`TIME` stops, and the keyboard); registers 2 to 6 hold
the table addresses (in `SCREEN 0`, `BASE(3)=&H1F00` sets register 5 to
`&H3E`); register 7 holds colours, the backdrop among them. Assigning a table of the
*current* mode in `SCREEN 1` or `2` reprograms the chip from the next mode's
slots, a VG-8020 quirk zerobas reproduces ([`VDP`](../keywords/VDP.md)).

### The BIOS's VDP calls

The BIOS region behind all of this has 23 calls, each with a measured page in the
[BIOS index](../bios/index.md). What they share, measured on the VG-8020 with and without a disk
interface:
- **Interrupts come back on.** Every call that touches the VDP returns with interrupts enabled,
  even when it was called with them off: [WRTVDP](../bios/WRTVDP.md), DISSCR / ENASCR, the VRAM
  calls (RDVRM, WRTVRM, SETRD, SETWRT, FILVRM, LDIRMV, LDIRVM), the SETxxx and INIxxx calls,
  CLRSPR, CHGCLR, CHGMOD. Only [RDVDP](../bios/RDVDP.md) and the calls that merely compute
  ([CALPAT](../bios/CALPAT.md), CALATR, GSPSIZ) leave the interrupt state alone.
- **The shadows.** [WRTVDP](../bios/WRTVDP.md) stores B at `RG0SAV` + C for any C, while the chip
  gets register C AND 7. The TMS9918 keeps only the bits each register has (register 2's low four,
  for example), so a shadow can hold more than the chip does. The SETxxx calls
  ([SETTXT](../bios/SETTXT.md) ...) compute registers 2-6 from the screen-table cells
  (`TXTNAM` .. `MLTPAT`) by a plain shift.
- **VRAM addresses** are taken AND `&H3FFF`, and a run past `&H3FFF` wraps to 0. After a call the
  VDP is left at the next address: a read returns the following byte, a write lands after the
  span ([FILVRM](../bios/FILVRM.md)).
- **The sprite tables** come from `PATBAS` / `ATRBAS` (`&HF926` / `&HF928`), which
  [INIGRP](../bios/INIGRP.md) and [INIMLT](../bios/INIMLT.md) set from their mode's cells;
  [CLRSPR](../bios/CLRSPR.md), CALPAT and CALATR read them.
- **The mode calls build on each other:** [CHGMOD](../bios/CHGMOD.md) with A = 0-3 does exactly
  what INITXT, INIT32, INIGRP or INIMLT does, and INIGRP / INIMLT program the VDP as SETGRP /
  SETMLT do.

The pages read the VDP's registers after each call through the emulator's debugger (hardware
state, not the ROM: the clean-room rule allows it), and VRAM through the VDP's own ports. zerobas
writes the same VRAM in the everyday cases. Its differences, all filed as TIER 6, are named on each
call's page: unpublished return registers and flags, a few shadow bytes, out-of-range arguments,
and one VDP register -- its CLRSPR does not rewrite register 1 from `RG1SAV`.

## Example

```
10 COLOR 15,4:SCREEN 2,2
20 PSET(0,0),15
30 P=VPEEK(BASE(12)):C=VPEEK(BASE(11))
40 A=POINT(0,0):B=POINT(1,0)
50 M=PEEK(&HFCAF):S=VDP(1) AND 3
60 L=LEN(SPRITE$(0))
70 SCREEN 3:PSET(0,0),7
80 D=POINT(3,3):E=POINT(8,8)
90 SCREEN 0,0
100 PRINT M;S;L;D;E
110 PRINT P;C;A;B
120 PRINT BASE(10);BASE(11);BASE(12)
RUN
 2  2  32  7  4
 128  244  15  4
 6144  8192  0
```

The pixel at (0,0) sets the top bit of the first pattern byte (128) and makes
its colour byte `&HF4` (244: foreground 15, background 4); its neighbour reads
the background. In `SCREEN 3` that dot covers (3,3), and an untouched block
reads 4. `SCREEN 0` clears the screen, leaving only the program's output.
Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_screen-modes.out`](../../evidence/kwdoc_screen-modes.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known in the measured behaviour of the four modes.

- **Style differences between the references** (the power-on width, the F6
  text) follow the VG-8020 on both builds. Joost, 2026-09-04: *"when there is
  stylish differences (color, screen) between the oracles, pick the VG8020"*.
- **Not measured:** text colours in `SCREEN 1`.

## What we found, and how

- **zerobas started at width 39** (fixed 2026-09-24, D-BOOTWIDTH). Before
  that, the screen-reading tests had to set `WIDTH 40` first: the centred
  text area put every column one place off between the machines.
- **`SCREEN 3` refused to draw, and `POINT` there gave a plausible wrong
  colour** — 1 where both references read 4 (fixed 2026-08-22, D-SCREEN3);
  `PAINT` followed the same day (D-PAINTMC)
  ([spec-basic-screen3.md](../spec-basic-screen3.md)).
- **`BASE` answered 0 for everything** until 2026-07-22 (slice G8), though the
  table behind it already matched the VG-8020's byte for byte
  ([spec-basic-graphics-g8.md](../spec-basic-graphics-g8.md)).
- **`SCREEN 2:WIDTH 29` stored the width for `SCREEN 1`** (fixed 2026-07-28,
  D-WID); every graphics mode keeps `SCREEN 0`'s width
  ([spec-basic-width-domain.md](../spec-basic-width-domain.md)).
- **The prompt dropped `SCREEN 1` back to `SCREEN 0`** (fixed 2026-09-26,
  D-SCR1PROMPT), and an error in a graphics program printed its message into
  the graphics screen (fixed 2026-09-27, D-GFXERRMSG). The VG-8020 returns to
  the last text mode for both.
- **A `VDP` write is proven by its effect on the chip**, not by reading the
  copy back: clearing the interrupt bit freezes `TIME` on both machines
  (Joost, 2026-09-14: *"if you choose a clever write, you can see the effects
  in the visual appearance of the screen"*).

## How zerobas does it

Mode changes go through the published BIOS calls: `SCREEN` and `WIDTH` call
`CHGMOD`, `COLOR` calls `CHGCLR`, `CLS` calls `CLS`, and the return to text
for a message or the prompt calls `TOTEXT`
([basic/screen.asm](../../basic/screen.asm), `txt_mode` in
[basic/repl.asm](../../basic/repl.asm)). C-BIOS's `DSPFNK` leaves the bottom
row blank, so zerobas draws the function-key line itself, in
[basic/key.asm](../../basic/key.asm) (D-FNKLINE, Joost 2026-09-17). The `BASE` table is the published work
area at `&HF3B3`, two bytes per slot.

Drawing goes through the BIOS as well, as on the references: a statement moves the pixel cursor with calls such as `MAPXYC` and
`RIGHTC`, and paints with `SETC`, `NSETCX`, `SCANR` and `SCANL`. `PSET`, `POINT` and the sprites are in
[basic/graphics.asm](../../basic/graphics.asm); the others in
[line.asm](../../basic/line.asm), [circle.asm](../../basic/circle.asm), [paint.asm](../../basic/paint.asm) and [mcl.asm](../../basic/mcl.asm) (`DRAW`). Interrupts stay on, so `PLAY` keeps playing through a long `CIRCLE`. The
sprite collision check runs every frame in the BIOS interrupt
([interrupts-and-traps.md](interrupts-and-traps.md)).

## Related pages

- The BIOS's VDP calls: [the BIOS index](../bios/index.md) (the vdp region), [the BIOS](bios.md).
- Concepts: [screen-editor.md](screen-editor.md), [rom-layout.md](rom-layout.md),
  [memory-map.md](memory-map.md), [interrupts-and-traps.md](interrupts-and-traps.md).
- Keywords: [`SCREEN`](../keywords/SCREEN.md), [`WIDTH`](../keywords/WIDTH.md), [`COLOR`](../keywords/COLOR.md),
  [`KEY`](../keywords/KEY.md), [`BASE`](../keywords/BASE.md), [`VDP`](../keywords/VDP.md),
  [`VPEEK`](../keywords/VPEEK.md), [`SPRITE`](../keywords/SPRITE.md), [`PSET`](../keywords/PSET.md),
  [`POINT`](../keywords/POINT.md), [`LINE`](../keywords/LINE.md), [`CIRCLE`](../keywords/CIRCLE.md),
  [`PAINT`](../keywords/PAINT.md), [`DRAW`](../keywords/DRAW.md).
- More keywords: [`PRESET`](../keywords/PRESET.md), [`VPOKE`](../keywords/VPOKE.md).

## Tests that cover it

- `make graphics-acceptance` — pixels, colour bytes, `BASE`, `VDP`, sprites.
- `make graphics-floor-acceptance` — VDP access with interrupts running.
- `make screenerr-acceptance`, `make width-acceptance` — `SCREEN` and `WIDTH`.
- `make lineerr-acceptance`, `make sprite-trap-acceptance` — drawing errors; `ON SPRITE GOSUB`.
- `make kwsweep`, `make kwram` — every screen keyword's forms, and RAM usage.
