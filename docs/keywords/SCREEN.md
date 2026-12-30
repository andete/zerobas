<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `SCREEN` — choose the display mode

> **Compared with the real machines:** no difference known.

## Summary

`SCREEN m` switches the display to another mode. An MSX1 has four: 0 is 40-column text, 1 is 32-column text, 2 is
high-resolution graphics and 3 is multicolour (low-resolution) graphics. Further arguments set the sprite size, the key
click and two cassette and printer settings.

## Syntax

```
SCREEN [<mode>] [, [<sprite size>] [, [<key click>] [, [<baud>] [, <printer>]]]]
```

Every argument is a numeric expression and every one may be left out, but at
least one must be present.

## Details

- **The work-area cell `SCRMOD` (`&HFCAF`) holds the mode in use.** Switching
  back to text with `SCREEN 0` clears the screen.
- **Sprite size**, 0 to 3: it becomes the two low bits of the VDP register
  copy `RG1SAV` (`&HF3E0`), and the rest of that register is left alone. **It clears all the sprites** (`CLRSPR`): the patterns are 0,
  every sprite is off the screen in the text's colour, and only its x stays. Without the argument the sprites leave the screen too, but the patterns stay.
- **Key click**, 0 to 255, stored as given in `CLIKSW` (`&HF3DB`):
  `SCREEN ,,2` stores 2, not 1. With 0 a key makes no sound, with anything else [it clicks](../concepts/sound-calls.md#the-key-click).
- **Baud**, 1 or 2 (the cassette speed): 0 and 3 are refused. **Printer**, 0 to 255, stored in `NTMSXP` (`&HF417`): 0 for an MSX printer, anything else for one without the graphic characters:
  [`LPRINT`](LPRINT.md) then sends a blank for such a character, and on a Japanese machine katakana for hiragana.
- **The mode is applied before the later arguments are read.** In
  `SCREEN 2,"A"` the mode changes to 2 and then the `Type mismatch` is raised.
  An error in the mode argument itself changes nothing: after
  `SCREEN 2+0*(1/0)` the mode is still the old one.
- **Fractions are truncated**: `SCREEN 1.6` is mode 1 and `SCREEN 3.6` is
  mode 3 (rounding would have given 4, an error).
- **Back to text for messages and the prompt.** An error in a graphics
  program returns to the last text mode and prints its message there, and
  when a program ends the prompt comes back in the last text mode — `SCREEN 1`
  stays `SCREEN 1`. The function-key line is drawn in both text modes
  ([`KEY`](KEY.md)).
- **The text width is kept per mode** — see [`WIDTH`](WIDTH.md).

### Errors

| you write | you get |
|---|---|
| `SCREEN 4`, `SCREEN -1`, `SCREEN 256` | error 5, `Illegal function call` |
| `SCREEN ,4`, `SCREEN 1,99`, `SCREEN 1,,300`, `SCREEN 1,,,0` | error 5 |
| `SCREEN 32768`, `SCREEN -32769`, `SCREEN 1,70000` | error 6, `Overflow` |
| `SCREEN "1"`, `SCREEN ,"A"`, `SCREEN ,,"A"` | error 13, `Type mismatch` |
| `SCREEN`, `SCREEN ,`, `SCREEN 2,`, `SCREEN 2,,` | error 24, `Missing operand` |
| a sixth argument, even empty: `SCREEN 1,,,,,1`, `SCREEN 1,,,,,` | error 2, `Syntax error` |

## Example

Line 20 switches back to text, which clears the screen — the listing and the
`RUN` line with it — so only the program's own output is left:

```
10 SCREEN 2:M=PEEK(&HFCAF)
20 SCREEN 0:PRINT "Mode was";M
30 SCREEN ,,0:C=PEEK(&HF3DB):SCREEN ,,1
40 PRINT "Click switch";C
50 ON ERROR GOTO 80
60 SCREEN 4
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
Mode was 2
Click switch 0
Error 5
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_screen.out)).

## Differences from the reference

None known. It takes as much memory as on the original machine.

## On MSX2 and up

- The modes run from 0 to 8. The MSX2+ and the turbo R add 10, 11 and 12: `SCREEN 8` with YJK colours.
  `SCREEN 9` is error 5.
- `SCREEN 10` and 11 mix YJK with the 16 colours of the palette. The drawing statements use those 16 in `SCREEN 10`; in `SCREEN 11`
  and 12 they write the byte itself, 0 to 255. So a dot in `SCREEN 10` gets the colour in the upper half of its byte and bit 3 set, and keeps the lower
  three bits; `POINT` gives that colour, and 255 for a dot whose bit 3 is 0. `CLS` fills with the background in the same way. `COPY`, `LINE`, `CIRCLE`, `PAINT` and `DRAW` work in all three ([measured](../../probes/basic/answers/yjkdraw.msx2p.bas)).
- **From one of 10, 11 and 12 to another the picture stays**, with the pages, the palette and the scroll. From 12 to 10 or 11 bit 3 of
  every byte is cleared in lines 0 to 211 of the page that is drawn in: with that bit set a dot would become a palette colour. The BIOS does this with the operation `AND`, and that
  operation stays: a `DRAW` or a radius line of `CIRCLE` that comes next uses it ([measured](../../probes/basic/answers/screenmodes.msx2p.bas)).
- There is a sixth argument, the interlace mode, 0 to 3.
- `SCREEN 0` has 80 columns after a `WIDTH` above 40.

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/scrstmt2_probe.out)).
The modes 10 to 12 are measured on the FS-A1WX, the FS-A1WSX and the FS-A1GT, and zerobas gives the same answers
([results](../../evidence/yjkstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_screen` in [basic/screenmsx1.asm](../../basic/screenmsx1.asm) on MSX1; `scs_arg` reads each argument behind the mode. From MSX2 on the statement is in the BIOS's sub-ROM. The return
to text is `txt_mode` in [basic/repl.asm](../../basic/repl.asm).

The tests are `make spritereg-acceptance screenerr-acceptance kwsweep statesweep-acceptance`.

## Not measured

- What the fourth argument does to the sound on the tape; the tests of `CSAVE` do that.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/screen_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/screen_rules.py --write` -->

**5 rules; 5 hold on the reference. Of the 2541 recorded outputs (each case's error, V, the screen's cells in the work area, and whether a K printed before is still on the screen): 2541 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The mode

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SCREEN-MODE** SCREEN n, 0 to 3, sets the mode in SCRMOD ($FCAF) and clears the screen, also when it is the mode there is. A text mode gets its own WIDTH and the cursor in the first column of the first row; a drawing mode leaves both. POS(0) stays what it was until something is printed. The last point, the colours and the function keys' setting stay too. | 15 | ✓ | ✓ |

#### 2. The other arguments

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SCREEN-OPTIONS** The second, 0 to 3, is the size of the sprites, bits 0 and 1 of video register 1, and stays with a new mode. The third is kept in CLIKSW ($F3DB), the fifth in NTMSXP ($F417). One that is left out stays. | 15 | ✓ | ✓ |

#### 3. The numbers

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SCREEN-NUMBER** Each argument is cut to a whole number. The mode and the size are 0 to 3, the click and the printer 0 to 255, the cassette's speed 1 or 2; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. | 71 | ✓ | ✓ |

#### 4. What is missing or too much

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SCREEN-FORM** Nothing behind SCREEN or behind a comma is error 24; a sixth argument, or its comma, is error 2. What stands before it has been done by then. | 13 | ✓ | ✓ |

#### 5. Which error

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SCREEN-ORDER** Each argument is checked and used before the next one is worked out: SCREEN 2,"A" is error 13 in SCREEN 2. | 7 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kscr.py`](../../probes/basic/spec/kscr.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts in `SCREEN 0` at `WIDTH 37` without the function keys, in `COLOR 15,4,4`, with a `K` at column 3 of row 2 and the cursor at column 10 of row 5; `A%` is 3 and `V` -1. Afterwards it prints the error, `V`, the work-area cells of the screen, and whether the `K` is still there.
[Its results](../../evidence/KSC_run1.out) are compared with what the model in [`kscr_model.py`](../../probes/basic/spec/kscr_model.py) says must come out.
The cases, `[KSC SCREEN 0]` and on:

- 0: `SCREEN0`, 1: `SCREEN1`, 2: `SCREEN2`, 3: `SCREEN3`, 4: `SCREEN1.6`, 5: `SCREEN3.9`, 6: `SCREEN2:SCREEN0`, 7: `SCREEN3:SCREEN2`, 8: `KEYON:SCREEN2`, 9: `KEYON:SCREEN1`, 10: `KEYON:SCREEN2:SCREEN0`, 11: `SCREEN-.9`, 12: `COLOR7,5,3:SCREEN2`, 13: `COLOR7,5,3:SCREEN3`, 14: `LOCATE,,1:SCREEN1`
- 15: `SCREEN,1`, 16: `SCREEN,2`, 17: `SCREEN,3`, 18: `SCREEN,3:SCREEN,0`, 19: `SCREEN,,0`, 20: `SCREEN,,2`, 21: `SCREEN,,255`, 22: `SCREEN,,,1`, 23: `SCREEN,,,2`, 24: `SCREEN,,,,1`, 25: `SCREEN,,,,255`, 26: `SCREEN2,2,0,2,5`, 27: `SCREEN2,3:SCREEN1`, 28: `SCREEN,3:SCREEN2`, 29: `SCREEN2.9,1.9,7.9,2.9,3.9`
- 30: `SCREEN4`, 31: `SCREEN255`, 32: `SCREEN255.9`, 33: `SCREEN256`, 34: `SCREEN-1`, 35: `SCREEN-.9`, 36: `SCREEN32767`, 37: `SCREEN32768`, 38: `SCREEN-32768`, 39: `SCREEN-32769`, 40: `SCREEN"A"`, 41: `SCREENA$`, 42: `SCREEN1/0`, 43: `SCREENA%`, 44: `SCREEN,4`, 45: `SCREEN,3.9`, 46: `SCREEN,255`, 47: `SCREEN,255.9`, 48: `SCREEN,256`, 49: `SCREEN,-1`, 50: `SCREEN,-.9`, 51: `SCREEN,32767`, 52: `SCREEN,32768`, 53: `SCREEN,-32768`, 54: `SCREEN,-32769`, 55: `SCREEN,"A"`, 56: `SCREEN,A$`, 57: `SCREEN,1/0`, 58: `SCREEN,A%`, 59: `SCREEN,,255`, 60: `SCREEN,,255.9`, 61: `SCREEN,,256`, 62: `SCREEN,,-1`, 63: `SCREEN,,-.9`, 64: `SCREEN,,32767`, 65: `SCREEN,,32768`, 66: `SCREEN,,-32768`, 67: `SCREEN,,-32769`, 68: `SCREEN,,"A"`, 69: `SCREEN,,A$`, 70: `SCREEN,,1/0`, 71: `SCREEN,,A%`, 72: `SCREEN,,,0`, 73: `SCREEN,,,3`, 74: `SCREEN,,,2.9`, 75: `SCREEN,,,255`, 76: `SCREEN,,,255.9`, 77: `SCREEN,,,256`, 78: `SCREEN,,,-1`, 79: `SCREEN,,,-.9`, 80: `SCREEN,,,32767`, 81: `SCREEN,,,32768`, 82: `SCREEN,,,-32768`, 83: `SCREEN,,,-32769`, 84: `SCREEN,,,"A"`, 85: `SCREEN,,,A$`, 86: `SCREEN,,,1/0`, 87: `SCREEN,,,A%`, 88: `SCREEN,,,,255`, 89: `SCREEN,,,,255.9`, 90: `SCREEN,,,,256`, 91: `SCREEN,,,,-1`, 92: `SCREEN,,,,-.9`, 93: `SCREEN,,,,32767`, 94: `SCREEN,,,,32768`, 95: `SCREEN,,,,-32768`, 96: `SCREEN,,,,-32769`, 97: `SCREEN,,,,"A"`, 98: `SCREEN,,,,A$`, 99: `SCREEN,,,,1/0`, 100: `SCREEN,,,,A%`
- 101: `SCREEN`, 102: `SCREEN,`, 103: `SCREEN2,`, 104: `SCREEN2,,`, 105: `SCREEN2,1,`, 106: `SCREEN,,,`, 107: `SCREEN,,,,`, 108: `SCREEN1,,,,,1`, 109: `SCREEN1,,,,,`, 110: `SCREEN(2)`, 111: `SCREEN;`, 112: `SCREEN=2`, 113: `SCREEN2;1`
- 114: `SCREEN2,"A"`, 115: `SCREEN2,9`, 116: `SCREEN2,2,1/0`, 117: `SCREEN2,2,0,9`, 118: `SCREEN2+0*(1/0),2`, 119: `SCREEN9,1/0`, 120: `SCREEN2,2,0,2,999`
