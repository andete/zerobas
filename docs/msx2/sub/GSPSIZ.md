<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `GSPSIZ` (sub-ROM $0101) — the current sprite size

`GSPSIZ` gives the size of a sprite pattern.

| | |
|---|---|
| **In** | nothing |
| **Out** | A: 8, or 32 for sprites of 16 by 16; carry: set for 32 |
| **Changed** | F |
| **Kept** | all other registers |
| **Uses** | `RG1SAV` (`$F3E0`) bit 1: the size |

The size is in bytes. Magnified sprites have the same number of bytes. It is the same as the main ROM's [GSPSIZ](../../bios/GSPSIZ.md).

This is a call in the sub-ROM: put its address, `$0101`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xspr2.out](../../../evidence/AE_trall/xspr2.out), [AE_trall/xspr3.out](../../../evidence/AE_trall/xspr3.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[CALPAT](CALPAT.md), [CALATR](CALATR.md), [CLRSPR](CLRSPR.md); the MSX1 call
[GSPSIZ $008A](../../bios/GSPSIZ.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xspr2.asm](../../../probes/bios/spec/xspr2.asm), [evidence/AE_xspr2_msx2.out](../../../evidence/AE_xspr2_msx2.out), decoded by [xspr2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr2_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** none [P A1 GSPSIZ]. The source of the size is RG1SAV bit 1 [M, below; P 4§5.2.2 for R#1's bit].
- **Out:** A, the sprite size; carry set only for 16 x 16 [P A1 GSPSIZ]. Only AF changes [P A1 GSPSIZ;
  M for BC, DE, HL, IX, IY].

#### Behaviour

**Measured** [M] (the same on all three references, SCREEN 1 and 5):

- A = the pattern's size in BYTES, $08 for 8 x 8 and $20 for 16 x 16 (not the pixel size 8 / 16), carry set for
  16 x 16 ([AE_xspr2](../../../evidence/AE_xspr2_msx2.out)).
- The size is RG1SAV's bit 1, not the VDP's R#1: with R#1 written through port $99 to the opposite size, A follows
  RG1SAV ([AE_xspr3](../../../evidence/AE_xspr3_msx2.out)).
- Magnification (RG1SAV bit 0) is ignored: RG1SAV $61 gives $08, $63 gives $20 (AE_xspr3).
- The sprite mode plays no part (SCREEN 1 and 5 give the same) (AE_xspr2).
- F = $48 (8 x 8) / $49 (16 x 16): Z and bit 3 set, S / H / P/V / N / bit 5 clear, C = the size (8 cases)
  (AE_xspr2, AE_xspr3).
- BC, DE, HL, IX (the entry address) and IY kept; RG1SAV not written (AE_xspr2, AE_xspr3).

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded).
Because this call is the other pages' control, its own register and interrupt results are
measured first. Measured and removed: GS-01 (A 8 / 32; bit 0 ignored), GS-02 (RG1SAV vs R#1), GS-03 (the sprite
mode).

| case | inputs | state | what it separates |
|---|---|---|---|
| GS-02b | — | RG1SAV's size bit and another RAM copy of R#1 (none is known; CHGMOD's own cache, if any) disagree | RG1SAV vs another RAM cell |
| GS-04 | entry F $00 / $FF; AF' BC' DE' HL' garbage | interrupts on / off | whether F's Z / bit 3 are constants or survive from entry (every case was entered with the same F); the alternate registers; the EXTROM path's interrupt state |

See also [xspr3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr3_decode.py), [xspr3.asm](../../../probes/bios/spec/xspr3.asm).
