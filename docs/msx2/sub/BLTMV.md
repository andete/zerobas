<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `BLTMV` (sub-ROM $0199) — copy a VRAM rectangle to an array in RAM

`BLTMV` copies a rectangle from the screen to an array in memory, as `COPY (x,y)-(x,y) TO A%` in BASIC.

| | |
|---|---|
| **In** | HL: `$F562`, where the parameters are |
| **Out** | carry: clear. The copy is finished, and interrupts are on |
| **Changed** | AF, BC, DE, HL and IX |

| address | name | |
|---|---|---|
| `$F562`, `$F564` | SX, SY | the source |
| `$F566` | DPTR | the address of the array |
| `$F56A`, `$F56C` | NX, NY | the width and height |
| `$F56F` | ARG | the direction, as VDP register 45: bit 2 left, bit 3 up, 0 for right and down. All other bits 0 |

Each is a word, except ARG. An array starts with the width and the height, a word each. The dots follow without gaps, also between the rows: 2 in a byte in SCREEN 5 and 7, 4 in SCREEN 6, 1 in SCREEN 8. Y counts through all pages: page 1 starts at 256. 

A rectangle over the right edge isn't refused: the dots that are on the screen are stored without gaps, and the last one is repeated for those that are missing. Don't give a width or height of 0: that did not come back on the original machines.

Nothing is written past the end of the array, and the screen doesn't change. Keep the array at `$8000` and up: page 1 was not tried.

This is a call in the sub-ROM: put its address, `$0199`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None in the array. F returns another value, apart from the carry.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models except VDP S#2, which the probe reads at a random moment (timing) ([AE_trall/xsubblt.out](../../../evidence/AE_trall/xsubblt.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[BLTVM](BLTVM.md) (the inverse), [BLTVV](BLTVV.md), [BLTDV](BLTDV.md);
[block-transfer.md](../concepts/block-transfer.md).

## How it was measured

> **Spec:** DRAFT 1

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubblt.asm](../../../probes/bios/spec/xsubblt.asm), [evidence/AE_xsubblt_msx2.out](../../../evidence/AE_xsubblt_msx2.out), decoded by [xsubblt_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubblt_decode.py)). `[B n]` = that run's case n (cases 6-13 added by; every case records S#2 as the debugger reads it right after the call returns, before the probe's own wait for the engine). Every reading below is the same on all three references.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

The parameter block, the array format and the recording:
[block-transfer.md](../concepts/block-transfer.md).

#### Interface

- **In:** HL = $F562; SX, SY, DPTR (the destination in RAM), NX, NY, CDUMMY (not required), ARG
  in the block [P A3 §2]. LOGOP is not listed [P A3 §2].
- **Out:** carry reset [P A3 §2]. Any register may change [P A3 §2].

#### Behaviour

- The array is written to DPTR [P A3 §2]; that it begins with the 4-byte header is the array
  format [P A3 §2], and that BLTMV writes that header itself is [A].
- VRAM left unchanged, the bytes written past the array's end, ARG's direction, the edge, and what
  a value at $F570 does are [A].

**Measured** [M] (SCREEN 8): the array at DPTR is NX (2 bytes), NY (2 bytes), then the NX x NY dots row by row
((8, 8) 8 x 4 -> $0008 $0004 + 32 bytes) [M B 3, 10, 13]; **nothing written in the 60 bytes past it** ($EE preset
over $D224-$D25F, all kept) [M B 10]; the 16 x 6 VRAM window round the source ((4, 7)-(19, 12)) unchanged [M B 11]
(the rest of VRAM was not read); the block left as given; A $00, F $44; CE = 0 on return; interrupts ON on return,
entered with DI, through EXTROM and through SUBROM [M B 3, 10, 11, 13].

`V n` = [xsubbmv.asm](../../../probes/bios/spec/xsubbmv.asm) case n, the same on all three references
([evidence/AE_xsubbmv_msx2_decoded.out](../../../evidence/AE_xsubbmv_msx2_decoded.out)):
- **The packing.** The dots follow each other without a gap, the first in a byte's highest bits, 2 a byte in SCREEN 5
  and 7, 4 in SCREEN 6, 1 in SCREEN 8: a row does not start on a new byte (7 x 3 in SCREEN 5 is 11 bytes, in SCREEN 6
  it is 6) [M V 0-7]. **The rest of the last byte is 0** [M V 1-3, 5-7, 17]. Nothing is written past it [M V 0-25].
- **The source** may start at any dot [M V 8-10]. ARG's DIX and DIY give the order of the dots, right to left and
  bottom to top [M V 11-13]; bits 0, 1 and 6 change nothing [M V 15].
- **LOGOP** is not applied [M V 14], and **the page** is SY's own: ACPAGE is not added [M V 16].
- **The edges.** The call always writes NX x NY dots. Where the VDP stops a row at the screen's left or right edge it
  goes on with the next row, and stops for good above row 0; the dots missing at the end are **the last dot repeated**
  [M V 19-21, 23]. Row 212 and below are read as any other [M V 22]. NX 257 in SCREEN 5 is not refused [M V 24].
- The block is left as given; the carry, set on entry, is reset [M V 0-25].
- With NX 0 or NY 0 the probe did not finish on the references: what they do is not known.

### Open (not measured)

Recording as in [block-transfer.md](../concepts/block-transfer.md#how-every-blt-case-is-recorded)
(whole VRAM diffed: the call must not write it), plus RAM at DPTR and 32 bytes beyond.
MV-08 (SCREEN 8: a byte per dot) is measured (B 3, 10).

| case | inputs | state | what it separates |
|---|---|---|---|
| MV-03 | $F570 = $13, $40 | — | ignored (as listed) vs applied |
| MV-04b | ARG bit 4 (MXS), bits 0 / 1 / 6 / 7 | — | source in expansion RAM; other bits ignored |
| MV-05 | SY 200 + NY 100; SY 1000 + NY 50; SY 500 + NY 50 in SCREEN 7 / 8 | ACPAGE 1, DPPAGE 2 | source page crossing (absolute vs page-relative); the VRAM end |
| MV-05b | SX 600, SY 1100 | SCREEN 5 | range check vs the VDP's masking |
| MV-06 | NX 0, NY 0 (separately) | — | carry; header written |
| MV-09 | then BLTVM of the result | — | the round trip is exact |
| MV-10 | — | the block $F55E-$F572 preset to garbage | which fields the call writes back |
| MV-11 | HL ≠ $F562, a block at HL differing in every byte | — | HL read vs fixed |
| MV-12 | — | SCREEN 1, 4; FS-A1WSX SCREEN 10-12 | refused vs run |
| MV-13 | — | a command running at entry (CE = 1) | waits vs overrides |
| MV-14 | — | entry F carry set; interrupts on / off; the control call | carry reset; the call's interrupt state vs the path's |

The runs of C-BIOS: [AE_xsubbmv_msx2.out](../../../evidence/AE_xsubbmv_msx2.out).

The test is `make msx2stage-acceptance`.
