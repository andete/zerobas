<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `CLS` — clear the screen

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`CLS` erases the text screen and puts the cursor in the top-left corner, row 0, column 0. The function-key line at the
bottom of the screen, when it is shown, stays where it is.

## Syntax

```
CLS
```

No arguments. Anything after `CLS` other than the end of the statement (`:`
or the end of the line) is a `Syntax error`.

## Details

- **The cursor goes home.** After `CLS`, [`CSRLIN`](CSRLIN.md) is 0 and
  [`POS(0)`](POS.md) is 0.
- **The function-key line survives.** With the key line on (the power-on
  state, or after `KEY ON`), `color auto goto list run` stays on the bottom row. After `KEY OFF` that row stays blank. See [`KEY`](KEY.md).
- **The rest of the line runs**: `CLS:PRINT "X"` prints `X` on row 0.

- **Its only error is junk after it**, `Syntax error` (error 2), and it comes
  before the screen is touched: `CLS 1` and `CLS=1` leave the screen as it was.

## Example

`CLS` wipes everything on the screen, including the program listing and the
`RUN` line, so what is left after the run is only what the program prints
afterwards:

```
10 PRINT "This text is wiped"
20 CLS
30 R=CSRLIN:C=POS(0)
40 PRINT "Cursor at";R;C
RUN
Cursor at 0  0
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_cls.out)).

## Differences from the reference

None known.

## On MSX2 and up

`CLS` clears the screen that is being drawn to: in `SCREEN 5` to `8` that is
the active page of `SET PAGE`, not the one shown. It fills with the background
colour of the last `COLOR`, and in `SCREEN 4` the sprites go too ([measured](../../evidence/keystmt2_probe.out)).

## Related concepts

- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines

## In zerobas

`ex_cls` in [basic/screen.asm](../../basic/screen.asm) calls the BIOS screen
clear, which also draws the function-key line again when it is on.

The tests are `make kwsweep keystmt2-acceptance kwram`.
