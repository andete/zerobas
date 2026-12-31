<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# The screen editor — typing, fixing and re-entering lines

> **Compared with the real machines:** typing, the cursor keys, insert and delete, the CTRL keys and reading a line back with RETURN
> agree with the VG-8020 and the CF-3300 in every case measured.

## Summary

On an MSX there is no separate input line: **the screen is the editor**. What
you type goes onto the screen at the cursor, the cursor keys move freely over
everything that is shown, and nothing happens until you press RETURN. Then BASIC
reads the line the cursor is on **back off the screen** and treats it as if it
had just been typed: a numbered line is stored, anything else runs at once.

That is why the usual way to change a program line is to `LIST` it, move the
cursor up onto it, type over the mistake and press RETURN — and why pressing
RETURN on an old command further up the screen runs it again. The unit BASIC
reads is the **logical line**: one line of text that may cover several screen
rows, because typing (or printing) past the right edge carries on in the next
row.

The same editor serves the prompt, `INPUT`, `LINE INPUT` and `AUTO`.

## How it works

### Rows and logical lines

The text screen is a grid of rows. The VG-8020 starts in `SCREEN 0` with 37
columns (`WIDTH 37`), centred on the screen.
`WIDTH` changes the count, up to 40. While the function-key line is shown
(`KEY ON`, the power-on state) the bottom row belongs to it, not to the text.

Which rows belong together is **not** something the screen itself shows. MSX
keeps a table for it in the published work area: `LINTTB` (`$FBB2`), one byte
per row, where **0 means "this row continues onto the next"** and anything else
means "a line ends here". A character typed or printed past the last column
sets the row's entry to 0. Text written straight into video memory with `VPOKE`
does not, so a full row that was `VPOKE`d is a line on its own even though it
looks exactly like a wrapped one. Scrolling moves the table along with the rows.

### What RETURN does

1. From the cursor's row, step **up** while the row above continues onto this
   one: that is the first row of the logical line.
2. Read the rows **down** to the one that ends the line, all of each row.
3. On the row where input began, start at the column where it began, so the
   `? ` of `INPUT` or the number `AUTO` printed is not part of the answer.
4. Drop blank cells at the end (an empty cell and a typed space look the same).
5. Keep at most **254 characters**; the rest is dropped, without an error. A graphic character (`CHR$(1)` and a letter) counts as
   those two, and so it arrives in strings, comments and `INPUT`: `LEN` of one is 2. The blank with code 0 is left out
   ([`graphline_probe.out`](../../evidence/graphline_probe.out)).
6. Move the cursor to the start of the row below the line's **last** row, then
   hand the text over: to `INPUT`, to the program store, or to be run.

RETURN can be pressed anywhere in the line; the result is the same. Insert
mode ends.

### The keys

| key | code | what it does |
|---|---|---|
| ← → ↑ ↓ | 29 28 30 31 | move the cursor anywhere on the text screen; ends insert mode |
| HOME | 11 | cursor to the top-left corner; the screen stays |
| SHIFT+HOME (CLS) | 12 | clear the screen |
| INS | 18 | switch insert mode on or off |
| DEL | 127 | delete the character under the cursor; the rest of the line moves left |
| BS | 8 | delete the character left of the cursor; the rest moves left |
| TAB | 9 | type spaces up to the next 8-column stop (overwriting, or inserting in insert mode) |
| CTRL+E | 5 | erase from the cursor to the end of the logical line |
| CTRL+U | 21 | erase the whole logical line; the cursor goes to its start |
| CTRL+B / CTRL+F | 2 / 6 | to the start of the previous / next word |
| CTRL+N | 14 | to just after the last character on the logical line's last row |
| CTRL+C | 3 | abandon the line: nothing is stored or run |
| SELECT, ESC | 24, 27 | nothing |
| RETURN | 13 | read the logical line (above) |

A CTRL+letter key gives the letter's code minus 64, so CTRL+H is the same code
as BS, CTRL+K as HOME, CTRL+R as INS and CTRL+M as RETURN.

The details that make these keys work as a unit:

- **Insert mode** pushes the rest of the logical line to the right as you type.
  When the line's last row is full the overflow spills into a new row: a blank
  continuation row is used if there is one; otherwise the rows below move down
  to make room, and on the bottom row the screen scrolls up. The new row is
  there as soon as you type in the last cell of the line, before anything has to
  go into it. In insert mode the cursor shows only its bottom three pixel rows
  instead of a full block. RETURN, the cursor keys, HOME, CLS and the CTRL keys
  end insert mode; BS, DEL, ESC, TAB and the graphic characters keep it on.
- **CTRL+N** looks only at the last row of the logical line. When that row is
  blank, the cursor goes to its first column, even if there is text on the rows
  above it.
- **A word** for CTRL+B and CTRL+F is a run of letters and digits. The characters
  134 to 159 and 166 to 255 count as letters too, on machines of every country
  ([wordchars.out](../../probes/basic/answers/wordchars.out)). These two
  keys move over the whole screen, not only the current line. Without a
  next word CTRL+F goes to the last cell of the text screen; without a previous
  one CTRL+B goes to the top left. A word that starts on column 2 of the top row
  is missed by both: CTRL+F from the top left goes past it, and CTRL+B goes on to
  the top left.
