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
  that belongs to the new width: the last column where a zone starts. Zones are 14 columns, and only a whole one counts: at width 28 there are two, at 27 one.
- **A new width clears only the text.** Letters that a program changed, their colours in `SCREEN 1` and the sprites stay, on MSX1 too.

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

This is a screen of 40 columns; on a machine that starts with 37, type `WIDTH 40` first. Line 20 asks for the width that is there, so it does nothing, and the listing stays on the
screen. A `WIDTH` to any other value would have cleared it.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_width.out)).

## Differences from the reference

None known.


## On MSX2 and up

- The width goes to 80 in `SCREEN 0`; above 40 the screen switches to the 80-column text mode.
- A drawing mode keeps its picture as long as the width stays on the same side: from up to 40 to above it, or back, the screen becomes `SCREEN 0`.
  With `SCREEN 1` as the last text screen it always stays ([measured](../../probes/basic/answers/width4180.msx2.bas)).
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

The tests are `make width-acceptance kwsweep statesweep-acceptance`.

## Not measured

- The errors of a number that is the width already with something behind it.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/width_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/width_rules.py --write` -->

**3 rules; 3 hold on the reference. Of the 1071 recorded outputs (each case's error, V, the screen's cells in the work area, and whether a K printed before is still on the screen): 1071 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. A new width

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-WIDTH-SIZE** WIDTH n sets the width in LINLEN ($F3B0), keeps it for the text mode in LINL32 ($F3AF) or LINL40 ($F3AE), and sets CLMLST ($F3B2), the start of the last comma zone. The text screen is cleared, with the cursor and POS(0) at 0; a drawing screen and POS(0) stay. The width there is already changes nothing. | 20 | ✓ | ✓ |

#### 2. The number

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-WIDTH-NUMBER** It is cut to a whole number, and is 1 to 32 in SCREEN 1 and 1 to 40 in SCREEN 0. On a drawing screen the text mode before it counts. Other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. Nothing changes then. | 23 | ✓ | ✓ |

#### 3. What is missing or too much

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-WIDTH-FORM** Nothing behind WIDTH is error 24. Anything behind the number is error 2, after the width is set. | 8 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kscr.py`](../../probes/basic/spec/kscr.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts in `SCREEN 0` at `WIDTH 37` without the function keys, in `COLOR 15,4,4`, with a `K` at column 3 of row 2 and the cursor at column 10 of row 5; `A%` is 3 and `V` -1. Afterwards it prints the error, `V`, the work-area cells of the screen, and whether the `K` is still there.
[Its results](../../evidence/KSC_run1.out) are compared with what the model in [`kscr_model.py`](../../probes/basic/spec/kscr_model.py) says must come out.
The cases, `[KSC WIDTH 0]` and on:

- 0: `WIDTH37`, 1: `WIDTH40`, 2: `WIDTH1`, 3: `WIDTH14`, 4: `WIDTH15`, 5: `WIDTH28`, 6: `WIDTH29`, 7: `WIDTH32`, 8: `WIDTH39.9`, 9: `SCREEN1:WIDTH32`, 10: `SCREEN1:WIDTH5`, 11: `WIDTH30:SCREEN1`, 12: `SCREEN1:WIDTH20:SCREEN0`, 13: `WIDTH30:SCREEN1:SCREEN0`, 14: `SCREEN2:WIDTH30`, 15: `SCREEN1:SCREEN2:WIDTH30`, 16: `SCREEN3:WIDTH40`, 17: `KEYON:WIDTH40`, 18: `KEYON:WIDTH37`, 19: `WIDTH40:WIDTH37`
- 20: `WIDTH0`, 21: `WIDTH41`, 22: `WIDTH41.9`, 23: `WIDTH40.9`, 24: `WIDTH.9`, 25: `WIDTH-.9`, 26: `WIDTH255`, 27: `WIDTH255.9`, 28: `WIDTH256`, 29: `WIDTH-1`, 30: `WIDTH-.9`, 31: `WIDTH32767`, 32: `WIDTH32768`, 33: `WIDTH-32768`, 34: `WIDTH-32769`, 35: `WIDTH"A"`, 36: `WIDTHA$`, 37: `WIDTH1/0`, 38: `WIDTHA%`, 39: `SCREEN1:WIDTH33`, 40: `SCREEN1:WIDTH0`, 41: `SCREEN1:SCREEN2:WIDTH33`, 42: `SCREEN2:WIDTH41`
- 43: `WIDTH`, 44: `WIDTH,`, 45: `WIDTH30,`, 46: `WIDTH30,30`, 47: `WIDTH41,`, 48: `WIDTH(30)`, 49: `WIDTH=30`, 50: `WIDTH;`
