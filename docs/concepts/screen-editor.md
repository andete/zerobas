<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# The screen editor — typing, fixing and re-entering lines

> **Status (2026-10-09):** every editing behaviour measured so far agrees with
> the VG-8020, and with the CF-3300 wherever it was asked too: typing, the cursor
> keys, INS / DEL / BS, the CTRL editing keys, TAB, the function keys, and reading
> a line that spans several rows back when RETURN is pressed. No TIER 1–3 item
> is open at the BASIC level. The one visible difference there is the prompt,
> which reads `ZB` by decision (below). **The BIOS calls underneath (2026-11-17)
> do have open items, TIER 1 and 3 among them** (the key line's labels and row,
> DSPFNK's scroll, PINLIN's start, the boot-time key strings). They are listed
> per call in [docs/bios/index.md](../bios/index.md)'s differences column, and
> what ties them together is in "The BIOS contract" below.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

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

zerobas reads the screen the same way, with the same keys. The same editor
serves the prompt, `INPUT`, `LINE INPUT` and `AUTO`.

## How it works

### Rows and logical lines

The text screen is a grid of rows. The VG-8020 starts in `SCREEN 0` with 37
columns (`WIDTH 37`), centred on the screen; zerobas starts at 37 too.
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
| CTRL+N | 14 | to just after the last character of the logical line |
| CTRL+C | 3 | abandon the line: nothing is stored or run |
| SELECT, ESC | 24, 27 | nothing |
| RETURN | 13 | read the logical line (above) |

A CTRL+letter key gives the letter's code minus 64, so CTRL+H is the same code
as BS, CTRL+K as HOME, CTRL+R as INS and CTRL+M as RETURN; zerobas's editor
acts on the code, whichever key produced it.

The details that make these keys work as a unit:

- **Insert mode** pushes the rest of the logical line to the right as you type.
  When the line's last row is full the overflow spills into a new row: a blank
  continuation row is used if there is one; otherwise the rows below move down
  to make room, and on the bottom row the screen scrolls up. The cursor then
  shows only its bottom three pixel rows instead of a full block. RETURN, the
  cursor keys, HOME, CLS and the CTRL keys end insert mode; BS does not, and
  TAB keeps it on.
- **A word** for CTRL+B and CTRL+F is a run of letters and digits. These two
  keys move over the whole screen, not only the current line.
- **CTRL+U inside `INPUT`** erases only back to where the answer began; the
  `? ` stays.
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

The screen editor is built from the text region's BIOS calls; each has a measured page under
[docs/bios/](../bios/index.md). A few rules hold ACROSS those calls. They are stated once here, each
pointing to the rules that measured it on the VG-8020; the detail stays on the call pages.

- **The function-key line lives on row CRTCNT, and no call changes CRTCNT.** INITXT / INIT32 and
  CLS draw it there, and DSPFNK / FNKSB too: on row 13 when CRTCNT is 13, off the screen's rows when
  it is 0 or 30 ([INITXT](../bios/INITXT.md) R-I-KEYPLACE / R-I-KEYOUT / R-I-CRTCNT,
  [DSPFNK](../bios/DSPFNK.md) R-K-DSP, [CLS](../bios/CLS.md) R-C-TEXT). zerobas uses row 24 and sets
  CRTCNT to 24 (D-INITEDGES).
- **While it shows, the text rows end above it.**
  - POSIT's row limit is (CRTCNT + CNSDFG) mod 256: CRTCNT − 1 with CNSDFG's usual $FF
    ([CLS](../bios/CLS.md) R-P-CLAMP).
  - DSPFNK with the cursor on the key line's row first scrolls the text rows up, so the cursor stays
    visible ([DSPFNK](../bios/DSPFNK.md) R-K-SCROLL).
