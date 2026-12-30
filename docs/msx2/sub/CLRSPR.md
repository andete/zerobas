<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CLRSPR` (sub-ROM $00F5) — clear all sprites

`CLRSPR` clears all sprites: empty patterns, and all 32 sprites below the screen.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF, BC, E, HL |
| **Uses** | `SCRMOD` (`$FCAF`), `PATBAS` (`$F926`), `ATRBAS` (`$F928`); `FORCLR` (`$F3E9`): the colour the sprites get; `RG1SAV` (`$F3E0`) bit 1: the size; `ACPAGE` (`$FAF6`): the page that the tables are on |

Sprite n gets pattern n, so with sprites of 16 by 16 the byte in the table is 4 times n. Y becomes 209 in SCREEN 1 to 3 and 217 in SCREEN 4 and up; X stays as it was. In SCREEN 4 and up the colour table of the sprites is filled too.

In SCREEN 0, which has no sprites, the MSX2 machines still write to video memory. The MSX2+ doesn't.

This is a call in the sub-ROM: put its address, `$00F5`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## Related pages

[CALPAT](CALPAT.md), [CALATR](CALATR.md), [GSPSIZ](GSPSIZ.md), which compute from the same cells;
the MSX1 call [CLRSPR $0069](../../bios/CLRSPR.md);
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xspr2.asm](../../../probes/bios/spec/xspr2.asm), [evidence/AE_xspr2_msx2.out](../../../evidence/AE_xspr2_msx2.out), decoded by [xspr2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr2_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts — sprite modes 1 and 2, the colour table, the cells, the sub-ROM calling convention,
the recording: [vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** SCRMOD ($FCAF), the screen mode [P A1 CLRSPR]. Besides it the call reads RG1SAV bit 1 (the size),
  FORCLR, PATBAS and ATRBAS [M, below].
- **Out:** none; any register may change [P A1 CLRSPR]; the measured values are below.

#### Behaviour

- The sprite patterns := null (zero bytes) [P A1 CLRSPR]; each plane's pattern number := its plane number
  [P A1 CLRSPR]; each sprite's colour := the foreground colour [P A1 CLRSPR]; Y := 217 [P A1 CLRSPR]. 217 is
  not a stop value in either mode (208 in mode 1, 216 in mode 2 [P 4§5.2.2, 4§5.3.2]).
- VDP registers written (R#1, R#8 bit 1), and the interrupt state on return, are [A] (CS-13, CS-17).

**Measured** [M] (the same on all three references; SCREEN 1 = sprite mode 1, SCREEN 5 = mode 2; 8 x 8 and
16 x 16):

- Patterns: the 2048 bytes from PATBAS := $00, in both modes and both sizes; the 256 bytes after them are not zeroed
  (SCREEN 5) ([AE_xspr3](../../../evidence/AE_xspr3_msx2.out)).
- Attributes, all 32 planes: Y := $D1 (mode 1) / $D9 (mode 2); X LEFT as it was; the pattern number n (8 x 8) or
  4n (16 x 16: plane 31 gets $7C); byte 3 := FORCLR, the whole byte, in both modes -- FORCLR $0F, $0A and $FF
  give $0F, $0A, $FF (AE_xspr3; planes 0-3 also in [AE_xspr2](../../../evidence/AE_xspr2_msx2.out)). In
  mode 2 the attribute's unused fourth byte is therefore written too.
- The mode-2 colour table (ATRBAS - $200): every byte of planes 0, 1 and 31 := FORCLR, the whole byte -- the
  preset $E7 (EC, CC, IC set) is overwritten, and FORCLR $FF writes $FF (AE_xspr3). Planes 2-30 were not read
  (CS-05b). In mode 1 the 512 bytes below ATRBAS are not written (planes 0, 1, 31's positions keep $E7).
- The tables come from the PATBAS / ATRBAS cells, not the mode's defaults: with PATBAS / ATRBAS := $3000 / $2800
  (SCREEN 1) and $6000 / $6E00 (SCREEN 5) the moved tables are cleared and written (AE_xspr3). Whether the
  default tables are also written is [A] (CS-11b).
- The size is RG1SAV's bit 1, not the VDP's R#1: with R#1 written through port $99 to the opposite size, the
  pattern numbers follow RG1SAV (AE_xspr3).
- Out: A $40, F $00 in every case; HL = ATRBAS + $80 (mode 1) / ATRBAS - $200 (mode 2), following the moved cell
  ($1B80, $2880; $7400, $6C00); BC = $0020 (mode 1, 8 x 8), $0080 (mode 1, 16 x 16), $0000 (mode 2); D kept, E =
  FORCLR; IX (the entry address) and IY kept (AE_xspr2, AE_xspr3).

**Round 4** [M] (2026-12-22, 58 cases over the sub-ROM's and the main ROM's entry,
[xclrspr.asm](../../../probes/bios/spec/xclrspr.asm), [evidence/AE_xclrspr_msx2_decoded.out](../../../evidence/AE_xclrspr_msx2_decoded.out)):

- All 512 bytes of the mode-2 colour table := FORCLR, the whole byte.
- SCRMOD alone picks the sprite mode: 1-3 mode 1, 4 and up mode 2, 9 too. The register copies do not count.
- SCREEN 0: the MSX2 machines write the patterns and the mode-1 attributes. The FS-A1WSX leaves VRAM alone.
- The tables follow ACPAGE, in SCREEN 1 too, and are not cut to 14 bits (ATRBAS $C000, and $3F80 across $4000).
- R#1 := RG1SAV, in SCREEN 0 of the FS-A1WSX too. R#8 is not changed.
- Interrupts on after a DI and after an EI entry. A $40, F $00 in every case.
- The main ROM's entry gives the same.

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded).
Every case presets the pattern area (2048 bytes from PATBAS and 256 bytes beyond), the attribute
table and the colour table with address-dependent garbage, reads all of them back in full (all 128 attribute
bytes, all 512 colour-table bytes), and sets FORCLR / RG1SAV / SCRMOD as shown. Measured and removed: CS-01, CS-02,
CS-03a/b/c (the span; n vs 4n; the colour table's 16 bytes for planes 0, 1, 31), CS-04, CS-05 (EC / CC / IC
overwritten, for planes 0, 1, 31), CS-08 (RG1SAV vs R#1),
CS-11 (the cells, for the moved tables), CS-12 (FORCLR whole, in SCREEN 1 alone and SCREEN 5).

| case | inputs | state | what it separates |
|---|---|---|---|
| CS-10 | SCRMOD 5, 7 | ACPAGE 1, DPPAGE 2, R#14 preset 6 | tables of page 0 vs active vs display page |
| CS-11b | SCRMOD 5 | ATRBAS / PATBAS moved; the DEFAULT tables preset and read; RG5SAV, $FFEA (R#11), RG6SAV left at the defaults | the cells only vs the default tables written as well; the cells vs the register copies |
| CS-13 | SCRMOD 5 | R#8 bit 1 set; RG1SAV ≠ R#1 | R#1 := RG1SAV (MSX1) still; R#8 touched |
| CS-14 | SCRMOD 6, 7 | default tables | the 512-wide modes place the tables as A5 says |
| CS-15 | SCRMOD 10-12 | FS-A1WSX only | sprite mode 2 tables in the MSX2+ modes |
| CS-16 | — | a VDP command running (CE = 1) | waits vs writes VRAM during it |
| CS-17 | all registers incl. AF' BC' DE' HL' IX IY garbage | interrupts on / off; the control call | registers kept; the call's interrupt state vs the path's |

The test is `make msx2stage-acceptance`.

See also [xspr3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xspr3_decode.py), [xspr3.asm](../../../probes/bios/spec/xspr3.asm).
