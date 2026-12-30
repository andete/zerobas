<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no answers=JOOST|ABC|42|3,4|5,9|A,B -->

# `INPUT` — read a typed line into variables

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference). The list
> of errors on this page may not be complete.

## Summary

`INPUT` prints a prompt, waits for the user to type a line and press Enter, and puts what was typed into one or more
variables. `LINE INPUT` takes the whole line, commas and all, into one string. `INPUT$(n)` reads exactly `n` keys. This
page covers the keyboard forms; reading from a file, `INPUT #`, is part of file handling (see [`OPEN`](OPEN.md)).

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
  works as at the prompt.
- **RETURN alone** ends the statement, and the variables that are left keep their values.
- **Ctrl-STOP** stops the program with `Break in <line>`; `CONT` asks the question again. With a `STOP` trap set
  ([`ON STOP GOSUB`](../concepts/interrupts-and-traps.md)) it doesn't stop: the answer counts as empty, so the variables keep their values, and the handler runs. ([results](../../evidence/brkcont_probe.out))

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
  and a count outside the integer range is `Overflow` (6).
- **Ctrl-STOP** stops the program, and `CONT` then answers `Can't CONTINUE`. With a `STOP` trap it is a key as any other, `CHR$(3)`, as CTRL+C always
  is, and the handler runs after the statement.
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

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_input.out)).

## Differences from the reference

None known in what is read from a file: 141 files with blanks, line ends, commas and quotes in every place give the same items as on the CF-3300 and
the NMS 8250 ([measured](../../evidence/inplf_probe.out)).

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## In zerobas

- `inp_console` and `lin_console` in [basic/input.asm](../../basic/input.asm): the prompt, the question,
  `?Redo from start` / `?Extra ignored`, and `LINE INPUT`.
- `rdi_start` in [basic/read.asm](../../basic/read.asm) is the loop over the variables, shared with [`READ`](READ.md);
  `data_item` in [basic/data.asm](../../basic/data.asm) finds the next item in the typed line.
- The BIOS reads the line: `QINLIN` for `INPUT`, which prints the `? `, and `INLIN` for `LINE INPUT`
  ([evidence/linein_probe.out](../../evidence/linein_probe.out)).
- `ex_input` / `ex_line` in [basic/files.asm](../../basic/files.asm) pick the
  keyboard or the file form; `file_item` in [basic/fileitem.asm](../../basic/fileitem.asm) reads one number, string or
  line from any device into the line buffer.
- From a disk file, each byte comes from the disk ROM through the hook `H.INDS` (`$FE8A`).

The tests are `make prstrfn-acceptance inpredo-acceptance inputcont-acceptance casrbrk-acceptance input-acceptance inputary-acceptance inputdn-acceptance iscntc-acceptance wszero-acceptance screditor-acceptance kwsweep`.
