<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CALATR` (sub-ROM $00FD) — the address of a sprite's attributes

`CALATR` gives the place of a sprite's attributes in video memory.

| | |
|---|---|
| **In** | A: the number of the sprite |
| **Out** | HL: the address |
| **Changed** | F, DE |
| **Kept** | A, BC, IX, IY |
| **Uses** | `ATRBAS` (`$F928`): the start of the attributes |

It is the same as the main ROM's [CALATR](../../bios/CALATR.md). In SCREEN 4 and up a sprite also has 16 bytes of colours; those are at `ATRBAS` - 512 + 16 times the number, and the call doesn't give that address.

This is a call in the sub-ROM: put its address, `$00FD`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xspr2.out](../../../evidence/AE_trall/xspr2.out), [AE_trall/xspr3.out](../../../evidence/AE_trall/xspr3.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[CALPAT](CALPAT.md), [GSPSIZ](GSPSIZ.md), [CLRSPR](CLRSPR.md); the MSX1 call
[CALATR $0087](../../bios/CALATR.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xspr2.asm](../../../probes/bios/spec/xspr2.asm), [evidence/AE_xspr2_msx2.out](../../../evidence/AE_xspr2_msx2.out), decoded by [xspr2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr2_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** A, the sprite number [P A1 CALATR]; ATRBAS ($F928) [M, below].
- **Out:** HL, the address [P A1 CALATR]. AF, DE and HL may change [P A1 CALATR]; measured: A kept, DE = the
  offset 4 x A, BC / IX / IY kept [M].

#### Behaviour

- "The same as CALATR in MAIN-ROM" [P A1 CALATR]: ATRBAS + 4 x A, the MSX1 rule, holds [M, below].
- In sprite mode 2 a plane's colour bytes lie at ATRBAS − 512 + 16 x A [P 4§5.3.2]; CALATR returns the
  attribute address there too, never the colour one [M: SCREEN 5 gives $7600 + 4 x A].

**Measured** [M] (the same on all three references; SCREEN 1, 5 and 8):

- HL = ATRBAS + A x 4, a plain 16-bit sum with no mask on A: SCREEN 1 $1B00, $1B04, $1B7C, $1EFC for A 0, 1, 31,
  255; SCREEN 5 $7600 ... $79FC ([AE_xspr2](../../../evidence/AE_xspr2_msx2.out)); SCREEN 8 (ATRBAS $FA00) A $FF
  gives $FDFC -- not the 8-bit $FAFC nor the 5-bit-masked $FA7C ([AE_xspr3](../../../evidence/AE_xspr3_msx2.out)).
- The base is the ATRBAS cell: ATRBAS := $6E00 in SCREEN 5 gives $6E14 for A 5 (AE_xspr3).
- The sprite size plays no part: A 5 gives $1B14 with RG1SAV bit 1 clear and set (AE_xspr3).
- Out: A kept; DE = 4 x A ($0014, $03FC); BC, IX (the entry address) and IY kept (AE_xspr3).
- F (12 cases): S, P/V and C clear, Z set, then the flags of the 16-bit `ADD HL,DE`: H = the carry out of bit 11
  (never set in the cases), N clear, bits 5 and 3 = those of the result's high byte -- $48 ($1Bxx), $60 ($76xx),
  $68 ($79FC, $6E14, $FDFC) (AE_xspr2, AE_xspr3).

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded).
Measured and removed: CA-01 (the MSX1 rule at $1B00, $7600, $FA00), CA-02 (16-bit, unmasked), CA-03 (the colour
table never returned), CA-05 (the cell, not the mode's default).

| case | inputs | state | what it separates |
|---|---|---|---|
| CA-02b | A $FF | ATRBAS $FF00 | a 16-bit wrap ($02FC; C set as in CALPAT's wrap) |
| CA-04 | A 5 | ACPAGE 1, DPPAGE 2, SCRMOD 5 | ACPAGE added vs not |
| CA-06 | entry F $00 / $FF; AF' BC' DE' HL' garbage | interrupts on / off; the control call | whether entry F's S / P/V survive; alternate registers; the interrupt state |

See also [xspr3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr3_decode.py), [xspr3.asm](../../../probes/bios/spec/xspr3.asm).
