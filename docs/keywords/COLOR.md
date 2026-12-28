<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `COLOR` — set the foreground, background and border colours

> **Compared with the real machines:** no difference known.

## Summary

`COLOR fg,bg,border` sets the three screen colours, each a palette number from 0 to 15. Any of the three can be left
out, and a colour that is left out keeps its current value.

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
  rejected `COLOR 7,99` the foreground is still what it was.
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
though its low byte is 0. 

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
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_color.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## On MSX2 and up

- The colours run from 0 to 15, in `SCREEN 6` to 31 and in `SCREEN 8` to 255.
- `COLOR` alone and `COLOR=NEW` give the standard palette back; `COLOR=RESTORE` takes the palette from its copy in video memory.
- `COLOR=(colour,red,green,blue)` sets one palette colour, each part 0 to 7; a part left out stays.
- `COLOR SPRITE(plane)=colour` gives all 16 lines of a sprite one colour, 0 to 127; `COLOR SPRITE$(plane)=text` gives each line the
  byte of its own, as far as the text goes. Both need `SCREEN 4` or up (error 5), and take the byte as it is: 64 and 32 are the
  VDP's bits for sprites that mix and do not collide, and in `COLOR SPRITE$` 128 is the shift to the left.
  ([`sprstmt2_probe.out`](../../evidence/sprstmt2_probe.out))

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/scrstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_color` in [basic/screenmsx1.asm](../../basic/screenmsx1.asm) on MSX1, with the range check `clr_eval` and the apply step `clr_set` beside it. From MSX2 on
the statement is in the BIOS's sub-ROM. The colours reach the screen through
the BIOS call [`CHGCLR`](../bios/CHGCLR.md).

The tests are `make kwsweep rg7-acceptance kwram`.
