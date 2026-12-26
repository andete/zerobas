<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `KEY` — function-key texts and the function-key line

> **Status (2026-10-09):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. One recorded
> difference: one work-area cell reads differently while the key line is on
> (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

Each of the ten function keys types a text when it is pressed: F1 types
`color `, F5 types `run` and Enter, and so on. `KEY n,text` changes the text of
key n, `KEY LIST` prints all ten, and `KEY ON` / `KEY OFF` show or hide the
line at the bottom of the screen that labels F1 to F5. zerobas behaves like the
Philips VG-8020 for every case we have measured.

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

- **The ten texts at power-on**, the VG-8020's:

  | key | text | key | text |
  |---|---|---|---|
  | F1 | `color ` | F6 | `color 15,4,4` + Enter |
  | F2 | `auto ` | F7 | `cload"` |
  | F3 | `goto ` | F8 | `cont` + Enter |
  | F4 | `list ` | F9 | `list.` + Enter + two cursor-ups |
  | F5 | `run` + Enter | F10 | form feed (`CHR$(12)`) + `run` + Enter |

  The National CF-3300 has `color 15,4,7` on F6. zerobas ships the VG-8020's
  text on both its builds, by Joost's rule for differences of style between
  the two reference machines (2026-09-04: *"when there is stylish differences
  (color, screen) between the oracles, pick the VG8020"*).
- **`KEY n,text` keeps at most 15 characters**; a longer text is cut. An empty
  text is allowed. The new text is what the key types from then on, and when
  the function-key line is on in a text screen it is redrawn at once.
- **`KEY LIST` prints the ten texts, one per line**, with control characters
  shown as blanks: F10's form feed shows as a leading space.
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
Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_key.out`](../../evidence/kwdoc_key.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**: the set
of documented work-area cells each machine writes is not the same.

## On MSX2 and up

The same statement, on three machines and on zerobas's MSX2 test machine
([`keystmt2_probe.out`](../../evidence/keystmt2_probe.out)):

- Above `WIDTH 40` the line is laid out over the whole width: at `WIDTH 80`
  the labels are 15 characters on a 16-column pitch.
- Two texts differ at the start: F6 is `color 15,4,7` on a Japanese machine,
  whose border starts white, and F7 is `load"` on the MSX2+ and the turbo R
  (measured on the Sony HB-F1XD and HB-F900 and the Panasonic FS-A1WSX and
  FS-A1GT).
- In `SCREEN 2` and up nothing is drawn, but `KEY ON` and `KEY OFF` still
  count: the line appears, or stays away, at the next text screen.
- `KEY ON` draws the line through the sub-ROM's own entry (`$011D`).

## What we found, and how

- **`KEY LIST` prints all 16 cells of a key** (fixed 2026-12-25). zerobas
  stopped at the end of the text, which looks the same until the screen is 16
  columns wide or less: there every key takes a second row on the references.
  A code from 1 to 31 is a space, but `CHR$(1)` with a letter from `@` to `_`
  after it is the graphic character it stands for
  ([`keylist_probe.out`](../../evidence/keylist_probe.out)).
- **`CHR$(0)` in a key's text** (fixed 2026-12-25) is error 5 on the
  references, and what stood before it is stored. zerobas took it.
- **`KEY n,text` left the old text on the line** (fixed 2026-10-30,
  D-KEYREPAINT; found by a test program that sets its own keys). The new text
  was stored but the bottom row kept showing `color auto ...` until the next
  `CLS`; the VG-8020 redraws it at once, in `SCREEN 0` and `SCREEN 1`. Under
  `KEY OFF`, and in the graphics screens, nothing is drawn on either machine.

- **SHIFT did not switch the line to F6 to F10** (fixed 2026-10-12,
  D-KEYSHIFT; reported by Joost). An earlier measurement (2026-09-26) had
  called the switch refuted: it held SHIFT during a busy loop, where the
  VG-8020 indeed does not switch, and the test tool could not read the screen
  while the key was down. Reading it with the key held showed the switch at
  the prompt, and in every wait for a key -- including an `INKEY$` loop,
  which was predicted not to switch
  ([`keyshift_wait.out`](../../evidence/keyshift_wait.out)).
- **`KEY n,text` and `KEY LIST` were missing** (shipped 2026-09-10, D-KEYSTR).
  Measuring them showed a bigger gap than the statement: zerobas had no
  function-key texts at all, where the references hold ten defaults at power-on.
  All 160 bytes were read from both references, which is how the F6
  difference and the hidden control characters were found
  ([spec-basic-keystr-scout.md](../spec-basic-keystr-scout.md)).
- **A bare `KEY` was `Syntax error`** where both references say
  `Missing operand` (fixed 2026-09-07, D-BAREFIX).
- **`KEY ON` drew nothing** (fixed 2026-09-17, D-FNKLINE and D-SCROLLBOUND).
  The BIOS zerobas runs on paints no function-key line, so `KEY ON` and
  `KEY OFF` had nothing to switch. Joost chose to draw it ourselves
  (2026-09-17: *"go with option c for KEY"*); the layout was measured from the
  VG-8020's screen first, and the row was then reserved so that scrolling and
  `LOCATE` stop above it.
- **The line was hidden at power-on** (fixed 2026-09-25, D-KEYBOOT), although
  the VG-8020 shows it from the first screen.
- **`CLS`, `SCREEN 0` and `WIDTH` erased it, `SCREEN 1` never showed it, and it
  ignored `WIDTH`** (all fixed 2026-09-26: D-KEYCLS, D-KEYSCR1, D-KEYWIDTH). The
  layout rule for every width was measured over 24 widths.
- **A test that agreed on a blank.** The first attempt to test `KEY ON` read a
  fixed spot on the screen and passed on both machines — because both had a
  space there. The tests now read where the cursor stops, which does not depend
  on the screen layout.

## Where it lives

`ex_key` in [basic/key.asm](../../basic/key.asm) reads the statement, and `key_text` there stores the text; `key_list` in [basic/screen.asm](../../basic/screen.asm) prints `KEY LIST`. The ten default texts and
the line itself are the BIOS's: [`INIFNK`](../bios/INIFNK.md), [`DSPFNK`](../bios/DSPFNK.md), [`ERAFNK`](../bios/ERAFNK.md) and
[`FNKSB`](../bios/FNKSB.md). SHIFT is followed by [`CHSNS`](../bios/CHSNS.md), as on the references.

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements
- [ROM layout](../concepts/rom-layout.md) — how zerobas is put together
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make keystr-acceptance` — the range of `n`, the empty text, and `KEY LIST`
  after power-on, after an assignment and after a 20-character text.
- `make kwsweep` — `KEY LIST` after an assignment, F1 pressed after
  `KEY 1,...` (the text it types comes back through `INKEY$`), `KEY ON` and
  `KEY OFF` read through where `LOCATE 0,23` lands, and the error rows for
  {2, 5, 13}.
- `make keylist-acceptance` — every character `KEY LIST` prints, at six widths and with
  control codes in a text, against the VG-8020.
- `make keystmt2-acceptance` — 199 lines with `KEY`, `CLS` and `BEEP` on MSX2, in every screen.
- `make keyshift-acceptance` — SHIFT held at the prompt, in `INPUT`,
  `LINE INPUT`, `INPUT$`, an `INKEY$` loop, a busy loop and under `KEY OFF`,
  read while held and after release, against the VG-8020.
- `make keyrepaint-acceptance` — the line read back after `KEY n,text` in
  `SCREEN 0`, `SCREEN 1`, under `KEY OFF` and in `SCREEN 2`, against the VG-8020.
- `make kwram` — the RAM-usage comparison.
