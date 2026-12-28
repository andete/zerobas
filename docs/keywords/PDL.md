<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PDL` — the position of a paddle

> **Compared with the real machines:** no difference known.

## Summary

`PDL(n)` reads paddle number `n`, a turning knob plugged into a joystick port, and returns its position as a number from
0 to 255. Each port can carry six paddles, so `n` runs from 1 to 12.

## Syntax

```
PDL(<numeric expression>)
```

One argument, 1 to 12.

## Details

- **Odd numbers are port 1, even numbers port 2**: paddles 1, 3, 5, 7, 9, 11
  are the six of port 1, and 2, 4, … 12 the six of port 2.
- **No paddle reads 255.** With nothing plugged in, every `PDL(1)` to
  `PDL(12)` is 255, not 0.
- **A paddle in its centre position reads 128**.
- **0 is not a paddle number**: `PDL(0)` is `Illegal function call`.
- **The argument is truncated toward zero**, then checked: `PDL(12.6)` is
  `PDL(12)` and reads 255, while `PDL(0.6)` is `PDL(0)` and an error.
- **A string argument** is `Type mismatch` (error 13), not error 5 — even
  though it would also be out of range.

| you write | you get |
|---|---|
| `PDL(1)` … `PDL(12)`, nothing plugged in | 255 |
| `PDL(1)`, a centred paddle in port 1 | 128 |
| `PDL(0)`, `PDL(13)`, `PDL(0.6)` | error 5, `Illegal function call` |
| `PDL("A")` | error 13, `Type mismatch` |
| `PDL` (no parentheses) | error 2, `Syntax error` |

## Example

```
10 ON ERROR GOTO 60
20 PRINT PDL(1);PDL(2);PDL(12)
30 PRINT PDL(12.6)
40 PRINT PDL(0)
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
 255  255  255
 255
Error 5
```

No paddle is plugged in, so every paddle reads 255.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_pdl.out)).

## Differences from the reference

None known.

## In zerobas

- `fn_pdl` in [basic/expr.asm](../../basic/expr.asm) checks the argument
  and calls the BIOS entry `GTPDL`.
- `gtpdl` in [cbios/src/main.asm](../../cbios/src/main.asm) is that BIOS routine.

The tests are `make input-devices-acceptance kwsweep`.
