<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `CSRLIN` — the row the cursor is on

> **Compared with the real machines:** no difference known.

## Summary

`CSRLIN` is the text cursor's row, counted from 0 at the top of the screen. It is the reading half of
[`LOCATE`](LOCATE.md)'s row; [`POS`](POS.md) gives the column.

## Syntax

```
CSRLIN
```

No argument and no parentheses: it is used like a variable.

## Details

- **0-based.** After [`CLS`](CLS.md) it is 0; after one `PRINT` it is 1; after
  `LOCATE 0,5` it is 5.
- **An ordinary number.** It can be assigned (`X=CSRLIN`) and used in
  arithmetic (`CSRLIN+10`).
- **A parenthesis after it is a separate item.** `PRINT CSRLIN(0)` prints two
  numbers, the row and then 0, because `(0)` is read as the next item of the
  `PRINT`, not as an argument.
- **The bottom row depends on the function-key line.** With the key line shown
  (the power-on state) the last text row is 22 and scrolling starts below it;
  after `KEY OFF` it is 23. See [`KEY`](KEY.md).
- **It can be negative.** The cursor's row is one byte at `&HF3DC`, counted from 1. When a program sets the screen to one row (`POKE &HF3B1,1`) and
  shows the function keys, no text row is left and `CSRLIN` is -1.
- **Its only error is something stuck to it**: `A=CSRLIN 1` is `Syntax error`
  (error 2).

## Example

The first line clears the screen so that the row numbers are known; the
listing and the `RUN` line are wiped with it.

```
10 CLS:PRINT "Top row is";CSRLIN
20 PRINT "Next is";CSRLIN
30 PRINT "Same row";:PRINT CSRLIN
40 ON ERROR GOTO 70
50 A=CSRLIN 1
60 END
70 PRINT "Error";ERR:RESUME NEXT
RUN
Top row is 0
Next is 1
Same row 2
Error 2
```

Line 30 ends its first `PRINT` with `;`, so the cursor stays on row 2 for the
second.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_csrlin.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## Related concepts

- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines

## In zerobas

`ev_f_csrlin` in [basic/expr.asm](../../basic/expr.asm). It reads the BIOS
cursor row and subtracts 1, because the BIOS counts from 1.

The tests are `make cursor-acceptance kwsweep kwram`.
