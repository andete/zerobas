<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no answers=JOOST|ABC|42|3,4|5,9|A,B -->

# `INPUT` — read a typed line into variables

> **Status (2026-12-03):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error not yet proven. One
> recorded difference: a disk file that ends in blanks (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`INPUT` prints a prompt, waits for the user to type a line and press Enter,
and puts what was typed into one or more variables. `LINE INPUT` takes the
whole line, commas and all, into one string. `INPUT$(n)` reads exactly `n`
keys. This page covers the keyboard forms; reading
from a file, `INPUT #`, is part of file handling (see [`OPEN`](OPEN.md)).
zerobas behaves like the Philips VG-8020 in every case we have measured,
except one edge with quotes.

## Syntax

```
INPUT ["<prompt>";] <variable>[,<variable>...]
LINE INPUT ["<prompt>";] <string variable>
INPUT$(<count>)
```

A variable may be an array element: `INPUT A(3)`.

## Details

### `INPUT`

- **The prompt is `? `.** With a prompt string and `;`, the string is printed
  first: `INPUT "Name";N$` shows `Name? `. A `,` in place of the `;` is
  `Syntax error`, for `INPUT` and `LINE INPUT` alike, and nothing is printed
  before the error.
- **One typed line feeds the whole list**, split at commas: `INPUT X,Y`
  answered `3,4` gives `X=3`, `Y=4`.
- **Numbers are read the way `VAL` reads them**: `1.5`, `40000`, `1E3`,
  `-.025`, `&H10` (16) and `1D2` (100) all work. Blanks inside a number are
  ignored (`1 2` is 12). Only blanks may follow the number; `1-2` or `ABC` gets
  `?Redo from start`, and the whole statement starts again: its prompt is
  shown again (`Name? `, or `? ` when it has none) and every variable is read
  again. An empty field is 0.
- **Too few values**: when the line ends before the list does, the next value
  is asked for with `?? ` on a line of its own, once for each one missing:
  `INPUT X,Y,Z` answered `1`, `2`, `3` on three lines gives 1, 2 and 3. A bad
  value on a `??` line is `?Redo from start` for the whole statement.
- **Too many values**: the extra ones are dropped with `?Extra ignored`, and
  the program carries on with what fitted.
- **Strings**: leading blanks are dropped, blanks inside and at the end are
  kept up to the next comma. A field in quotes is taken exactly as written,
  commas and blanks included: `"A,B"` gives `A,B`.
- **Editing the answer** with the cursor keys, even across two screen rows,
  gives the same result as on the reference.

### `LINE INPUT`

- **The whole line goes into one string**, with its commas and its leading
  blanks: typed ` A,B C`, the variable holds ` A,B C`.
- **No `? ` is printed** — the example shows it.
- **The variable must be a string**: `LINE INPUT A` is `Type mismatch`
  (error 13).

### `INPUT$(n)`

- **Reads exactly `n` keys** and returns them as a string. The keys are not
  shown on the screen.
- `n` is 1 to 255. `INPUT$(0)`, `INPUT$(256)` and `INPUT$(-1)` are
  `Illegal function call` (error 5), a string count is `Type mismatch` (13)
  and a count outside the integer range is `Overflow` (6). These were measured
  on the CF-3300, and `INPUT$(0)` and the string count on the VG-8020 too.
- `INPUT$(n,#f)` (the `#` is optional) reads from an open file instead.

## Example

```
10 INPUT "Name";N$
20 INPUT A
30 INPUT X,Y
40 INPUT B
50 LINE INPUT L$
60 PRINT N$;A;X+Y;B;L$
RUN
Name? JOOST
? ABC
?Redo from start
? 42
? 3,4
? 5,9
?Extra ignored
A,B
JOOST 42  7  5 A,B
```

The replies typed were `JOOST`, `ABC`, `42`, `3,4`, `5,9` and `A,B`, each
followed by Enter. `ABC` is not a number, so line 20 asks again; `5,9` is one
value too many for line 40.

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_input.out`](../../evidence/kwdoc_input.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

**Blanks and then the end of a file.** When all that is left of a disk file is
blanks, `INPUT #` into a number is `Input past end` on the CF-3300; zerobas
reads 0 and no error. Blanks with a line end after them read 0 on both
([readings](../../evidence/AE_disknum.out), row `bl_sp`; D-FOREIGNCHAN).

**Every error** is not yet proven: the full set of errors `INPUT` can raise
has not been listed and compared yet. **RAM usage** is not proven either: the
RAM comparison has rows only for the file form `INPUT #`, none yet for the
keyboard form.

## What we found, and how

- **A long item in a file lost its tail, and an empty answer set the variables** (fixed 2026-12-25). An item or a line of a
  file holds at most 255 characters, and what is behind them is the next item; zerobas threw the rest away. RETURN alone, or
  blanks, ends a typed `INPUT` at once and the variables that are left keep their values; zerobas made them 0 or empty. A
  number out of range (`1E99`) is `Overflow`, a lone `&` a `Syntax error`; zerobas asked again. A wrong subscript is an
  error before the `?? ` question, and `3,` has two items, the second one empty. READ and INPUT now go through one loop, as
  the reference's work area shows for its own: the typed line stands in the line buffer behind a comma, and an item of a file
  is put there too ([answers](../../evidence/inputtyped_probe.out), [the buffer](../../evidence/inputbuf_probe.out)).
- **`INPUT #9` without a variable complained about the channel** (fixed
  2026-12-24). The comma is wanted before the channel is looked at: it is
  `Syntax error` (2), also for a channel that is not open or does not exist
  ([measured](../../evidence/before_error_files.out)).
- **A line feed on its own in a data file was read differently** (fixed
  2026-11-06, D-INPLF; found by the program ladder). MSX writes a carriage
  return and a line feed at each line's end, and both machines read that
  pair the same way. A line feed WITHOUT the carriage return is rare, but the
  CF-3300 has rules for it: inside a number read by `INPUT #` it is skipped
  (`5`, line feed, `6` reads 56; zerobas read 5), and `LINE INPUT #` keeps it
  as a character of the line (zerobas dropped it). Both now match on disk
  ([readings](../../evidence/inplf_grid2.out)). The last case, a line feed
  met before `INPUT #` reaches its next item (left, for example, when `INPUT$`
  took the carriage return in front of it): the CF-3300 skips it, but after
  it a blank or a comma ends an EMPTY item (a number reads 0), while a digit
  is read as usual -- line feed, `12` reads 12; line feed, ` 12` reads 0. A
  first fix (2026-11-08) made every such line feed an empty item, which agreed
  only when a blank followed it; the rule above is the one that fits all the
  readings, and zerobas follows it since 2026-11-28
  ([readings](../../evidence/AE_bfiles_inlf.out)).
- **`LINE INPUT #` from tape dropped a line feed on its own, and a zero byte
  counted as a character** (fixed 2026-12-24). The VG-8020, the CF-3300 and the
  NMS 8250 keep the line feed and drop the zero, from tape and from disk alike
  ([readings](../../evidence/tapecells_probe.out)).

- **A number read from tape ran on past a blank** (fixed 2026-12-03,
  D-FOREIGNCHAN; found by comparing the tape with the disk). On the VG-8020 a
  number read by `INPUT #` from tape ends at a blank, as it does from a disk
  file: ` 1  2 ` reads 1 and leaves `2 ` for the next read. zerobas read it as
  12. MS-BASIC has one reader for every device; zerobas had two, and now has
  one: the disk file's rules serve the tape too
  ([readings](../../evidence/AE_casnum_fix.out), before:
  [AE_casnum.out](../../evidence/AE_casnum.out)).

- **Ctrl-STOP while `INPUT` waited did nothing** (fixed 2026-11-06,
  D-STOPINPUT; found by a typed session). On the VG-8020 Ctrl-STOP or Ctrl-C
  at an `INPUT` question stops the program with `Break in <line>`, and `CONT`
  asks the question again. zerobas lost the Ctrl-STOP press, so the next
  thing typed became the answer, and took Ctrl-C as an empty answer
  (`?Redo from start`). The same sessions found that Ctrl-STOP at the `Ok`
  prompt abandons a half-typed line without printing `Ok`
  ([session](../../probes/sessions/S9_breaks.ses)).

- **Text typed after a closing quote was accepted** (fixed 2026-11-05,
  D-INPQUOTE2). At an `INPUT A$`, blanks or a comma may follow a closing
  quote on the VG-8020 (`"AB"  ` and `"AB" ,CD` read `AB`); anything else --
  `"AB"CD`, `"AB" CD`, `"AB""` -- is `?Redo from start`, and the question is
  asked again. zerobas took `AB` and dropped the rest
  ([`inpquote_console.out`](../../evidence/inpquote_console.out),
  [`inpredo_gate.out`](../../evidence/inpredo_gate.out); each redo row is
  read by typing a second answer, so a machine that hung could not pass).

- **`INPUT #` dropped what followed a closing quote** (fixed 2026-11-05,
  D-INPQUOTE2). On the CF-3300, after a quoted field such as `"AB"CD`, `CD`
  is left for the next read; only a comma, or a line end, right after the
  quote (blanks aside) goes with the field. A quote that is never closed reads
  to the end of the file, line ends included. zerobas threw away the rest of
  the field, and read an unclosed quote only to the line end. A disk file's
  field was then read inside the disk ROM, which can look at the next byte
  without taking it ([`inpquote2_after.out`](../../evidence/inpquote2_after.out),
  [`inpquote2_gate.out`](../../evidence/inpquote2_gate.out)). A cassette file
  followed on 2026-11-07: the VG-8020's tape keeps the same rules
  ([readings](../../evidence/AE_ni3_casquote-acceptance.out)), and since
  2026-12-03 one reader in the BASIC ROM serves both.

- **`PRINT INPUT$(1)` was a `Type mismatch`** (fixed 2026-10-30, D-PRSTRFN).
  `A$=INPUT$(1)` worked, but `PRINT` sorted its items with its own list of
  which ones are strings, and `INPUT$` was missing from it. The list is gone:
  `PRINT` now asks the string reader about every item, the same one `A$=`
  uses. Found by rereading the code, then measured on the VG-8020.
- **Too few values started the statement over, and a redo lost the prompt**
  (fixed 2026-10-30, D-INPUTCONT). Answering `JONES` to
  `INPUT "NAME, AGE";N$,G` was `?Redo from start` here, and every later answer
  then landed in the wrong question; the VG-8020 asks `?? ` for the age. And
  after a `?Redo` zerobas showed a bare `? ` where the reference shows the
  prompt again. Found by a survey program written for the program ladder,
  which types the answers people type
  ([measured](../../evidence/inputcont_measure.out)).
- **A `,` after the prompt was accepted** (fixed 2026-10-30, D-INPUTCOMMA);
  both references say `Syntax error`
  ([measured](../../evidence/inputcomma_measure.out)).
- **An `INPUT$` inside another's channel number broke the outer one** (fixed
  2026-10-16, D-WSZERO S14g-c). `A$=INPUT$(3,#VAL(INPUT$(1)))` with `1` typed
  and a file open as #1: the VG-8020 reads 3 bytes from the file; zerobas
  raised `Illegal function call`. Every `INPUT$` kept its count in one shared
  RAM byte, and the inner one left it at 0. Each `INPUT$` now keeps its own
  count on the stack, which is also what took that byte out of the memory a
  program owns (`ovinpd` in
  [`wszero_s14gc_rows.out`](../../evidence/wszero_s14gc_rows.out)).
