<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `COLOR` — set the foreground, background and border colours

> **Status (2026-10-21):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`COLOR fg,bg,border` sets the three screen colours, each a palette number
from 0 to 15. Any of the three can be left out, and a colour that is left out
keeps its current value. zerobas behaves exactly like the Philips VG-8020 for
every case we have measured, errors included.

## Syntax

```
COLOR [<foreground>] [, [<background>] [, <border>]]
```

Each argument is a numeric expression. At least one must be present.

## Details

- **The three values land in the documented work-area cells** `FORCLR`
  (`&HF3E9`), `BAKCLR` (`&HF3EA`) and `BDRCLR` (`&HF3EB`), so a program can
  read them back with `PEEK`. The example does.
- **An omitted position is skipped, not shifted.** `COLOR ,5` changes only the
  background; the foreground keeps its value. `COLOR ,,3` changes only the
  border. `COLOR ,4`, `COLOR 15,,4` and `COLOR ,,4` are all legal.
- **All or nothing.** If any argument is wrong, nothing changes: after a
  rejected `COLOR 7,99` the foreground is still what it was, on both machines.
- **The foreground is also the drawing colour.** `COLOR` copies the foreground
  into `ATRBYT`, the colour the graphics statements use when no colour is
  given (`COLOR 5` makes it 5; `COLOR ,1` leaves it at the foreground).
- **In `SCREEN 0` the border colour does nothing.** The text screen has one
  background, and the background argument sets it: `COLOR 15,4,7` gives white
  on blue, border included. In `SCREEN 1` to `3` the background argument
  colours the text or graphics behind the pixels and the third argument the
  border around the picture.

### Errors

| you write | you get |
|---|---|
| `COLOR 16`, `COLOR -1`, `COLOR 256`, `COLOR 15,99`, `COLOR 15,4,99` | error 5, `Illegal function call` |
| `COLOR "A"`, `COLOR ,"A"`, `COLOR 7,"A"` | error 13, `Type mismatch` |
| `COLOR` on its own | error 24, `Missing operand` |
| a trailing comma: `COLOR 15,4,`, `COLOR ,,` | error 24, `Missing operand` |
| a fourth argument: `COLOR 1,1,1,1` | error 2, `Syntax error` |
| the MSX2 palette forms: `COLOR=NEW`, `COLOR=`, `COLOR=(1,2,3,4)`, `COLOR=RESTORE` | error 2, `Syntax error` |

The range is checked on the whole number, so `COLOR 256` is an error even
though its low byte is 0. The error set for the three positions is
{5, 13} for the foreground and the background and {2, 5, 13} for the border,
the same on both machines.

## Example

```
10 COLOR 7,4
20 COLOR ,5
30 PRINT PEEK(&HF3E9);PEEK(&HF3EA)
40 ON ERROR GOTO 80
50 COLOR 1,99
60 PRINT PEEK(&HF3E9);PEEK(&HF3EA)
70 COLOR 15,4,4:END
80 PRINT "Error";ERR:RESUME NEXT
RUN
 7  5
Error 5
 7  5
```

