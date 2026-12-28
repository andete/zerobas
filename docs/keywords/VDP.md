<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `VDP` — read or write a video chip register

> **Compared with the real machines:** no difference known.

## Summary

`VDP(n)` gives access to the registers of the video chip (the VDP, a TMS9918-family chip on an MSX1). `A=VDP(n)` reads
register `n`; `VDP(n)=v` writes it. Registers 0 to 7 control the screen mode, the table addresses and the colours;
`VDP(8)` is the status register.

## Syntax

```
VDP(<register>)                  -- as a value, in an expression
VDP(<register>) = <value>        -- as a statement
```

## Details

- **Registers 0–7 cannot be read from the chip itself**, on any MSX. A read
  returns the copy the system keeps in memory of the last value written; a
  write updates that copy *and* the chip.
- **`VDP(8)` is the status register** — the copy the system takes at every
  frame interrupt, not a live read of the chip. It is read-only:
  `VDP(8)=0` is error 5. It is where a sprite collision shows.
- **The write really reaches the chip.** Clearing bit 5 of register 1
  (`VDP(1)=VDP(1) AND 223`) turns off the frame interrupt; `TIME` then stops
  counting, which only the chip can cause. Be careful: with
  that bit clear the keyboard is not read either, so restore the register
  before the program ends.
- **Index and value are truncated toward zero, then checked**: `VDP(3.9)`
  reads register 3, `VDP(-0.4)` register 0, and `VDP(0)=255.6` writes 255.
- **A wrong register is refused before the value is read**: `VDP(8)="A"` and `VDP(8)=` are error 5.
- **It is not a variable.** `LET VDP(0)=2`, `FOR VDP(0)=…` and
  `SWAP VDP(0),A` are syntax errors; `VDP(0)=` with nothing after is
  `Missing operand`.
- Its sibling `BASE(n)` reads and writes the table addresses the same way.

| you write | you get |
|---|---|
| `A=VDP(9)`, `A=VDP(-1)` | error 5, `Illegal function call` |
| `VDP(8)=0`, `VDP(0)=256`, `VDP(0)=-1` | error 5, `Illegal function call` |
| `A=VDP("A")`, `VDP(7)="A"` | error 13, `Type mismatch` |
| `A=VDP`, `LET VDP(0)=2`, `VDP(0,1)=2` | error 2, `Syntax error` |
| `VDP(7)=` | error 24, `Missing operand` |

## Example

```
10 PRINT VDP(1)
20 V=VDP(7):VDP(7)=5:A=VDP(7)
30 VDP(7)=V:PRINT A
40 ON ERROR GOTO 70
50 VDP(8)=0
60 END
70 PRINT "Error";ERR:RESUME NEXT
RUN
 240
 5
Error 5
```

Register 1 reads 240 in SCREEN 0. Register 7 holds colours (the backdrop
among them), so the program saves it, writes 5, reads 5 back and restores it.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_vdp.out)).

## Differences from the reference

None known.

## On MSX2 and up

- `VDP(0)` to `VDP(7)` are registers 0 to 7 and `VDP(8)` is status register 0, as on the MSX1.
- `VDP(9)` to `VDP(24)` are registers 8 to 23: the number is one higher than the register's.
- `VDP(33)` to `VDP(47)` are registers 32 to 46, for writing only.
- `VDP(-1)` to `VDP(-9)` are status registers 1 to 9, for reading only.
- `VDP(26)` to `VDP(28)` are the MSX2+'s registers 25 to 27; zerobas's MSX2+ test machine has them.
- Any other number is error 5, `Illegal function call`.

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/vdpstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

In [basic/graphics.asm](../../basic/graphics.asm): `ev_f_vdp` and `g8_fn` read
a register; `ex_vdp_assign` handles `VDP(n)=v`, reached from the statement
dispatch because there is no separate statement token. The write itself is the BIOS's `WRTVDP`, as on the VG-8020.

The tests are `make spritereg-acceptance graphics-acceptance kwsweep kwram`.