- **What the key line shows:** the FIRST five strings of FNKSTR (keys 1–5).
  - Slot = (width + 1) ÷ 5 cells, starting at the margin (columns − width + 1) ÷ 2, each label cut
    to slot − 1 cells.
  - Only the width's span is written.

  ([INITXT](../bios/INITXT.md) R-I-KEYPLACE, [DSPFNK](../bios/DSPFNK.md) R-K-DSP / R-K-SEVERAL.)
  zerobas writes the whole row, margins included (D-INITEDGES).
- **The graphic prefix is one rule in every call that meets it:** $01 then a byte from $40 to $5F
  means the graphic character byte − $40 ([CHPUT](../bios/CHPUT.md) R-PFX-GRAPH,
  [CNVCHR](../bios/CNVCHR.md) R-V-CONV, [DSPFNK](../bios/DSPFNK.md) R-K-LABELS / R-K-LABELS2).
- **LINTTB** (non-zero = a line ends on this row):
  - INITXT / INIT32 and CLS set it to 24, 23, …, 1 ([INITXT](../bios/INITXT.md) R-I-LT,
    [CLS](../bios/CLS.md) R-C-HOME);
  - ERAFNK, and DSPFNK's scroll, write 175 into the row they free ([DSPFNK](../bios/DSPFNK.md)
    R-K-ERALT / R-K-SCROLL).

- **Reading a line back:** PINLIN takes the whole screen line from column 1; INLIN, and QINLIN after
  its "? ", take it from the column where input began ([PINLIN](../bios/PINLIN.md) R-L-PIN /
  R-L-INLIN / R-L-QIN). Step 3 of "What RETURN does" above is INLIN's rule.
