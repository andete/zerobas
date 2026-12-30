<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `GETPAT` (sub-ROM $0105) — fetch a character's pattern

`GETPAT` copies the shape of a character from the font to `PATWRK`.

| | |
|---|---|
| **In** | A: the character |
| **Out** | `PATWRK` (`$FC40`): the 8 bytes |
| **Changed** | AF, BC, DE, HL and IX |
| **Uses** | `CGPNT` (`$F91F`): the slot and the address of the font |

The font is that of the ROM, unless a program changed `CGPNT`. What is in video memory doesn't count.

This is a call in the sub-ROM: put its address, `$0105`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

The font is C-BIOS's own, so the shapes are different. F, BC and IX return other values.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xspr2.out](../../../evidence/AE_trall/xspr2.out), [AE_trall/xspr3.out](../../../evidence/AE_trall/xspr3.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

The graphics character calls that use PATWRK; [vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xspr2.asm](../../../probes/bios/spec/xspr2.asm), [evidence/AE_xspr2_msx2.out](../../../evidence/AE_xspr2_msx2.out), decoded by [xspr2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr2_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** A, the character code [P A1 GETPAT]; CGPNT ($F91F slot, $F920 address) [M, below].
- **Out:** PATWRK ($FC40, 8 bytes), the pattern [P A1 GETPAT, A4 PATWRK]. Any register may change
  [P A1 GETPAT].

#### Behaviour

**Measured** [M] (the same on all three references, the Japanese machine included):

- PATWRK ($FC40-$FC47) := the 8 bytes at CGPNT's address + 8 x A, read from CGPNT's slot: with CGPNT pointed at
  a RAM copy in the page-3 RAM slot ($E000, holding $11 $22 ... $88 for $41), PATWRK = $11 $22 ... $88 and
  HL = $E210 ([AE_xspr3](../../../evidence/AE_xspr3_msx2.out)).
- VRAM is not read: with the VRAM pattern of $41 (CGPBAS + $208) := $C3 in SCREEN 1, PATWRK is still the ROM
  font's 'A' $20 50 88 88 F8 88 88 00 (AE_xspr3). SCREEN 5 gives the same bytes (AE_xspr3).
- Codes $00 and $FF give all-zero patterns (the ROM font's) ([AE_xspr2](../../../evidence/AE_xspr2_msx2.out)).
- Out: HL = CGPNT's address + 8 x (A + 1), one past the last byte read: $1DCF / $1BC7 / $23BF for A $41 / $00 /
  $FF with the default CGPNT, so the default font base is $1BBF (AE_xspr2); $E210 when moved (AE_xspr3).
  DE = $FC48 (one past PATWRK); BC = $0057; IX = $000C (CHANGED -- the other four sprite calls return IX = the
  entry address); IY kept (AE_xspr3).
- A and F are excused (no rule derived): with the default CGPNT A = $00, F = $08 / $08 / $30 for A $41 / $00 /
  $FF (AE_xspr2, AE_xspr3); with CGPNT moved A = $8B / $87 / $83 (NMS 8250 / HB-F900 / FS-A1WSX), F = $20
  (AE_xspr3). That the moved A is CGPNT's slot byte is [A] (the probe did not record the slot it wrote).

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded);
the whole-RAM diff shows everything written besides PATWRK. Measured and removed: GP-01 (VRAM not read), GP-02
(answered by GP-01: no VRAM table is read), GP-03 (SCREEN 5), GP-04 (codes 0 and $FF), GP-08 (no VRAM read, so a
running command cannot matter).

| case | inputs | state | what it separates |
|---|---|---|---|
| GP-05 | A $41 | PATWRK and the 8 bytes after it preset to garbage | exactly 8 bytes written; nothing else in RAM |
| GP-06 | entry F $00 / $FF; AF' BC' DE' HL' garbage | interrupts on / off; the control call | the alternate registers and the interrupt state on return |
| GP-07 | A $A0 | the Japanese machine (HB-F900) vs the European | the national font is the source |
| GP-09 | A $41 | CGPNT := the main ROM's slot with address $E000 (the RAM copy still at $E000 in page 3); the slot written recorded | the slot byte used for the read (the main ROM slot's bytes there) vs ignored (the RAM copy); A on return = the slot byte vs another value |

See also [xspr3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr3_decode.py), [xspr3.asm](../../../probes/bios/spec/xspr3.asm).
