<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `INIPLT` (sub-ROM $0141) — set the power-on palette

`INIPLT` puts the 16 palette colours back to those of power-on, as `COLOR=NEW` in BASIC.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF, B, DE |
| **Kept** | C, HL |

The colours also go to the palette table, so that [GETPLT](GETPLT.md) can read them. The table is in video memory, at a place that depends on the mode ([the list](../concepts/vdp-and-palette.md#the-palette)), on the active page (`ACPAGE`). In SCREEN 0 to 4 a page is 4 KB (SCREEN 0), 8 KB (80 columns) or 16 KB. The mode is that of `SCRMOD`, and in SCREEN 0 `LINLEN` above 40 stands for 80 columns, whatever the VDP shows.

This is a call in the sub-ROM: put its address, `$0141`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xplt.out](../../../evidence/AE_trall/xplt.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[RSTPLT](RSTPLT.md), [GETPLT](GETPLT.md), [SETPLT](SETPLT.md);
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xplt.asm](../../../probes/bios/spec/xplt.asm), [evidence/AE_xplt_msx2.out](../../../evidence/AE_xplt_msx2.out), decoded by [xplt_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xplt_decode.py) into [evidence/AE_xplt_msx2_decoded.out](../../../evidence/AE_xplt_msx2_decoded.out)). `[XP n]` = that run's step n (0-59; 17-59 added 2026-11-23, with R#16 and the VDP's VRAM pointer recorded after every step). The three references agree on every step (the SCREEN 0 / 1 tables differ by font data only).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts — the palette, the port, the power-on table, the six VRAM palette-table places:
[vdp-and-palette.md](../concepts/vdp-and-palette.md#the-palette).

#### Interface

- **In:** none [P A1 INIPLT]. **Out:** none. AF, BC and DE may change [P A1 INIPLT].

#### Behaviour

- The palette is initialised and "the current palette is saved in VRAM" [P A1 INIPLT]. The initial
  values are Table 2.5's [P 2§2.2] (BASIC's `COLOR=NEW`) except entry 11 (Measured, below).
- Which palette ends up in VRAM — the new (power-on) one, or the one the VDP held before — is [A]:
  the VDP's palette cannot be read by the CPU [P 4§1.3], so "save the old one" would need a copy.
- The VRAM place (one of six [P A5]; the call's choice when SCRMOD and the mode copies disagree,
  and in SCREEN 5-8 with ACPAGE ≠ 0), the 48-byte layout, and whether SCREEN 8 is skipped are [A].
- R#16 afterwards, VDP registers, and the interrupt state are [A].

**Measured** [M] (the same on all three references):
- INIPLT writes the power-on palette to the VDP AND to the mode's VRAM table, 32 bytes -- 16 entries x 2 (byte 0:
  red x 16 + blue, byte 1: green), the VDP's own layout:
  `0000 0000 1106 3307 1701 2703 5101 2706 7101 7303 6106 6406 1104 6502 5505 7707` [XP 1, 9, 11, 13, 15, 47].
  **The power-on palette is the same on the HB-F900, NMS 8250 and FS-A1WSX**, and equals Table 2.5 [P 2§2.2]
  except entry 11: `6406` = red 6, **blue 4**, green 6, where the table prints blue 3.
- VRAM gets the NEW (power-on) palette, not the one the VDP held: before step 9 the VDP held RSTPLT's pattern
  palette [XP 7, 8], and the table got the power-on values [XP 9].
- Only bytes 0-31 of the mode's table are written: bytes 32-47 kept their preset ($55 [XP 1], the pattern's
  $A3-$EE [XP 47]); in SCREEN 5 the other five places ($0400, $0F00, $2020, $1B80, $FA80, preset to the pattern)
  were left [XP 41-52]. The VDP's VRAM pointer ends at the table + 32 [XP 1, 47].
- The table is the mode's: $7680 (SCREEN 5), $2020 (1), $0400 (0, width 40), $0F00 (0, width 80), $FA80 (8); SCREEN 8
  is not skipped [XP 15].
- R#16 is 0 after the call, and the palette comes out in order although R#16 was $0F before [XP 0, 1]: all 16
  written from P#0.
- Out: A $07, F $11, B $00, C kept, D $10, E $07.

**Round 2** [M] (2026-12-22, 113 cases over the palette calls, [xplt2.asm](../../../probes/bios/spec/xplt2.asm),
[evidence/AE_xplt2_msx2_decoded.out](../../../evidence/AE_xplt2_msx2_decoded.out); all three references agree in every case):

- The table: $0400 in SCREEN 0 with LINLEN 40 and below, $0F00 with LINLEN 41 and above (LINLEN alone decides, not the mode
  that is set up), $2020 in SCREEN 1 and 3, $1B80 in SCREEN 2 and 4, $7680 in SCREEN 5 and 6, $FA80 in SCREEN 7 and 8.
- SCRMOD picks the table, not the mode the VDP is in. It is in the page **ACPAGE** names, in SCREEN 1 too; DPPAGE does not count.
- Interrupts are on afterwards, also when entered with DI. HL is kept.

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded)
(the palette by snapshot, port $9A writes logged, the whole of RAM diffed). Each case presets
distinct palettes: one in the VDP (port #2), a different one at each of the six table places (and
each page's copy of the SCREEN 5-8 places), and VRAM round them with address-dependent garbage.

| case | inputs | state | what it separates |
|---|---|---|---|
| IP-04 | — | SCREEN 5, ACPAGE 1, DPPAGE 2, R#2's copy showing page 3 | the table in page 0 vs active vs DPPAGE vs the displayed page |
| IP-09 | — | R#8 bit 5 (colour 0 solid) set | R#8 untouched |
| IP-10 | — | interrupts on / off; HL IX IY AF' BC' DE' HL' garbage; the control call | the call's interrupt state vs the path's; registers kept |
| IP-11 | — | each machine, expected value open per machine | **decided** [XP 1]: the same on all three; Table 2.5 except entry 11's blue (4, not 3) |
| IP-12 | — | FS-A1WSX SCREEN 10-12 | the table place in the MSX2+ modes |
| IP-13 | — | a VDP command running (CE = 1) | VRAM written during it vs waits |
| IP-14 | — | a palette RAM copy found by the diff in SETPLT's cases | INIPLT refreshes it vs not |

### Cases that were answered

| case | inputs | state | what it separates |
|---|---|---|---|
| IP-02 | — | VDP palette ≠ VRAM table | **decided** [XP 9]: VRAM gets the power-on palette |
| IP-05 | — | SCREEN 8 | **decided** [XP 15]: palette set and VRAM ($FA80) written |
| IP-07 | — | 48-byte table area garbage | **decided** [XP 1, 47]: 32 bytes, the VDP's layout |
| IP-08 | — | R#16 preset 7 | **decided** with R#16 $0F before [XP 0, 1]: from P#0, R#16 0 after |

The test is `make msx2stage-acceptance`.