- **Keys come from the key buffer.** CHGET takes one code, and waits when the buffer is empty;
  CHSNS only looks. Both return with interrupts enabled ([CHGET](../bios/CHGET.md) R-G-* / R-S-*).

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
differs (below). Run on the VG-8020 and on zerobas on 2026-10-09; both print
exactly this
([`kwdoc_screen-editor.out`](../../evidence/kwdoc_screen-editor.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

The editing keys cannot be typed by that checker; the gates below cover them.

## Differences from the reference

- **The prompt reads `ZB`, not `Ok`.** Joost kept it on 2026-09-01 as the sign
  that this is not the reference machine, and on 2026-09-24 gave it the
  reference's layout: *"the ZB prompt stays, but it should have the crlf like
  the OK prompt of the reference."* So it sits alone on its row, like `Ok`, and
  appears in the same places (after a command or an error, not after a stored
  line). The one place an editing key notices: CTRL+B from the start of a line
  lands on `ZB` where the reference lands on `Ok`.
- **Not measured on the reference:** CTRL with the keys outside the main block
  (keypad, cursor and special keys); CTRL+F from one row of a wrapped line to
  the next (the reading was not valid on either machine); how many rows the
  longest logical line can take.

## What we found, and how

- **The CTRL editing keys measured against the reference** (2026-11-22, D-EDITKEYS;
  the C-BIOS 0.32 port's measurements). CTRL+U, CTRL+E, CTRL+N, CTRL+F and CTRL+B
  already moved and cleared as the VG-8020's do; the one difference was the value
  the line table gets for the rows CTRL+U and CTRL+E clear. Measured through
  [PINLIN](../bios/PINLIN.md) (section 6).

- **Insert mode kept on through SELECT and CTRL+G, and a pushed line misplaced the
  rows below it** (fixed 2026-11-21, D-EDITINS; the C-BIOS 0.32 port's
  measurements). On the VG-8020 every control key but ESC, BS and DEL ends insert
  mode; ours dropped the ones it had no use for and stayed in it. A full line that
  grows a row moved the line table entries below it twice, and the bottom row's
  entries after a scroll held values the reference never writes. Measured through
  [PINLIN](../bios/PINLIN.md) (section 5).

- **BS did nothing at column 1** (fixed 2026-11-21, D-EDITDELBS; found by the
  C-BIOS 0.32 port's measurements). On the VG-8020, BS at column 1 of a line's
  first row stays there and still deletes (`XYZ` with the cursor on the `X`
  gives `YZ`), and on a row that continues the one above it goes to that row's
  last column and deletes there. Ours ignored the key at column 1. Measured
  through the BIOS line reads ([PINLIN](../bios/PINLIN.md), rules R-L-BS1 and
  R-L-BSUP), which share this editor with the prompt.

- **BASIC and the BIOS each had an editor** (until 2026-12-25). BASIC's was the older one; C-BIOS has had a complete
  one since 0.36. With BASIC calling the BIOS's, as the references do, 1.1 KB went, and the two differences that came
  up were in the BIOS's: it took 255 characters where both references stop at 254, and Enter left BASIC's print column
  (`TTYPOS`) as it was instead of 0.

- **zerobas used to have a line buffer, not a screen editor.** RETURN gave the
  characters typed since the prompt; the cursor keys were thrown away, so a
  typo fixed with ← came out wrong (`A=1`, ←, `2` gave `A=12` instead of `A=2`).
  The screen editor shipped on 2026-09-11 (D-SCREDIT), after its shape was
  scouted (D-EDITSCOUT, 2026-08-26) and its boundary rule measured (D-EDITLINE,
  2026-09-07).
- **Where a line starts cannot be seen on the screen.** Two screens that look
  identical — a full row of `'` written by a wrapping `PRINT`, and the same row
  written by `VPOKE` — give opposite answers on both references when the row
  below is re-entered: the first row is part of the line (and its `'` turns the
  rest into a remark), the second is not. That is `LINTTB`, and C-BIOS already
  kept it, so the "bookkeeping cost" first feared turned out to be zero.
- **C-BIOS's scroll lost a mark**, and a wrap on the bottom row could be
  re-entered as two separate lines; older rows could also inherit a stale
  "continues" mark. Both were one defect in the scroll and were fixed in the
  C-BIOS patch set on 2026-10-06 (D-LINTTBWRAP, D-LINTTBSTALE).
- **INS did nothing and DEL deleted the wrong character** — half of it in
  C-BIOS's key table, which gave INS and DEL no code at all. Insert mode, DEL
  and BS that pull the line together, the insert-mode cursor and the
  bottom-row case landed on 2026-09-26 (D-INSMODE, D-INSBOTTOM), together with
  the block cursor (D-CURSORBLOCK) and a HOME key that no longer cleared the
  screen (D-HOMEKEY).
- **CTRL+letter typed the lowercase letter** (CTRL+E put an `e` in the line), so
  no CTRL editing key could ever reach the editor. Fixed in the key decoding,
  then the five CTRL keys and TAB were measured and built on 2026-10-05
  (D-CTRLKEYS, D-EDCTRL). CTRL+C aborting a line was added earlier, on
  2026-09-07 (D-CTRLC).
- **Two predictions missed the good way** on 2026-10-06: SHIFT+F1 to F5 were
  expected to fail and already worked (D-EDFKEY), and cursor keys inside a
  long `INPUT` answer were expected to diverge and agreed (D-EDINPUTCSR).
- **The cursor followed the wrong table after a `POKE`** (2026-11-04, D-CURGEO).
  With `TXTNAM` `POKE`d to `&H1000` in `SCREEN 0` (or `T32NAM` to `&H1400` in
  `SCREEN 1`) and no `SCREEN` statement, the VG-8020 and the CF-3300 both keep
  drawing the cursor, and `PRINT`, in the table on the screen (the one `NAMBAS`
  names); the `POKE`d table stays clean. zerobas drew the cursor in the
  `POKE`d table instead, so no cursor showed and a stray character 255 landed
  in memory nobody displays. The cursor now takes its cell from the same
  arithmetic every line-editor read uses, which also saved 33 bytes.

## How zerobas does it

BASIC has no editor of its own: it calls the BIOS's three line reads, as both references do
([`linein_probe.out`](../../evidence/linein_probe.out)).

| who reads | the BIOS call | the line starts at |
|---|---|---|
| the prompt | `PINLIN` (`$00AE`) | column 1 |
| `AUTO` | `PINLIN`, which goes on as `INLIN` while `AUTFLG` is set | column 1, so the number is part of the line |
| `INPUT` | `QINLIN` (`$00B4`), which prints the `? ` | the column after it |
| `LINE INPUT` | `INLIN` (`$00B1`) | the cursor's column |

The hooks `H.PINL`, `H.QINL` and `H.INLI` are called on the way, and the line comes back at `BUF` (`$F55E`), with the
carry flag set when CTRL+C or CTRL+STOP ended it. The prompt is [basic/repl.asm](../../basic/repl.asm); `INPUT` and
`LINE INPUT` are [basic/input.asm](../../basic/input.asm). `INPUT` calls `TOTEXT` first, so its text and the answer are
on a text screen; `LINE INPUT` does not, and in `SCREEN 2` it reads an empty line, on the VG-8020 too.

The editor is C-BIOS's [inlin.asm](../../cbios/src/inlin.asm). It waits for keys in `CHGET` with interrupts on, so `PLAY`
and the `ON … GOSUB` traps keep running while you type. The work-area cells are the published ones: `CSRY`/`CSRX`
(`$F3DC`/`$F3DD`), `LINLEN` (`$F3B0`), `CRTCNT` (`$F3B1`), `FSTPOS` (`$FBCA`), `LINTTB` (`$FBB2`), `INSFLG` (`$FCA8`) and
`SCRMOD` (`$FCAF`).

The design notes are in [spec-basic-screditor.md](../spec-basic-screditor.md); where they disagree with this page, this
page is current.

## Related pages

- [`program-text.md`](program-text.md) — what happens to a numbered line after
  RETURN.
- [`INPUT`](../keywords/INPUT.md), [`AUTO`](../keywords/AUTO.md),
  [`KEY`](../keywords/KEY.md), [`WIDTH`](../keywords/WIDTH.md),
  [`CLS`](../keywords/CLS.md), [`LOCATE`](../keywords/LOCATE.md),
  [`CSRLIN`](../keywords/CSRLIN.md), [`LIST`](../keywords/LIST.md);
  [`screen-modes.md`](screen-modes.md), [`interrupts-and-traps.md`](interrupts-and-traps.md).

## Tests that cover it

- `make screditor-acceptance` — re-entry of a wrapped and of a `VPOKE`d row,
  a typo fixed with ←, the cursor after a re-entered line, the bottom-row
  wrap and the stale mark, `INPUT` answers that wrap or are edited with ↑,
  the return from `SCREEN 2`, TAB, CTRL+E / U / B / F, and F1 / SHIFT+F1; each
  row on the VG-8020, the CF-3300 and zerobas.
- `make ctrlkeys-acceptance` — the code every CTRL key gives, against the
  VG-8020.
- `make linemax-acceptance` — the 254-character limit; graphic characters in a line; what becomes of them in a program line.
- `make keyshift-acceptance` — the function-key line while SHIFT is held.
- `make curgeo-acceptance` — which name table the cursor (and `PRINT`) uses
  after a `POKE`d `TXTNAM` / `T32NAM`, in `SCREEN 0` and `SCREEN 1`, on the
  VG-8020, the CF-3300 and both zerobas builds.
- Insert mode, DEL, BS, HOME and the cursor have no `make` target; the probes
  that measured them are [`insmode_probe.py`](../../evidence/insmode_probe.py),
  [`insbottom_probe.py`](../../evidence/insbottom_probe.py),
  [`homekey_probe.py`](../../evidence/homekey_probe.py) and
  [`cursorblock_probe.py`](../../evidence/cursorblock_probe.py).
