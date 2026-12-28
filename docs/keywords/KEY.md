<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `KEY` — function-key texts and the function-key line

> **Compared with the real machines:** no difference known.

## Summary

Each of the ten function keys types a text when it is pressed: F1 types `color `, F5 types `run` and Enter, and so on.
`KEY n,text` changes the text of key n, `KEY LIST` prints all ten, and `KEY ON` / `KEY OFF` show or hide the line at the
bottom of the screen that labels F1 to F5.

## Syntax

```
KEY <n>, <string>
KEY LIST
KEY ON
KEY OFF
```

`n` is 1 to 10. `KEY(n) ON`, `KEY(n) OFF` and `KEY(n) STOP` are a different
statement: they control the function-key interrupt used by `ON KEY GOSUB`
([interrupts and traps](../concepts/interrupts-and-traps.md)).

## Details

- **The ten texts at power-on**:

  | key | text | key | text |
  |---|---|---|---|
  | F1 | `color ` | F6 | `color 15,4,4` + Enter |
  | F2 | `auto ` | F7 | `cload"` |
  | F3 | `goto ` | F8 | `cont` + Enter |
  | F4 | `list ` | F9 | `list.` + Enter + two cursor-ups |
  | F5 | `run` + Enter | F10 | form feed (`CHR$(12)`) + `run` + Enter |

  A Japanese machine, such as the CF-3300, has `color 15,4,7` on F6.
- **`KEY n,text` keeps at most 15 characters**; a longer text is cut. An empty
  text is allowed. The new text is what the key types from then on, and when
  the function-key line is on in a text screen it is redrawn at once.
- **`KEY LIST` prints the ten texts, one per line**, all 16 cells of each, with control characters shown as blanks: F10's form feed shows as a leading space.
- **The function-key line** shows the first characters of F1 to F5 on the
  bottom row. It is on at power-on. While it is on, that row is not part of
  the text screen: scrolling stops at row 22 and `LOCATE 0,23` lands on row 22.
  After `KEY OFF` the row is free again and both reach row 23.
- **Holding SHIFT shows F6 to F10 instead**, whenever BASIC is waiting for a
  key or checking for one: at the prompt, in `INPUT`, `LINE INPUT` and
  `INPUT$`, and in an `INKEY$` loop. A program busy with something else does
  not switch it; letting go of SHIFT switches back. Under `KEY OFF` nothing
  is drawn. `PEEK(&HFBCD)` reads 0 while F6 to F10 are shown, 1 otherwise.
- **The line stays put** across [`CLS`](CLS.md), `SCREEN 0` and a
  [`WIDTH`](WIDTH.md) change, appears in `SCREEN 1` too, and follows the width:
  at `WIDTH 40` each label is 7 characters on an 8-column pitch, and narrower
  widths shrink them.

### Errors

| you write | you get |
|---|---|
| `KEY 0,"A"`, `KEY 11,"A"`, `KEY -1,"X"` | error 5, `Illegal function call` |
| `KEY 1,"AB"+CHR$(0)+"CD"` | error 5, `Illegal function call`; the `AB` is stored |
| `KEY 1,5`, `KEY "A","B"` | error 13, `Type mismatch` |
| `KEY 1` (no text) | error 2, `Syntax error` |
| `KEY LIST 1`, `KEY ON 1`, `KEY OFF 1` | error 2, `Syntax error` |
| `KEY` on its own | error 24, `Missing operand` |

## Example

```
10 KEY 1,"HELLO"
20 KEY LIST
30 ON ERROR GOTO 50
40 KEY 11,"X":END
50 PRINT "Error";ERR:RESUME NEXT
RUN
HELLO
auto
goto
list
run
color 15,4,4
cload"
cont
list.
 run
Error 5
```

The last `run` is F10's, whose first character is a form feed that
`KEY LIST` shows as a blank. Line 10 also changes the F1 label on the
function-key line, which is not part of the output shown here.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_key.out)).

## Differences from the reference

None known.

## On MSX2 and up

The same statement ([measured](../../evidence/keystmt2_probe.out)):

- Above `WIDTH 40` the line is laid out over the whole width: at `WIDTH 80`
  the labels are 15 characters on a 16-column pitch.
- Two texts differ at the start: F6 is `color 15,4,7` on a Japanese machine,
  whose border starts white, and F7 is `load"` on the MSX2+ and the turbo R.
- In `SCREEN 2` and up nothing is drawn, but `KEY ON` and `KEY OFF` still
  count: the line appears, or stays away, at the next text screen.
- `KEY ON` draws the line through the sub-ROM's own entry (`$011D`).

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements
- [How the ROMs fit together](../concepts/rom-layout.md)
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_key` in [basic/key.asm](../../basic/key.asm) reads the statement, and `key_text` there stores the text; `key_list` in [basic/screen.asm](../../basic/screen.asm) prints `KEY LIST`. The ten default texts and
the line itself are the BIOS's: [`INIFNK`](../bios/INIFNK.md), [`DSPFNK`](../bios/DSPFNK.md), [`ERAFNK`](../bios/ERAFNK.md) and
[`FNKSB`](../bios/FNKSB.md). SHIFT is followed by [`CHSNS`](../bios/CHSNS.md).

The tests are `make keystr-acceptance kwsweep keylist-acceptance keystmt2-acceptance keyshift-acceptance keyrepaint-acceptance kwram`.