- **`INPUT$` with no room for its result took the keys anyway** (fixed
  2026-10-16, D-WSZERO S14d). `CLEAR 10:A$=INPUT$(30)` with 30 keys typed:
  the VG-8020 raises `Out of string space` before taking a key, so all 30
  (and the Enter) are still waiting afterwards; zerobas read the 30 keys
  first and failed at the assignment. `INPUT$` now puts its result in string
  space before it reads, as `INKEY$` already did — which also stops it using
  the line buffer that `FOR`, `PRINT USING` and `DRAW` now keep their working
  state in ([`inpoom_probe.out`](../../evidence/inpoom_probe.out)).
- **`INPUT #` / `LINE INPUT #` from a tape channel broken with Ctrl-STOP said
  `Input past end`** (fixed 2026-10-11, D-CASRBRK). The VG-8020 raises
  `Device I/O error` (19) in the line; zerobas took the cut read for the end
  of the file.
- **Numbers were 16-bit integers only** (fixed 2026-09-29, D-INPNUM). `1.5`
  was `?Redo from start`, and `40000` was silently stored as −25536 — a wrong
  answer with no error. `INPUT` now uses `VAL`'s number reader, with the
  edge rules measured on the reference first
  ([`inpnum_run2.out`](../../evidence/inpnum_run2.out)).
