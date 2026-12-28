<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `POKE` — write one byte to memory

> **Compared with the real machines:** no difference known.

## Summary

`POKE address,value` stores one byte, 0 to 255, at a memory address. It is the writing half of [`PEEK`](PEEK.md).

## Syntax

```
POKE <address>,<value>
```

Both arguments are required. There are no optional forms.

## Details

- **The address range is −32768 to 65535**, as for [`PEEK`](PEEK.md):
  `POKE -12288,7` writes the byte at `&HD000`. Values of 32768 and up wrap by
  −65536, then truncate toward zero; outside the range is `Overflow`
  (error 6).
- **The value is a byte, 0 to 255.** `POKE &HD000,256` and `POKE &HD000,-1`
  are `Illegal function call` (error 5) and leave the byte untouched.
- **Overflow beats the range check:** `POKE 99999,256` is error 6, not 5.
- **A missing value** (`POKE &HD000,`) is `Missing operand` (error 24) and
  writes nothing. A bare `POKE` is also error 24; `POKE &HD000` (no comma) and
  `POKE &HD000,1,1` are `Syntax error` (error 2).
- **A string in either place** is `Type mismatch` (error 13).
- **`POKE` writes anywhere**, the BASIC work area included; nothing stops
  it. The MSX standard work area (`$F380` and up) holds published variables at published addresses.

| you write | you get |
|---|---|
| `POKE &HD000,65` | the byte at `&HD000` is 65 |
| `POKE &HD000,256`, `POKE &HD000,-1` | error 5, `Illegal function call`, nothing written |
| `POKE 65536,1`, `POKE -32769,1`, `POKE 99999,256` | error 6, `Overflow` |
| `POKE "A",1`, `POKE &HD000,"A"` | error 13, `Type mismatch` |
| `POKE &HD000,`, `POKE` | error 24, `Missing operand` |
| `POKE &HD000`, `POKE &HD000,1,1` | error 2, `Syntax error` |

The errors of `POKE` are 2, 5, 6, 13 and 24.

## Example

```
10 POKE -12288,7
20 PRINT PEEK(&HD000)
30 POKE &HD000,PEEK(&HD000)*2
40 PRINT PEEK(&HD000)
50 ON ERROR GOTO 90
60 POKE &HD000,256
70 POKE &HD000,
80 PRINT PEEK(&HD000):END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 7
 14
Error 5
Error 24
 14
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_poke.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## Related concepts

- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM

## In zerobas

`ex_poke` in [basic/poke.asm](../../basic/poke.asm). The value check is the shared
`eval_byte_arg` ([basic/interp.asm](../../basic/interp.asm)).

The tests are `make intarg-acceptance kwsweep kwram`.