Line 20 changes only the background. Line 50 is rejected as a whole: the
foreground does not become 1.
Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_color.out`](../../evidence/kwdoc_color.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## On MSX2 and up

- The colours run from 0 to 15, in `SCREEN 6` to 31 and in `SCREEN 8` to 255.
- `COLOR` alone and `COLOR=NEW` give the standard palette back; `COLOR=RESTORE` takes the palette from its copy in video memory.
- `COLOR=(colour,red,green,blue)` sets one palette colour, each part 0 to 7; a part left out stays.
- `COLOR SPRITE(plane)=colour` gives all 16 lines of a sprite one colour, 0 to 127; `COLOR SPRITE$(plane)=text` gives each line the
  byte of its own, as far as the text goes. Both need `SCREEN 4` or up (error 5), and take the byte as it is: 64 and 32 are the
  VDP's bits for sprites that mix and do not collide, and in `COLOR SPRITE$` 128 is the shift to the left.
  ([`sprstmt2_probe.out`](../../evidence/sprstmt2_probe.out))

Measured line by line on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas's MSX2 test machine gives
the same answers ([`scrstmt2_probe.py`](../../evidence/scrstmt2_probe.py), [`scrstmt2_probe.out`](../../evidence/scrstmt2_probe.out); `make scrstmt2-acceptance`).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**: `COLOR` moves free memory the
same way on both machines, but the set of documented work-area cells each one
writes is not the same.

## What we found, and how

The first three were found in one night (2026-09-07/08), each by a different
sweep over the argument shapes of every statement; the fourth turned up in the
fix for the third. `COLOR` was, at that point, the least-checked statement in
the tree.

- **The MSX2 palette forms gave the wrong error** (fixed 2026-10-21,
  D-COLOREQ). A demo disk written for the MSX2 starts with `COLOR=NEW`; on both
  references that is `Syntax error`, on zerobas it was `Illegal function call`
  — a program that tests `ERR` to tell an MSX1 from an MSX2 would have taken
  the wrong branch. The evaluator had the syntax error pending and the colour
  range check spoke first
  ([`coloreq_after.out`](../../evidence/coloreq_after.out)).
- **A bare `COLOR` re-applied the current colours** where both references say
  `Missing operand` (fixed 2026-09-07, D-BAREFIX).
- **A trailing comma was accepted** — `COLOR 15,4,` and `COLOR ,,` did nothing
  and raised nothing; every other statement already refused its trailing comma
  (fixed 2026-09-08, D-OMITARG).
- **No range check at all** (fixed 2026-09-08, D-DOMAIN): `COLOR 16`,
  `COLOR 99` and `COLOR 256` were accepted. Measuring the boundary showed 15 is
  the last legal value and that 256 must be caught too.
- **A rejected `COLOR` was half applied** (fixed 2026-09-08, D-PARTIAL).
  `COLOR 7,99` stored the 7 and then refused the 99; the references change
  nothing. And `COLOR 7,"A"` left the background at 0, a value nobody asked
  for. The fix keeps the new colours in a shadow and copies them into place
  only after the whole statement has been checked.
- **`SCREEN 0` showed the border colour as its background** (fixed
  2026-10-14, D-RG7): `COLOR 15,4,7` gave white on cyan, where the VG-8020
  gives white on blue. The colour call zerobas uses (from C-BIOS) wrote the
  border colour into the video chip's text-background bits in every mode. It
  turned up while comparing the screens of a cartridge game on both machines:
  nothing on its screen differed, but the colour register did, and a direct
  test in `SCREEN 0` showed the visible difference.
- **`COLOR` did not set the drawing colour cell `ATRBYT`** (fixed 2026-09-25,
  D-ADDR29), found by comparing which work-area cells each machine writes.
- **The tests read two cells, not one.** Each `COLOR` row reads the cell it
  must change and the foreground it must leave alone, so a parser that moved
  `,5` into the foreground position would fail.

## Where it lives

`scr_color` in [overflow/scrstmt.asm](../../overflow/scrstmt.asm), a tenant of the overflow ROM's page 1 since 2026-11-04
(the second overflow ROM's from 2026-10-24, D-P0CB slice D), with the range check `scc_eval` and the apply step
`scc_apply` beside it. The colours reach the screen through
the BIOS colour call, which zerobas takes from C-BIOS ([cbios/src](../../cbios/src)); the one
change it needed, R#7 in SCREEN 1..3, is now C-BIOS's own.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make kwsweep` — one row per position (each reading two cells) and the
  error rows for {2, 5, 13}.
- `make rg7-acceptance` — the colour register after `COLOR` in each screen
  mode, and `SCREEN 1`'s colour table.
- `make kwram` — the RAM-usage comparison.
