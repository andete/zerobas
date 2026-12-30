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
  every sprite is off the screen in the text's colour, and only its x stays.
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
  and 12 they write the byte itself, 0 to 255.
- **From one of 10, 11 and 12 to another the picture stays**, with the pages, the palette and the scroll. From 12 to 10 or 11 bit 3 of
  every byte is cleared in lines 0 to 211 of the page that is drawn in: with that bit set a dot would become a palette colour.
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

The tests are `make spritereg-acceptance screenerr-acceptance kwsweep kwram`.
