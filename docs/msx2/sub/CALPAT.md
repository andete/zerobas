<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CALPAT` (sub-ROM $00F9) — the address of a sprite pattern

`CALPAT` gives the place of a sprite pattern in video memory.

| | |
|---|---|
| **In** | A: the number of the pattern |
| **Out** | HL: the address |
| **Changed** | AF, DE |
| **Kept** | BC, IX, IY |
| **Uses** | `PATBAS` (`$F926`): the start of the patterns; `RG1SAV` (`$F3E0`) bit 1: the size |

A pattern is 8 bytes, or 32 with sprites of 16 by 16. A counts whole patterns, so with those divide the byte from the attribute table by 4 first. It is the same as the main ROM's [CALPAT](../../bios/CALPAT.md).

This is a call in the sub-ROM: put its address, `$00F9`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xspr2.out](../../../evidence/AE_trall/xspr2.out), [AE_trall/xspr3.out](../../../evidence/AE_trall/xspr3.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[CALATR](CALATR.md), [GSPSIZ](GSPSIZ.md), [CLRSPR](CLRSPR.md); the MSX1 call
[CALPAT $0084](../../bios/CALPAT.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xspr2.asm](../../../probes/bios/spec/xspr2.asm), [evidence/AE_xspr2_msx2.out](../../../evidence/AE_xspr2_msx2.out), decoded by [xspr2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr2_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** A, the sprite (pattern) number [P A1 CALPAT]; RG1SAV bit 1, the size [M, below]; PATBAS ($F926) [M].
- **Out:** HL, the address [P A1 CALPAT]. AF, DE and HL may change [P A1 CALPAT]; measured: A = the size in
  bytes, DE = the offset, BC / IX / IY kept [M].
- "The same as CALPAT in MAIN-ROM" [P A1 CALPAT]: the MSX1 rule (PATBAS + A x size, size from RG1SAV bit 1,
  A := size, DE := offset) holds through the sub-ROM [M, below].

#### Behaviour

**Measured** [M] (the same on all three references; SCREEN 1, 5 and 7):

- HL = PATBAS + A x 8 (RG1SAV bit 1 clear) or A x 32 (set) -- a plain 16-bit sum with no mask on A: A $FF at
  16 x 16 gives $57E0 in SCREEN 1 ($3800 + $1FE0), $97E0 in SCREEN 5 ([AE_xspr2](../../../evidence/AE_xspr2_msx2.out)).
  In SCREEN 7 (PATBAS $F000) the sum WRAPS at 16 bits: $F000 + $1FE0 = $0FE0, carry set ([AE_xspr3](../../../evidence/AE_xspr3_msx2.out)).
- The base is the PATBAS cell, not the mode's default: PATBAS := $6000 in SCREEN 5 gives $6018 for A 3 (the
  default would give $7818) (AE_xspr3).
- The size is RG1SAV's bit 1, not the VDP's R#1: with R#1 written through port $99 to the opposite size, A 3
  gives $3818 (RG1SAV 8 x 8) and $3860 (RG1SAV 16 x 16) (AE_xspr3).
- Out: A = the size in bytes ($08 / $20); DE = the offset (A x size: $0018, $0060, $1FE0); BC, IX (the entry
  address, as passed to EXTROM) and IY kept (AE_xspr3).
- F (21 cases): S and P/V clear; Z set for 8 x 8 and clear for 16 x 16; then the flags of a 16-bit `ADD HL,DE`
  -- H = the carry out of bit 11, N clear, C = the carry out of bit 15, bits 5 and 3 = those of the result's high
  byte. E.g. $68 ($3800, 8 x 8), $28 ($3820, 16 x 16), $10 ($57E0: H set), $09 ($0FE0: C set) (AE_xspr2, AE_xspr3).
- Whether ACPAGE enters the sum in SCREEN 7 / 8 is [A] (CP-03).

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded)
(the VDP snapshot and port log are not needed: a pure computation, but the whole-RAM diff is).
Measured and removed: CP-01 (the MSX1 rule), CP-02 (the 16-bit wrap, in SCREEN 7 where $F000 is the default; the
cell-vs-default question is answered separately in SCREEN 5), CP-04 (RG1SAV vs R#1), CP-05 (SCREEN 1 vs 5).

| case | inputs | state | what it separates |
|---|---|---|---|
| CP-03 | A 3 | SCRMOD 7, ACPAGE 1, DPPAGE 0 | ACPAGE added vs not |
| CP-04b | A 3 | RG1SAV's size bit and another RAM copy of R#1 (none is known; CHGMOD's own cache, if any) disagree | RG1SAV vs another RAM cell |
| CP-06 | entry F $00 / $FF; AF' BC' DE' HL' garbage | interrupts on / off; the control call | whether entry F's S / P/V survive (all cases entered with the same F); alternate registers; interrupt state |

See also [xspr3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr3_decode.py), [xspr3.asm](../../../probes/bios/spec/xspr3.asm).
