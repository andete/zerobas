<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `INP` — read a byte from an I/O port

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`INP(port)` reads one byte from a Z80 I/O port and returns it, 0 to 255. It is the reading half of [`OUT`](OUT.md);
[`WAIT`](WAIT.md) reads a port in a loop.

## Syntax

```
INP(<port>)
```

One argument, always.

## Details

- **The port number goes through the address rule** (−32768 to 65535, as for
  [`PEEK`](PEEK.md)). So `INP(256)` and `INP(-1)` are accepted; past the range is `Overflow` (error 6).
- **A string argument** (`INP("A")`) is `Type mismatch` (error 13).
- **No argument, or two** (`INP()`, `INP(1,2)`) is `Syntax error` (error 2).
- **What a port returns is the hardware's business.** 
- **Reading the sound chip (PSG):** select a register with `OUT &HA0,r`, then
  `INP(&HA2)` returns its contents. See *Differences* for why the example
  below waits for a clock tick first.

| you write | you get |
|---|---|
| `INP(&HA2)` after `OUT &HA0,0:OUT &HA1,123:OUT &HA0,0` | `123` |
| `INP(256)`, `INP(-1)` | a value, no error |
| `INP("A")` | error 13, `Type mismatch` |
| `INP()`, `INP(1,2)` | error 2, `Syntax error` |
| `INP(99999)` | error 6, `Overflow` |

## Example

```
10 T=TIME
20 IF TIME=T THEN 20
30 OUT &HA0,0:OUT &HA1,123
40 OUT &HA0,0:A=INP(&HA2)
50 PRINT A
60 ON ERROR GOTO 100
70 PRINT INP("A")
80 PRINT INP()
90 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
 123
Error 13
Error 2
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_inp.out)).

## Differences from the reference

**Reading a register of the sound chip can go wrong on the VG-8020, and not here.** Its interrupt selects register 14, the joystick port. When it comes between a
program's `OUT &HA0,r` and its `INP(&HA2)`, the program reads register 14. The interrupt of zerobas leaves the choice of register alone. A program that waits for a
tick of `TIME` first, as the example does, is safe on both.

## In zerobas

`fn_inp` in [basic/expr.asm](../../basic/expr.asm). The argument in its brackets is worked out by `ev_f_ff` in [basic/expr.asm](../../basic/expr.asm),
as for every function of one argument.
The address check is `fac_to_int_addr` in [basic/float-arith.asm](../../basic/float-arith.asm),
shared with [`PEEK`](PEEK.md).

The tests are `make intarg-acceptance kwsweep kwram`.
