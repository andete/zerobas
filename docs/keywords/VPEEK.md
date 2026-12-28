<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `VPEEK` — read one byte of video memory

> **Compared with the real machines:** no difference known.

## Summary

`VPEEK(a)` returns the byte, 0 to 255, at address `a` of the video memory (VRAM) — the separate 16 KB the video chip
draws the screen from. It is the reading half of [`VPOKE`](VPOKE.md), as `PEEK` is of `POKE`.

## Syntax

```
VPEEK(<address>)
```

One argument. The address runs 0 to 16383 (`&H3FFF`).

## Details

- **What lives where depends on the screen mode.** The tables the chip reads
  — names (which character or pattern goes where), patterns, colours, sprite
  attributes and sprite patterns — sit at the addresses `BASE(n)` reports.
  In SCREEN 2 the sprite attribute table is at
  `&H1B00` (6912), so `VPEEK(6912)` is the y position of sprite plane 0 after
  a `PUT SPRITE`; in SCREEN 0 the name table starts at 0.
- **Two range checks, in this order:**
  1. outside −32768 to 32767 → `Overflow` (error 6);
  2. inside that range but outside 0 to 16383 → `Illegal function call`
     (error 5). Negative addresses fall here.
- **A wrong address is a clean error.** `PRINT VPEEK(-1)` prints the error
  message and nothing else.

| you write | you get |
|---|---|
| `VPEEK(16383)` | the last byte of VRAM |
| `VPEEK(16384)`, `VPEEK(-1)` | error 5, `Illegal function call` |
| `VPEEK(70000)` | error 6, `Overflow` |
| `VPEEK("A")` | error 13, `Type mismatch` |
| `VPEEK()` | error 2, `Syntax error` |

The errors of `VPEEK` are 2, 5, 6 and 13.

## Example

```
10 VPOKE 16383,7:A=VPEEK(16383)
20 VPOKE 16383,255:B=VPEEK(16383)
30 PRINT A;B
40 ON ERROR GOTO 80
50 PRINT VPEEK(16384)
60 PRINT VPEEK(70000)
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
 7  255
Error 5
Error 6
```

Address 16383 is the last byte of an MSX1's video memory; one past it is
error 5, and a number too large for an integer is error 6.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_vpeek.out)).

## Differences from the reference

None known.

## On MSX2 and up

- The address runs from 0 to 65535, or -32768 to -1 for the upper half, in every mode. Outside that is error 6, `Overflow`.
- From `SCREEN 5` on it is an address in the active page, the one `SET PAGE` chose for drawing.

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/vdpstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`fn_vpeek` in [basic/expr.asm](../../basic/expr.asm) reads the byte through
the BIOS; the address check is `get_vram_arg` in
[basic/interp.asm](../../basic/interp.asm), shared with `VPOKE`.

The tests are `make intarg-acceptance abort-acceptance kwsweep kwram`.