- **Leading blanks of a string were kept**, and **a quoted field was split at
  its comma** (fixed 2026-09-29, D-INPSTR, and 2026-09-30, D-INPQUOTE). Both
  were measured on file and keyboard input alike, which share one field
  reader.
- **An array element could not be a target** (fixed 2026-08-08, D-ARYLV).
  `INPUT A(1)` was a `Syntax error`; both references accept any variable
  `LET` accepts ([inputary-msx1-characterization.md](../inputary-msx1-characterization.md)).
- **The messages were in lower case** (`?redo from start`) until 2026-08-02
  (D-MSGEXACT), when every message zerobas prints was made the reference's
  exact text.
- **`INPUT$(n)` from the keyboard did not exist** (added 2026-09-16,
  D-INPDCON); only the file form worked. `INPUT$(0)` and `INPUT$(256)`
  returned `""` until 2026-10-07 (D-INPUTDN).
- **The tests had a blind spot.** Until 2026-09-14 (D-KWRESPOND) the keyword
  sweep's two `INPUT` rows both drove the file form, so the keyboard
  statement had no row at all. Rows that type a reply were added then.

## Where it lives

- `inp_console` and `lin_console` in [basic/input.asm](../../basic/input.asm): the prompt, the question,
  `?Redo from start` / `?Extra ignored`, and `LINE INPUT`.
