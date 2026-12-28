<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `STICK` — the direction of the cursor keys or a joystick

> **Compared with the real machines:** no difference known.

## Summary

`STICK(n)` returns the direction being pushed, as a number from 0 to 8: 0 when nothing is pushed, then 1 to 8 clockwise
starting from up. `STICK(0)` reads the cursor keys, `STICK(1)` and `STICK(2)` the joysticks in ports 1 and 2. Its
companion for the fire buttons is [`STRIG`](STRIG.md).

## Syntax

```
STICK(<numeric expression>)
```

One argument, 0 to 2.

## Details

- **The directions**: 1 up, 2 up-right, 3 right, 4 down-right, 5 down,
  6 down-left, 7 left, 8 up-left; 0 centred.
- **On the cursor keys** up and down held together cancel to 0.
- **A joystick** does not move `STICK(0)`.
- **Nothing pushed, or nothing plugged in, reads 0**, for all three.
- **The argument is truncated toward zero**, then checked: `STICK(-0.6)` and
  `STICK(2.6)` are legal.

| you write | you get |
|---|---|
| `STICK(0)`, `STICK(1)`, `STICK(2)` with nothing pushed | 0 |
| `STICK(3)`, `STICK(-1)` | error 5, `Illegal function call` |
| `STICK(40000)` | error 6, `Overflow` |
| `STICK("X")` | error 13, `Type mismatch` |
| `STICK`, `STICK()`, `STICK(0,1)`, `STICK(0)` as a statement | error 2, `Syntax error` |

## Example

```
10 ON ERROR GOTO 60
20 PRINT STICK(0);STICK(1);STICK(2)
30 PRINT STICK(-0.6)
40 PRINT STICK(3)
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
 0  0  0
 0
Error 5
```

Nothing is pressed and no joystick is plugged in, so every direction is 0. A
program would normally read `STICK` in a loop, for example
`10 S=STICK(0):IF S=0 THEN 10`.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_stick.out)).

## Differences from the reference

None known.

## In zerobas

`fn_stick` in [basic/expr.asm](../../basic/expr.asm) checks the argument
and calls the BIOS routine `GTSTCK`, with interrupts briefly
off, because the interrupt routine also reads the joystick port. Design notes:
[spec-basic-input-devices.md](../spec-basic-input-devices.md).

The tests are `make input-devices-acceptance kwsweep`.
