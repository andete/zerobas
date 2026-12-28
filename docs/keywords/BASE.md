<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `BASE` — where each screen mode keeps its tables in video memory

> **Compared with the real machines:** no difference known.

## Summary

`BASE(n)` is the video-memory (VRAM) address of one of the tables a screen mode uses — the name table, the colour table,
the pattern table and the two sprite tables. It can be read, and assigned to move a table.

## Syntax

```
BASE(<n>)
BASE(<n>) = <address>
```

`n` is 0 to 19. The assignment must be a statement of its own.

## Details

- **`BASE(n)` is a single-precision number.**
- **Twenty slots, five per screen mode:** `n \ 5` is the mode (0 to 3) and
  `n MOD 5` the table: 0 name, 1 colour, 2 pattern generator, 3 sprite
  attributes, 4 sprite patterns.
- **The starting values are:**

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
  to the current mode's slot also reprograms the video chip — and in SCREEN 1 and SCREEN 2 it is programmed from the *next* mode's slots, on the original machines and here. A plain `SCREEN` statement puts everything right again.
- **Errors:**

| you write | you get |
|---|---|
| `BASE(20)`, `BASE(-1)`, `BASE(20)=0` | error 5, `Illegal function call` |
| `BASE(5)=-1`, `BASE(5)=&H1C01` | error 5, `Illegal function call` |
| `BASE(5)=70000` | error 6, `Overflow` |
| `BASE("A")`, `BASE(5)="A"` | error 13, `Type mismatch` |
| `BASE(5)=` | error 24, `Missing operand` |
| `A=BASE`, `LET BASE(0)=…` | error 2, `Syntax error` |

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

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_base.out)).

## Differences from the reference

None known.

Reading It takes as much memory as on the original machine.

## On MSX2 and up

- Reading goes to `BASE(44)`: five numbers for each mode, `SCREEN 0` to `SCREEN 8`. On an MSX2+ and a turbo R `BASE(50)` to
  `BASE(64)` are there too, for `SCREEN 10` to `12`; `BASE(45)` to `(49)` are error 5, as there is no `SCREEN 9`
  ([`modes_probe.out`](../../evidence/modes_probe.out)). [Screen modes](../concepts/screen-modes.md#the-modes-of-the-msx2-and-up) has the addresses.
- Writing stays at `BASE(0)` to `BASE(19)`, the four MSX1 modes. If the mode is on the screen, it uses the new address at once.
- In 80 columns `BASE(2)` is always 4096.

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/vdpstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ev_f_base` and `ex_base_assign` (`g8_assign`) in
[basic/graphics.asm](../../basic/graphics.asm), dispatched from
[basic/expr.asm](../../basic/expr.asm) and
[basic/interp.asm](../../basic/interp.asm). The table
is the published work-area cells at `&HF3B3`, two bytes per slot; the video chip gets it from the BIOS's `SETTXT`, `SETGRP` or
`SETMLT`.

The tests are `make spritereg-acceptance graphics-acceptance kwsweep kwram`.
