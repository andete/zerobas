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

Each argument is a numeric expression. At least one must be present, or a comma: `COLOR` alone is `Missing operand` on an MSX1.

## Details

- **The three values land in the documented work-area cells** `FORCLR`
  (`&HF3E9`), `BAKCLR` (`&HF3EA`) and `BDRCLR` (`&HF3EB`), so a program can
  read them back with `PEEK`. The example does.
- **An omitted position is skipped, not shifted.** `COLOR ,5` changes only the
  background; the foreground keeps its value. `COLOR ,,3` changes only the
  border. `COLOR ,4`, `COLOR 15,,4` and `COLOR ,,4` are all legal.
- **All or nothing.** If any argument is wrong, nothing changes: after a
  rejected `COLOR 7,99` the foreground is still what it was. Only something
  behind the third colour is found after the three have been set.
- **A comma behind the foreground may stand alone**: `COLOR 7,` is `COLOR 7`, and
  `COLOR ,` changes nothing on an MSX1. From MSX2 on it is `Missing operand`.
- **The foreground is also the drawing colour.** `COLOR` copies the foreground
  into `ATRBYT`, the colour of the last graphics statement (`COLOR 5` makes it 5; `COLOR ,1` sets it to the foreground). [`DRAW`](DRAW.md) uses it when no colour is given;
  `PSET`, `LINE`, `CIRCLE` and `PAINT` take the foreground.
- **In `SCREEN 0` the border colour does nothing.** The text screen has one
  background, and the background argument sets it: `COLOR 15,4,7` gives white
  on blue, border included. In `SCREEN 1` the first two arguments recolour the whole text at once, and the third is the border around it.
  In `SCREEN 2` and `3` a picture keeps its colours: the new background counts for a dot of `PRESET` at once and for the rest from the next `CLS` or `SCREEN`; the border changes at once ([measured](../../probes/basic/answers/drawing_order.out)).

### Errors

| you write | you get |
|---|---|
| `COLOR 16`, `COLOR -1`, `COLOR 256`, `COLOR 15,99`, `COLOR 15,4,99` | error 5, `Illegal function call` |
| `COLOR "A"`, `COLOR ,"A"`, `COLOR 7,"A"` | error 13, `Type mismatch` |
| `COLOR` on its own | error 24, `Missing operand` |
| a comma behind the background's place: `COLOR 15,4,`, `COLOR ,,` | error 24, `Missing operand` |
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

- The colours run from 0 to 15, in `SCREEN 6` to 31 and in `SCREEN 8`, 11 and 12 to 255 ([measured](../../probes/basic/answers/yjkdraw.msx2p.bas)).
- `COLOR` alone, `COLOR=NEW` and `COLOR=(…)` change the palette and its copy in video memory ([measured](../../probes/basic/answers/bsavevram.msx2.bas)). `COLOR` alone and `COLOR=NEW` give the standard palette back; `COLOR=RESTORE` takes the palette from its copy in video memory.
- `COLOR=(colour,red,green,blue)` sets one palette colour, each part 0 to 7; a part left out stays. It waits until the VDP has
  finished the picture, so it takes one picture and the colour never changes halfway down the screen
  ([measured](../../evidence/modeframe_probe.py)).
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

The tests are `make kwsweep rg7-acceptance statesweep-acceptance`.

## Not measured

- The picture on a television: only the values in the work area and the video chip's registers are compared.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/color_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/color_rules.py --write` -->

**4 rules; 4 hold on the reference. Of the 1764 recorded outputs (each case's error, V, the screen's cells in the work area, and whether a K printed before is still on the screen): 1764 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The three colours

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-COLOR-SET** COLOR f,b,r keeps the text's colour in FORCLR ($F3E9), the background's in BAKCLR ($F3EA) and the border's in BDRCLR ($F3EB); one that is left out stays. ATRBYT ($F3F2) gets the text's colour each time. In SCREEN 0 and 1 the whole text gets f and b at once, in SCREEN 1 to 3 the border gets r; a picture in SCREEN 2 or 3 stays as it is. | 17 | ✓ | ✓ |

#### 2. The numbers

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-COLOR-NUMBER** Each argument is cut to a whole number and is 0 to 15; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. Nothing changes then. | 49 | ✓ | ✓ |

