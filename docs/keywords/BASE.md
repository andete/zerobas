<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `BASE` — where each screen mode keeps its tables in video memory

> **Status (2026-11-01):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`BASE(n)` is the video-memory (VRAM) address of one of the tables a screen
mode uses — the name table, the colour table, the pattern table and the two
sprite tables. It can be read, and assigned to move a table. zerobas keeps the
same 20-entry table as the Philips VG-8020, with the same starting values, the
same checks, and the same odd behaviour when a table of the current mode is
moved.

## Syntax

```
BASE(<n>)
BASE(<n>) = <address>
```

`n` is 0 to 19. The assignment must be a statement of its own.

## Details

- **`BASE(n)` is a single-precision number**, `VDP(n)` an integer
  ([evidence/frestack_probe.out](../../evidence/frestack_probe.out)).
- **Twenty slots, five per screen mode:** `n \ 5` is the mode (0 to 3) and
  `n MOD 5` the table: 0 name, 1 colour, 2 pattern generator, 3 sprite
  attributes, 4 sprite patterns.
- **The starting values are the same on both machines:**

  | n | SCREEN | values (decimal) |
  |---|---|---|
  | 0–4 | 0 | 0, 0, 2048, 0, 0 |
  | 5–9 | 1 | 6144, 8192, 0, 6912, 14336 |
  | 10–14 | 2 | 6144, 8192, 0, 6912, 14336 |
  | 15–19 | 3 | 2048, 0, 0, 6912, 14336 |

- **Reading never depends on the current mode**; every slot can be read from
  any screen.
- **An assigned address must be below 16384 and a multiple of the table's
  step**: &H400 for a name table, &H40 for a colour table, &H80 for sprite
  attributes, &H800 for pattern tables — except SCREEN 2's colour and pattern
  tables, which only take multiples of &H2000. Anything else is `Illegal
  function call` (error 5).
- **A wrong number is refused before the address is read**: `BASE(20)="A"` and
  `BASE(20)=` are error 5.
- **Assigning to a slot of another mode only stores the value.** Assigning
  to the current mode's slot also reprograms the video chip — and in SCREEN 1
  and SCREEN 2 the VG-8020 programs it from the *next* mode's slots, while
  `SCREEN` itself is unchanged. zerobas reproduces that, as measured; a plain
  `SCREEN` statement puts everything right again
  ([spec-basic-graphics-g8.md](../spec-basic-graphics-g8.md) §4.4).
- **Errors:**

| you write | you get |
|---|---|
| `BASE(20)`, `BASE(-1)`, `BASE(20)=0` | error 5, `Illegal function call` |
| `BASE(5)=-1`, `BASE(5)=&H1C01` | error 5, `Illegal function call` |
| `BASE(5)=70000` | error 6, `Overflow` |
| `BASE("A")`, `BASE(5)="A"` | error 13, `Type mismatch` |
| `BASE(5)=` | error 24, `Missing operand` |
| `A=BASE`, `LET BASE(0)=…` | error 2, `Syntax error` |

The error sets are {2, 5, 13} for reading and {5, 6, 13, 24} for assigning,
the same on both machines.

## Example

```
10 FOR I=5 TO 9:PRINT BASE(I);:NEXT
20 PRINT
30 V=BASE(5):BASE(5)=&H1C00
40 PRINT BASE(5):BASE(5)=V
50 ON ERROR GOTO 90
60 PRINT BASE(20)
70 BASE(5)=70000
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 6144  8192  0  6912  14336
 7168
Error 5
Error 6
```

The program runs in SCREEN 0 and moves a SCREEN 1 table, so the display is not
disturbed; line 40 puts the old value back.

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_base.out`](../../evidence/kwdoc_base.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## On MSX2 and up

- Reading goes to `BASE(44)`: five numbers for each mode, `SCREEN 0` to `SCREEN 8`.
- Writing stays at `BASE(0)` to `BASE(19)`, the four MSX1 modes. If the mode is on the screen, it uses the new address at once.
- In 80 columns `BASE(2)` is always 4096.

Measured line by line on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas's MSX2 test machine gives
the same answers ([`vdpstmt2_probe.py`](../../evidence/vdpstmt2_probe.py), [`vdpstmt2_probe.out`](../../evidence/vdpstmt2_probe.out); `make vdpstmt2-acceptance`).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**: reading `BASE` uses the same
amount of free memory on both machines, but the VG-8020 writes a few
work-area cells that zerobas does not, and an assignment writes different
cells on each side.

## What we found, and how

- **Three calls instead of our own register code** (2026-12-25). The odd behaviour in SCREEN 1 and 2 is simple once the calls are seen:
  after `BASE(5)=` in SCREEN 1 the VG-8020 calls `SETGRP`, the one for SCREEN 2, and in SCREEN 2 `SETMLT`
  ([`spritecalls_probe.out`](../../evidence/spritecalls_probe.out)). zerobas does the same now. Checked on the way, line by line
  ([`spritereg_probe.out`](../../evidence/spritereg_probe.out)): `BASE(6)=&H2040` was refused, and `BASE(20)=` was a `Missing operand`.

- **`SPRITE$` inside `BASE(...)=` ran the wrong operation** (fixed
  2026-11-01, D-G8OPCLOB). `BASE(5)=2048+ASC(SPRITE$(0))` and
  `BASE(5+ASC(SPRITE$(0)))=2048` stored 6144 on zerobas and 2048 on both
  reference machines: `SPRITE$` overwrote the cell where the assignment had
  noted its own operation. It is the same fault as `POINT` inside
  [`VDP(...)=`](VDP.md), and the same fix
  ([`g8opclob_probe.out`](../../evidence/g8opclob_probe.out)).
- **`BASE` used to answer 0 for everything** (fixed 2026-07-22, graphics slice
  G8). It was a placeholder from the time zerobas had no per-mode table.
  Measuring the VG-8020 showed its table and zerobas's were already identical
  at power-on, so the real `BASE` became a plain read of it, and the
  assignment was added with the reference's checks.
- **The SCREEN 1/2 reprogramming quirk is reproduced on purpose** (G8,
  decision D8-1). It was established with a poisoned value in the next
  mode's slot, so it could not be a coincidence of matching defaults.
- **The argument checks were suspected and found sound** (2026-09-09,
  D-VDPDOM). The parser hands over a 16-bit number, which looked like the
  `POKE` fault; the check turned out to sit one layer down, and every
  out-of-range case tried agreed on all three machines
  ([`vdpdom_run.out`](../../evidence/vdpdom_run.out)).

## Where it lives

`ev_f_base` and `ex_base_assign` (`g8_assign`) in
[basic/graphics.asm](../../basic/graphics.asm), dispatched from
[basic/expr.asm](../../basic/expr.asm) and
[basic/interp.asm](../../basic/interp.asm). The table
is the published work-area cells at `&HF3B3`, two bytes per slot; the video chip gets it from the BIOS's `SETTXT`, `SETGRP` or
`SETMLT`.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — the four MSX1 displays

## Tests that cover it

- `make spritereg-acceptance` — 195 assignments in the four screens: the error, the registers and the whole table.
- `make graphics-acceptance` — the table, the assignment rules and the
  reprogramming quirk.
- `make kwsweep` — a read row (`BASE(2)`), an assignment read back
  (`BASE(5)`), and the error rows for both forms.
- `make kwram` — the RAM-usage comparison.
