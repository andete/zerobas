<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `LOCATE` — move the text cursor

> **Compared with the real machines:** no difference known.

## Summary

`LOCATE x,y` puts the text cursor at column `x`, row `y`, so the next
`PRINT` starts there. Columns and rows count from 0. Either position can be
left out and then keeps its current value. A position past the edge of the screen
gives no error: the cursor stops at the edge. A third argument sets the cursor
switch.

## Syntax

```
LOCATE [<column>] [, [<row>] [, <cursor switch>]]
```

All three are numeric expressions. At least one must be present.

## Details

- **Column first, then row, both 0-based.** `LOCATE 5,3` puts the next
  character on row 3, column 5. Fractions are truncated: `LOCATE 5.7,3.2` is
  `LOCATE 5,3`, and `LOCATE 4.5,2.5` is `LOCATE 4,2`.
- **An omitted position keeps its value.** `LOCATE 7` moves only the column;
  `LOCATE ,4` moves only the row. `LOCATE 0` is a real column 0, not an
  omission.
- **Too large is clamped, not refused.** Any value from 0 to 255 is accepted
  and then pulled onto the screen. The column stops at the last column of the
  current [`WIDTH`](WIDTH.md): at `WIDTH 40`, `LOCATE 40` and `LOCATE 255` both
  land on column 39; at `WIDTH 32`, on column 31. The row stops at the last
  text row: **22** while the function-key line is shown, **23** after
  `KEY OFF` (see [`KEY`](KEY.md)). Both axes clamp independently:
  `LOCATE 255,255` lands on row 22, column 39.
- **The cursor switch** (third argument) accepts 0 to 255 and stores 0 for 0
  and 1 for anything else in the work-area cell `CSRSW` (`&HFCA9`), as both
  reference machines do. We have not measured what that switch does on screen while a
  program runs.
- **Nothing moves when an argument is wrong** — except for a fourth argument,
  which is found only after the first three have been applied: `LOCATE 1,1,1,1`
  moves the cursor to (1,1) and then reports `Syntax error` there.
- **An error inside an argument wins.** In `LOCATE 70000+0*(1/0),3` the
  division by zero is reported (error 11), not the overflow the value would
  otherwise cause.
- `LOCATE` works in the graphics modes too (`SCREEN 2:LOCATE 5,3` raises
  nothing). Read the position back with [`CSRLIN`](CSRLIN.md) and
  [`POS`](POS.md).

### Errors

| you write | you get |
|---|---|
| `LOCATE -1,0`, `LOCATE 256,0`, `LOCATE 0,256`, `LOCATE 5,3,256` | error 5, `Illegal function call` |
| `LOCATE 32768,0`, `LOCATE -32769,0`, `LOCATE 0,32768`, `LOCATE 5,3,32768` | error 6, `Overflow` |
| `LOCATE "5",3`, `LOCATE ,"A"`, `LOCATE 1,1,"A"` | error 13, `Type mismatch` |
| `LOCATE`, `LOCATE ,`, `LOCATE ,,`, `LOCATE 5,3,` | error 24, `Missing operand` |
| `LOCATE 1,1,1,1` | error 2, `Syntax error` (after moving the cursor) |

## Example

```
10 Y=CSRLIN:LOCATE 5,Y:PRINT "Hello"
20 LOCATE 9,Y:LOCATE ,Y+1:A=POS(0)
30 PRINT "Column kept:";A
40 LOCATE 99:A=POS(0):LOCATE 0
50 PRINT "Clamped to";A
60 ON ERROR GOTO 90
70 LOCATE 0,-1
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
     Hello
         Column kept: 9
Clamped to 39
Error 5
```

Line 20 moves the row and keeps column 9, which is where line 30 then
prints. Line 40 asks for column 99 and gets the last column, 39.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_locate.out)).

## Differences from the reference

None known. `LOCATE` also takes the same amount of memory.

## Related concepts

- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines

## In zerobas

The code is `ex_locate` in [basic/locate.asm](../../basic/locate.asm); the cursor moves with the BIOS call [`POSIT`](../bios/POSIT.md). The
measurements are in [missing-vg8020-characterization.md](../missing-vg8020-characterization.md) and [locarg-msx1-characterization.md](../locarg-msx1-characterization.md),
and `make missing-acceptance locarg-acceptance tmfp-acceptance` checks them.
