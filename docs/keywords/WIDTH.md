<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `WIDTH` — set the number of text columns

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`WIDTH n` sets how many characters fit on a line of text: 1 to 40 in `SCREEN 0`, 1 to 32 in `SCREEN 1`. Changing it
clears the screen and centres the narrower text area; asking for the width already in force does nothing at all.

## Syntax

```
WIDTH <columns>
```

One numeric argument, always.

## Details

- **The limit depends on the screen mode**: 1..32 in `SCREEN 1`, and 1..40 in
  `SCREEN 0`. On a graphics screen the text mode you came from counts.
- **Each text mode remembers its own width.** The width of `SCREEN 1` is kept in
  `LINL32` (`&HF3AF`), that of `SCREEN 0` in `LINL40` (`&HF3AE`); the width in
  force is `LINLEN` (`&HF3B0`). Going back to a mode brings back that mode's
  width: `SCREEN 0:WIDTH 32:SCREEN 1:SCREEN 0` is at width 32 again.
- **A new width clears the screen; the same width does not.** After
  `PRINT "KKKK":WIDTH 37` at width 37, the four K's and the cursor are still
  where they were.
- **The function-key line follows the width.** Its five fields shrink with
  narrower text, and at the narrowest widths (measured at 5 and 1) the line is
  blank. See [`KEY`](KEY.md).
- **Fractions are truncated before the check**: `WIDTH 40.9` is 40 and
  accepted, `WIDTH 41.9` is 41 and refused, `WIDTH -0.5` is 0 and refused.
- **A refused `WIDTH` changes nothing.**
- **The power-on width** in `SCREEN 0` is 37 on a European machine and 39 on a Japanese one.
- **[`POS(0)`](POS.md) becomes 0** with a new width, but keeps its value on a drawing screen. The cell `CLMLST` (`&HF3B2`), the column where the last comma zone of `PRINT` starts, always gets the value
  that belongs to the new width.

### Errors

| you write | you get |
|---|---|
| `WIDTH 0`, `WIDTH 41` (in `SCREEN 1`: `WIDTH 33`), `WIDTH 256` | error 5, `Illegal function call` |
| `WIDTH 32768`, `WIDTH -32769` | error 6, `Overflow` |
| `WIDTH "40"`, `WIDTH A$` | error 13, `Type mismatch` |
| `WIDTH` on its own | error 24, `Missing operand` |
| `WIDTH ,` | error 2, `Syntax error` |
| `WIDTH 32,` | width 32 is applied, then error 2 |
| `WIDTH 41,` | error 5 — the range is checked before the stray comma |

## Example

```
10 PRINT "Width";PEEK(&HF3B0)
20 WIDTH 40
30 PRINT "Screen kept"
40 ON ERROR GOTO 80
50 WIDTH 41
60 WIDTH "A"
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
Width 40
Screen kept
Error 5
Error 13
```

The width is already 40, so line 20 does nothing and the listing stays on the
screen. A `WIDTH` to any other value would have cleared it.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_width.out)).

## Differences from the reference

None known.

Not measured on the VG-8020: the errors of a `WIDTH` to the width already in force.

## On MSX2 and up

- The width goes to 80 in `SCREEN 0`; above 40 the screen switches to the 80-column text mode.
- The drawing modes keep their picture with a width up to 40; above it the screen becomes `SCREEN 0`.
- From 40 columns or less to more, or back, the screen mode is set again, with the standard palette. Any other new width only clears the
  text: letters a program changed in video memory and `SET SCROLL` stay.

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/scrstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_width` in [basic/screenmsx1.asm](../../basic/screenmsx1.asm) on MSX1 (from MSX2 on it is in the BIOS's sub-ROM): the range check
per mode, the no-op test against `LINLEN`, then the BIOS mode switch to apply
the new width, which also draws the function-key line again.

The tests are `make width-acceptance kwsweep kwram`.
