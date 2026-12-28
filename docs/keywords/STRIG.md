<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `STRIG` — is the space bar or a fire button pressed?

> **Compared with the real machines:** no difference known.

## Summary

`STRIG(n)` returns −1 while a trigger is held down and 0 when it is not. `STRIG(0)` is the space bar; `STRIG(1)` to
`STRIG(4)` are the fire buttons of the two joystick ports. It is the companion of [`STICK`](STICK.md), which reads the
direction.

## Syntax

```
STRIG(<numeric expression>)              (a function)
STRIG(<numeric expression>) ON|OFF|STOP  (a statement, for ON STRIG GOSUB)
```

## Details

- **The triggers**: 0 the space bar; 1 button A of port 1, 2 button A of
  port 2; 3 button B of port 1, 4 button B of port 2.
- **The answer is −1 or 0**, BASIC's own true and false, so
  `IF STRIG(0) THEN …` works directly.
- **The argument picks the button, not just the port**: with button B of
  port 1 held, `STRIG(3)` is −1 and `STRIG(1)` stays 0.
- **Nothing pressed, or nothing plugged in, reads 0**, for all five.
- **The argument is truncated toward zero**, then checked: `STRIG(4.9)` is
  `STRIG(4)`, not an error.
- **As a statement**, `STRIG(n) ON`, `OFF` and `STOP` switch the trap that
  `ON STRIG GOSUB` installs, so a press can jump to a subroutine while the
  program runs. A bare `STRIG(0)` as a statement is `Syntax error` and
  `STRIG(5) ON` is `Illegal function call`. The `(` must stand right behind the
  word here: `STRIG (1) ON` is a `Syntax error`. The function takes a blank there. See [Interrupts and traps](../concepts/interrupts-and-traps.md).

| you write | you get |
|---|---|
| `STRIG(0)` … `STRIG(4)` with nothing pressed | 0 |
| `STRIG(0)` with the space bar held | −1 |
| `STRIG(5)`, `STRIG(-1)` | error 5, `Illegal function call` |
| `STRIG("A")` | error 13, `Type mismatch` |
| `STRIG` (no parentheses), `STRIG(1,1)` | error 2, `Syntax error` |

## Example

```
10 ON ERROR GOTO 70
20 FOR I=0 TO 4:PRINT STRIG(I);:NEXT
30 PRINT
40 PRINT STRIG(4.9)
50 PRINT STRIG(5)
60 END
70 PRINT "Error";ERR:RESUME NEXT
RUN
 0  0  0  0  0
 0
Error 5
```

Nothing is pressed and no joystick is plugged in, so every trigger reads 0.
A program would normally wait for a press with
`10 IF STRIG(0)=0 THEN 10`.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_strig.out)).

## Differences from the reference

None known.

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements

## In zerobas

- The function: `fn_strig` in [basic/expr.asm](../../basic/expr.asm)
  checks the argument and calls the BIOS routine `GTTRIG`.
- The statement: `ex_strig_stmt` in [basic/files.asm](../../basic/files.asm),
  the trap is polled from the timer interrupt in
  [basic/traps.asm](../../basic/traps.asm).

The tests are `make input-devices-acceptance strig-trap-acceptance kwsweep`.