- **CTRL+U inside `INPUT`** erases only back to where the answer began; the
  `? ` stays.
- **CTRL+C inside `INPUT` and `LINE INPUT`** ends the program with `Break in` and
  the line number. Keys typed after it, before `Ok` is there, are kept and
  arrive at the prompt.
- **The function keys type their text** as if it had been typed: F1 types
  `color `, F5 types `run` and RETURN, and SHIFT+F1 to SHIFT+F5 give F6 to
  F10, and while SHIFT is held at the prompt the bottom row shows F6 to F10
  too. The texts, `KEY n,text` and the function-key line are on
  [`KEY`](../keywords/KEY.md).
- **The cursor is a block**: the character under it, drawn inverted. It is
  drawn in the name table that is on the screen, even after a program has
  `POKE`d `TXTNAM` or `T32NAM` to point somewhere else without a `SCREEN`
  statement.

### Around the edges

- **After a graphics program** the prompt, and an `INPUT` inside the program,
  switch back to the last text mode (`SCREEN 0` or `SCREEN 1`) before reading a
  line. `SCREEN 1` typed at the prompt stays.
- **Re-entering a line runs it again, every time.** A line like `A=A+1:PRINT A`
  re-entered three times prints 1, 2, 3.
- **A cursor key inside `INPUT`** may wander onto other rows of the answer and
  edit them; the answer is still the whole logical line, `? ` excluded.

## The BIOS contract

The editor is built from BIOS calls that a program can use too. Each has [its own page](../bios/index.md); these rules hold for all of them:

- **The function-key line is on row `CRTCNT`** (`$F3B1`), normally 24. While it is shown the text ends one row above it.
  [`DSPFNK`](../bios/DSPFNK.md) scrolls the text up first when the cursor is on that row.
- **It shows the first five strings of `FNKSTR`.** Each gets (width + 1) ÷ 5 cells, one of them left empty.
- **`CHR$(1)` and a byte from `$40` to `$5F`** is one graphic character: the byte minus `$40`.
- **`LINTTB`**: clearing the screen sets it to 24, 23, … 1, so every row ends a line.
- **Reading a line:** [`PINLIN`](../bios/PINLIN.md) takes the whole line from column 1. `INLIN` takes it from the column where the cursor
  was, and `QINLIN` does so after printing `? `.
- **Waiting for a key:** [`CHGET`](../bios/CHGET.md) waits, `CHSNS` only looks. Both return with interrupts on.

## Example

A wrapped `PRINT` marks its first row as continuing; the next row ends the
line:

```
10 CLS
20 PRINT STRING$(40,"a");"b"
30 A=PEEK(&HFBB2):B=PEEK(&HFBB3)
40 PRINT A=0;B=0
RUN
aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
b
-1  0
```

`-1` is "true": row 1's entry is 0 (it continues), row 2's is not. The program
prints the comparison rather than the values, because the non-zero value
can differ between machines. The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_screen-editor.out)).

## Differences from the reference

None known.

Not measured: CTRL with the keypad, cursor and special keys, and how many rows the longest line can take.

## In zerobas

BASIC has no editor of its own. It calls the BIOS, as the original machines do ([measured](../../evidence/linein_probe.out)):

| who reads | the BIOS call | the line starts at |
|---|---|---|
| the prompt | `PINLIN` (`$00AE`) | column 1 |
| `AUTO` | `PINLIN` | column 1, so the number is part of the line |
| `INPUT` | `QINLIN` (`$00B4`), which prints the `? ` | the column after it |
| `LINE INPUT` | `INLIN` (`$00B1`) | the cursor's column |

The line comes back in `BUF` (`$F55E`), with the carry flag set when CTRL+C or CTRL+STOP ended it. The hooks `H.PINL`, `H.QINL` and `H.INLI` are called on the way.
`INPUT` goes to a text screen first. `LINE INPUT` does not: in `SCREEN 2` it reads an empty line, as on the VG-8020.

The editor is C-BIOS's [inlin.asm](../../cbios/src/inlin.asm). The prompt is in [basic/repl.asm](../../basic/repl.asm), `INPUT` and `LINE INPUT` are in
[basic/input.asm](../../basic/input.asm).

Random keys typed on the six original machines and on zerobas are compared with
[random_keys.py](../../probes/programs/random_keys.py) (`make random-acceptance`). The other tests are `make screditor-acceptance ctrlkeys-acceptance linemax-acceptance keyshift-acceptance curgeo-acceptance`.

## Related pages

- [`program-text.md`](program-text.md) — what happens to a numbered line after
  RETURN.
- [`INPUT`](../keywords/INPUT.md), [`AUTO`](../keywords/AUTO.md),
  [`KEY`](../keywords/KEY.md), [`WIDTH`](../keywords/WIDTH.md),
  [`CLS`](../keywords/CLS.md), [`LOCATE`](../keywords/LOCATE.md),
  [`CSRLIN`](../keywords/CSRLIN.md), [`LIST`](../keywords/LIST.md);
  [`screen-modes.md`](screen-modes.md), [`interrupts-and-traps.md`](interrupts-and-traps.md).
