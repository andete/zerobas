<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `VPOKE` — write one byte of video memory

> **Compared with the real machines:** no difference known.

## Summary

`VPOKE a,v` writes the byte `v` (0 to 255) to address `a` of the video memory (VRAM), the 16 KB the video chip draws the
screen from. What the write does depends on which table lives at that address in the current screen mode.
[`VPEEK`](VPEEK.md) reads the byte back.

## Syntax

```
VPOKE <address>,<value>
```

Both arguments are required. The address runs 0 to 16383 (`&H3FFF`), the
value 0 to 255.

## Details

- **The address is checked like `VPEEK`'s:** outside −32768 to 32767 is
  `Overflow` (error 6); inside that but outside 0 to 16383 is
  `Illegal function call` (error 5).
- **The value is a byte, and it is checked too.** `VPOKE a,256` and
  `VPOKE a,-1` are error 5 and leave the byte as it was; nothing wraps.
- **A missing value is an error, not a zero.** `VPOKE 0,` is
  `Missing operand` (error 24) and writes nothing.
- **The tables move with the screen mode.** `BASE(n)` reports where each one
  is; in SCREEN 0 the name table (which character shows where) starts at
  address 0, so a `VPOKE` there changes what is on the screen.

| you write | you get |
|---|---|
| `VPOKE 16384,1` | error 5, `Illegal function call` |
| `VPOKE 16000,256`, `VPOKE 16000,-1` | error 5, `Illegal function call`, byte unchanged |
| `VPOKE 70000,1` | error 6, `Overflow` |
| `VPOKE "A",1` | error 13, `Type mismatch` |
| `VPOKE 1` | error 2, `Syntax error` |
| `VPOKE`, `VPOKE 0,` | error 24, `Missing operand` |

The errors of `VPOKE` are 2, 5, 6, 13 and 24.

## Example

```
10 VPOKE 16383,7
20 PRINT VPEEK(16383)
30 ON ERROR GOTO 80
40 VPOKE 16384,1
50 VPOKE 16383,256
60 PRINT VPEEK(16383)
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
 7
Error 5
Error 5
 7
```

The first error is the address, one past the end of video memory; the second
is the value. The byte at 16383 is still 7 afterwards.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_vpoke.out)).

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

`ex_vpoke` in [basic/vdpio.asm](../../basic/vdpio.asm) checks the
address with `get_vram_arg` ([basic/interp.asm](../../basic/interp.asm)) (shared with `VPEEK`), reads the value with
`vdp_comma_byte`, and writes through the BIOS.

The tests are `make intarg-acceptance kwsweep kwram`.
