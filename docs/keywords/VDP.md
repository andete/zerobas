<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `VDP` — read or write a video chip register

> **Status (2026-11-01):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`VDP(n)` gives access to the registers of the video chip (the VDP, a
TMS9918-family chip on an MSX1). `A=VDP(n)` reads register `n`;
`VDP(n)=v` writes it. Registers 0 to 7 control the screen mode, the table
addresses and the colours; `VDP(8)` is the status register. zerobas behaves
like the Philips VG-8020 in every case we have measured.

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
  counting on both machines, which only the chip can cause. Be careful: with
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

The errors measured for `VDP` are {2, 5, 13} when reading and {5, 13, 24}
when writing, the same on both machines.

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_vdp.out`](../../evidence/kwdoc_vdp.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## On MSX2 and up

- `VDP(0)` to `VDP(7)` are registers 0 to 7 and `VDP(8)` is status register 0, as on the MSX1.
- `VDP(9)` to `VDP(24)` are registers 8 to 23: the number is one higher than the register's.
- `VDP(33)` to `VDP(47)` are registers 32 to 46, for writing only.
- `VDP(-1)` to `VDP(-9)` are status registers 1 to 9, for reading only.
- `VDP(26)` to `VDP(28)` are the MSX2+'s registers 25 to 27; zerobas's MSX2+ test machine has them.
- Any other number is error 5, `Illegal function call`.

Measured line by line on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas's MSX2 test machine gives
the same answers ([`vdpstmt2_probe.py`](../../evidence/vdpstmt2_probe.py), [`vdpstmt2_probe.out`](../../evidence/vdpstmt2_probe.out); `make vdpstmt2-acceptance`).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**.

## What we found, and how

- **The order of the checks** (fixed 2026-12-25). `VDP(8)="A"` was a `Type mismatch` and `VDP(8)=` a `Missing operand`; the VG-8020 refuses
  the register first ([`spritereg_probe.out`](../../evidence/spritereg_probe.out)).

- **`POINT` inside `VDP(...)=` ran `POINT` instead of the write** (fixed
  2026-11-01, D-G8OPCLOB). `VDP(7)=POINT(0,0)` and `VDP(POINT(0,0)+2)=4`
  ended in `Out of DATA` on zerobas and wrote the register on both
  reference machines. The statement noted which operation it was before
  reading its index and value, in a cell that `POINT` itself writes while it
  is evaluated. The operation is now carried on the stack until both are
  read ([`g8opclob_probe.out`](../../evidence/g8opclob_probe.out)). Found
  by a code review, not by a program.
- **An array element in `VDP(...)=` ran a different graphics operation**
  (fixed 2026-10-13, D-ARYCUR). `VDP(B(1))=5` left register 7 unchanged:
  the array lookup's 2-byte pointer overlapped the cell naming the operation,
  which `VDP(n)=` sets before it reads `n`. The `DRAW` hang was the same
  overlap ([DRAW](DRAW.md)).
- **`VDP` arrived on 2026-07-22** (graphics slice G8). Before that it was not
  a keyword at all. The reference was measured first: which registers, what
  a read returns, that `LET VDP(0)=2` is refused, and that the index is
  truncated before it is checked
  ([spec-basic-graphics-g8.md](../spec-basic-graphics-g8.md)).
- **"No test can see the chip" was too pessimistic.** The first write test
  could only read the memory copy back. Joost, 2026-09-14: *"if you choose a
  clever write, you can see the effects in the visual appearance of the
  screen"*. The test that followed stops the frame interrupt and watches
  `TIME` freeze — something only a write that reached the chip can do.
- **The argument ranges were checked again** (2026-09-09, D-VDPDOM) after the
  same kind of code in `POKE`/`VPOKE`/`OUT` turned out to accept bad values.
  Here the check sits one layer further down and was already right: all
  seven cases agree on all three machines.
- **A program that leaves the frame interrupt off** (2026-09-24, D-VDPIE):
  on both machines the keyboard then stops working — no difference a user
  can see.

## Where it lives

In [basic/graphics.asm](../../basic/graphics.asm): `ev_f_vdp` and `g8_fn` read
a register; `ex_vdp_assign` handles `VDP(n)=v`, reached from the statement
dispatch because there is no separate statement token. The write itself is the BIOS's `WRTVDP`, as on the VG-8020.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make spritereg-acceptance` — 42 assignments: the error and all the registers.
- `make graphics-acceptance` — reads, writes and the error surface against
  the VG-8020, including the frame-interrupt check.
- `make kwsweep` — the value of `VDP(1)`, a write read back with two
  different values, the write that freezes `TIME`, and the error rows.
- `make kwram` — the RAM-usage comparison.
