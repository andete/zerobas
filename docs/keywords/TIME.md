<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `TIME` — the frame counter, readable and settable

> **Compared with the real machines:** no difference known.

## Summary

`TIME` is a counter that goes up by one at every video frame interrupt — 50 times a second on a European machine, 60 on a Japanese one. A program reads it like a variable (`T=TIME`) and sets it with `TIME=n`.

## Syntax

```
TIME
TIME = <numeric expression>
```

Two forms: reading it anywhere a number can stand, and the assignment, which
must be a statement of its own.

## Details

- **It counts frames, not seconds**, and how fast depends on the machine's
  video interrupt, not on BASIC. It wraps from 65535 back to 0 with no error.
- **The value is 0 to 65535, never negative.** `TIME=40000:PRINT TIME` prints
  40000. It is a single-precision number, not an integer
  : `A%=TIME` is `Overflow` (error 6)
  once the counter is above 32767.
- **The counter is the published `JIFFY` cell** (`&HFC9E`, two bytes), so
  `PEEK` and `POKE` see and change the same value.
- **Assigning truncates toward zero** after wrapping values of 32768 and up by
  −65536: `TIME=1.6` stores 1, `TIME=-1` stores 65535. Outside −32768 to 65535
  is `Overflow` (error 6).
- **It stops when the frame interrupt is switched off** (bit 5 of video register 1, `VDP(1)`).
- **Errors:**

| you write | you get |
|---|---|
| `TIME=70000`, `TIME=-32769` | error 6, `Overflow` |
| `TIME="A"`, `A$=TIME` | error 13, `Type mismatch` |
| `TIME=` | error 24, `Missing operand` |
| `LET TIME=5`, `TIME 5`, a bare `TIME` | error 2, `Syntax error` |

`TIME` can only be assigned by a statement that starts with it: `FOR TIME=…`,
`READ TIME` and `SWAP TIME,A` are `Syntax error` too. 

## Example

`TIME` keeps counting while the program runs, so the example does not print
it directly: it prints a value that cannot change within two seconds, and a
comparison.

```
10 TIME=30000
20 PRINT INT(TIME/100)
30 T=TIME:FOR I=1 TO 400:NEXT
40 PRINT TIME>T
50 ON ERROR GOTO 90
60 TIME=70000
70 A$=TIME
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 300
-1
Error 6
Error 13
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_time.out)).

## Differences from the reference

None known.

Reading or setting It takes as much memory as on the original machine.

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements

## In zerobas

The read is `ev_f_time` in [basic/expr.asm](../../basic/expr.asm), sharing its
tail with `ERL`; the assignment is `ex_time_assign` in
[basic/time.asm](../../basic/time.asm), dispatched from
[basic/interp.asm](../../basic/interp.asm) when a statement starts with `TIME`.

The tests are `make time-acceptance kwsweep kwram gcdi-acceptance`.