#### 3. What is missing or too much

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-COLOR-FORM** COLOR alone and a comma behind the background's place are error 24. A comma behind the text's place is allowed. Anything else behind one or two colours is error 2 and changes nothing; behind the third it is error 2 after the colours are set. | 13 | ✓ | ✓ |

#### 4. Which error

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-COLOR-ORDER** Each argument is checked before the next one is worked out, and nothing is set before the last one is right: COLOR 99,1/0 is error 5. | 5 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kscr.py`](../../probes/basic/spec/kscr.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts in `SCREEN 0` at `WIDTH 37` without the function keys, in `COLOR 15,4,4`, with a `K` at column 3 of row 2 and the cursor at column 10 of row 5; `A%` is 3 and `V` -1. Afterwards it prints the error, `V`, the work-area cells of the screen, and whether the `K` is still there.
[Its results](../../evidence/KSC_run1.out) are compared with what the model in [`kscr_model.py`](../../probes/basic/spec/kscr_model.py) says must come out.
The cases, `[KSC COLOR 0]` and on:

- 0: `COLOR7,5,3`, 1: `COLOR7`, 2: `COLOR,5`, 3: `COLOR,,3`, 4: `COLOR7,5`, 5: `COLOR7,,3`, 6: `COLOR,5,3`, 7: `COLOR0,0,0`, 8: `COLOR15,4,4`, 9: `SCREEN1:COLOR7,5,3`, 10: `SCREEN2:COLOR7,5,3`, 11: `SCREEN3:COLOR7,5,3`, 12: `SCREEN2:COLOR7,5,3:SCREEN0`, 13: `COLOR7.9,5.9,3.9`, 14: `COLOR7,5,3:SCREEN1`, 15: `SCREEN2:PSET(9,9),8:COLOR7:V=PEEK(&HF3F2)`, 16: `SCREEN2:PSET(9,9),8:COLOR,5:V=PEEK(&HF3F2)`
- 17: `COLOR15`, 18: `COLOR15.9`, 19: `COLOR16`, 20: `COLOR-.9`, 21: `COLOR255`, 22: `COLOR255.9`, 23: `COLOR256`, 24: `COLOR-1`, 25: `COLOR-.9`, 26: `COLOR32767`, 27: `COLOR32768`, 28: `COLOR-32768`, 29: `COLOR-32769`, 30: `COLOR"A"`, 31: `COLORA$`, 32: `COLOR1/0`, 33: `COLORA%`, 34: `COLOR,15`, 35: `COLOR,15.9`, 36: `COLOR,16`, 37: `COLOR,255`, 38: `COLOR,255.9`, 39: `COLOR,256`, 40: `COLOR,-1`, 41: `COLOR,-.9`, 42: `COLOR,32767`, 43: `COLOR,32768`, 44: `COLOR,-32768`, 45: `COLOR,-32769`, 46: `COLOR,"A"`, 47: `COLOR,A$`, 48: `COLOR,1/0`, 49: `COLOR,A%`, 50: `COLOR,,15`, 51: `COLOR,,15.9`, 52: `COLOR,,16`, 53: `COLOR,,255`, 54: `COLOR,,255.9`, 55: `COLOR,,256`, 56: `COLOR,,-1`, 57: `COLOR,,-.9`, 58: `COLOR,,32767`, 59: `COLOR,,32768`, 60: `COLOR,,-32768`, 61: `COLOR,,-32769`, 62: `COLOR,,"A"`, 63: `COLOR,,A$`, 64: `COLOR,,1/0`, 65: `COLOR,,A%`
- 66: `COLOR`, 67: `COLOR,`, 68: `COLOR,,`, 69: `COLOR7,`, 70: `COLOR7,5,`, 71: `COLOR7,5,3,`, 72: `COLOR7,5,3,1`, 73: `COLOR=NEW`, 74: `COLOR=`, 75: `COLOR=(1,2,3,4)`, 76: `COLOR=RESTORE`, 77: `COLOR(7),(5)`, 78: `COLOR;`
- 79: `COLOR7,99`, 80: `COLOR99,1/0`, 81: `COLOR7,5,99`, 82: `COLOR7,99,1/0`, 83: `COLOR300,`
