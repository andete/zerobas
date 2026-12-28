<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `MOTOR` — switch the cassette motor on or off

> **Compared with the real machines:** no difference known.

## Summary

`MOTOR ON` and `MOTOR OFF` switch the relay that drives the cassette recorder's motor; a bare `MOTOR` flips it.

## Syntax

```
MOTOR [ON|OFF]
```

## Details

- **Exactly three forms**: `MOTOR ON` starts the motor, `MOTOR OFF` stops it,
  and `MOTOR` alone **toggles** it — from off it starts, from on it stops.
- **Everything else is `Syntax error`** (error 2): `MOTOR 1`, `MOTOR 0`,
  `MOTOR "ON"`, `MOTOR A`, `MOTOR ON,OFF`, `MOTOR ON 1`, and — unlike the
  other statements that take `ON`/`OFF`/`STOP` — `MOTOR STOP`.
- **The rest of the line runs**: `MOTOR ON:A=INP(&HAA) AND 16` works.
- **The motor line can be read back.** It is bit 4 of port `&HAA`:
  `INP(&HAA) AND 16` is 16 with the motor off and 0 with it on. The machine starts with the motor off.

| you write | the motor bit then reads |
|---|---|
| `MOTOR ON` | 0 (running) |
| `MOTOR OFF` | 16 (stopped) |
| `MOTOR` from off | 0 |
| `MOTOR:MOTOR` from off | 16 |
| `MOTOR ON:MOTOR` | 16 |

## Example

```
10 MOTOR ON:A=INP(&HAA) AND 16
20 MOTOR OFF:B=INP(&HAA) AND 16
30 MOTOR:C=INP(&HAA) AND 16
40 MOTOR OFF
50 PRINT A;B;C
60 ON ERROR GOTO 90
70 MOTOR 2
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 0  16  0
Error 2
```

Line 30's bare `MOTOR` finds the motor off and starts it; line 40 stops it
again.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_motor.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## On a turbo R

A turbo R has no cassette port: `MOTOR` is a `Syntax error` there, on the FS-A1GT and on zerobas
([the turbo R's own statements](../concepts/turbor-statements.md)).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them

## In zerobas

`ex_motor` in [basic/program.asm](../../basic/program.asm) calls the BIOS entry `STMOTR`.

The tests are `make missing-acceptance kwsweep kwram`.
