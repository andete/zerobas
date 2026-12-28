<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `OUT` — write a byte to an I/O port

> **Compared with the real machines:** no difference known.

## Summary

`OUT port,value` sends one byte, 0 to 255, to a Z80 I/O port. It is the writing half of [`INP`](INP.md).

## Syntax

```
OUT <port>,<value>
```

Both arguments are required.

## Details

- **The port wraps; the value does not.** The port number goes through the
  address rule (−32768 to 65535), so `OUT 256,1`, `OUT 40000,0` and
  `OUT -1,0` are all accepted; `OUT 99999,0` is `Overflow`
  (error 6).
- **The value is a byte, 0 to 255.** `OUT &H2F,256` and `OUT 0,-1` are
  `Illegal function call` (error 5); `OUT 0,40000` and `OUT 0,99999` are
  `Overflow` (error 6).
- **A string in either place** is `Type mismatch` (error 13).
- **A bare `OUT`** is `Missing operand` (error 24); `OUT &H2F` (no value) and
  `OUT &H2F,1,1` are `Syntax error` (error 2).
- **What a port does with the byte is the hardware's business.** The sound chip
  (PSG) is the usual target: `OUT &HA0,r` selects register r and `OUT &HA1,v`
  writes it; `INP(&HA2)` reads it back.

| you write | you get |
|---|---|
| `OUT &HA0,0:OUT &HA1,77` | PSG register 0 holds 77 |
| `OUT 256,1`, `OUT -1,0` | accepted |
| `OUT &H2F,256`, `OUT 0,-1` | error 5, `Illegal function call` |
| `OUT 99999,0`, `OUT 0,40000` | error 6, `Overflow` |
| `OUT "A",1`, `OUT &H2F,"A"` | error 13, `Type mismatch` |
| `OUT` | error 24, `Missing operand` |
| `OUT &H2F`, `OUT &H2F,1,1` | error 2, `Syntax error` |

## Example

```
10 T=TIME
20 IF TIME=T THEN 20
30 OUT &HA0,0:OUT &HA1,77
40 OUT &HA0,0:PRINT INP(&HA2)
50 ON ERROR GOTO 90
60 OUT &H2F,256
70 OUT &H2F
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 77
Error 5
Error 2
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_out.out)).

Lines 10–20 wait for a clock tick, so that selecting and reading the register
cannot be split by the VG-8020's interrupt; [`INP`](INP.md) explains why.

## Differences from the reference

None known in `OUT` itself. Reading a register of the sound chip back can differ: see [`INP`](INP.md#differences-from-the-reference).

## In zerobas

`ex_out` in [basic/vdpio.asm](../../basic/vdpio.asm). The value check is the shared
`eval_byte_arg` ([basic/interp.asm](../../basic/interp.asm)); [`WAIT`](WAIT.md) sits beside it and shares its argument
shape.

The tests are `make intarg-acceptance kwsweep kwram`.
