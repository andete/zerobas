<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PEEK` — read one byte of memory

> **Compared with the real machines:** no difference known.

## Summary

`PEEK(address)` returns the byte stored at a memory address, 0 to 255. It is the reading half of [`POKE`](POKE.md).

## Syntax

```
PEEK(<address>)
```

One argument, always.

## Details

- **The address range is −32768 to 65535.** Negative addresses count down from
  the top of memory: `PEEK(-12288)` reads the same byte as `PEEK(&HD000)`. A
  value of 32768 or more is first wrapped by −65536 and then truncated toward
  zero — the same rule [`POKE`](POKE.md) and [`TIME`](TIME.md) use.
- **Outside that range is `Overflow`** (error 6): `PEEK(65536)`,
  `PEEK(-32769)`, `PEEK(70000)`.
- **A string argument** (`PEEK("A")`) is `Type mismatch` (error 13).
- **No argument, or two** (`PEEK()`, `PEEK(1,2)`) is `Syntax error` (error 2).
- **The published MSX work-area variables live at their published addresses.**
  For example `PEEK(&HF41C)+256*PEEK(&HF41D)` is `CURLIN`, the number of the line being run (65535 in direct mode). [Memory map](../concepts/memory-map.md) says more.

| you write | you get |
|---|---|
| `PEEK(&HD000)` after `POKE &HD000,66` | `66` |
| `PEEK(65536)`, `PEEK(-32769)` | error 6, `Overflow` |
| `PEEK("A")` | error 13, `Type mismatch` |
| `PEEK()`, `PEEK(1,2)` | error 2, `Syntax error` |

The errors of `PEEK` are 2, 6 and 13.

## Example

```
10 POKE &HD000,66
20 PRINT PEEK(&HD000);PEEK(-12288)
30 PRINT PEEK(&HF41C)+256*PEEK(&HF41D)
40 ON ERROR GOTO 80
50 PRINT PEEK(70000)
60 PRINT PEEK("A")
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
 66  66
 30
Error 6
Error 13
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_peek.out)).

## Differences from the reference

None known in `PEEK` itself. What it finds can differ: zerobas's program code and the undocumented parts of its work area are its own, so a program that looks
at an undocumented address will not find there what an original machine has.

## Related concepts

- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM

## In zerobas

`fn_peek` in [basic/expr.asm](../../basic/expr.asm). The argument in its brackets is worked out by `ev_f_ff` in [basic/expr.asm](../../basic/expr.asm),
as for every function of one argument.
The address check is `fac_to_int_addr` in [basic/float-arith.asm](../../basic/float-arith.asm),
shared with [`INP`](INP.md).

The tests are `make intarg-acceptance kwsweep kwram`.