- `rdi_start` in [basic/read.asm](../../basic/read.asm) is the loop over the variables, shared with [`READ`](READ.md);
  `data_item` in [basic/data.asm](../../basic/data.asm) finds the next item in the typed line.
- The BIOS reads the line: `QINLIN` for `INPUT`, which prints the `? `, and `INLIN` for `LINE INPUT`, as the references do
  ([evidence/linein_probe.out](../../evidence/linein_probe.out)).
- `ex_input` / `ex_line` in [basic/files.asm](../../basic/files.asm) pick the
  keyboard or the file form; `file_item` in [basic/fileitem.asm](../../basic/fileitem.asm) reads one number, string or
  line from any device into the line buffer.
- `str_inputd` in [basic/strvar.asm](../../basic/strvar.asm) is `INPUT$`.
- From a disk file, each byte comes from the disk ROM through the hook `H.INDS` (`$FE8A`).
- Design notes: [spec-basic-input.md](../spec-basic-input.md) (2026-07-11;
  its "integer fields" and "lower-case messages" no longer hold — this page is
  current).

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## Tests that cover it

- `make prstrfn-acceptance` — `INPUT$(n)` as a bare `PRINT` item, alone, after
  a string, joined with `+` and compared (D-PRSTRFN).
- `make inpredo-acceptance` — what may follow a closing quote typed at the
  console.
- `make inputcont-acceptance` — `?? ` for missing values, the prompt after a
  `?Redo`, and a `,` after the prompt (D-INPUTCONT, D-INPUTCOMMA).
- `make casrbrk-acceptance` — `LINE INPUT #` from tape broken with Ctrl-STOP.
- `make input-acceptance` — numbers, strings, several variables, `LINE INPUT`,
  the prompt, `?Redo from start` and `?Extra ignored`, typed into both
  machines.
- `make inputary-acceptance` — array elements as targets.
- `make inputdn-acceptance` — `INPUT$`'s count rules.
- `make wszero-acceptance` — its `ovinpd` row: an `INPUT$` inside another
  `INPUT$`'s channel number, over a program that fills the work area.
- `make screditor-acceptance` — editing an answer with the cursor keys.
- `make kwsweep` — rows that type replies for each form, and `?Redo from
  start` as the common error.
