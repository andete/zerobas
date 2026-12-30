<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `RSTPLT` (sub-ROM $0145) — load the palette from VRAM

`RSTPLT` sets the 16 palette colours from the table in video memory, as `COLOR=RESTORE` in BASIC. Use it after loading a picture that was saved with its palette.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF, BC, D |
| **Kept** | E, HL |

The table is in video memory, at a place that depends on the mode ([the list](../concepts/vdp-and-palette.md#the-palette)), on the active page (`ACPAGE`). In SCREEN 0 to 4 a page is 4 KB (SCREEN 0), 8 KB (80 columns) or 16 KB. The mode is that of `SCRMOD`, and in SCREEN 0 `LINLEN` above 40 stands for 80 columns, whatever the VDP shows. [CHGMOD](CHGMOD.md) doesn't fill in the table of the new mode.

It is 32 bytes: for each colour red times 16 plus blue, and then green.

This is a call in the sub-ROM: put its address, `$0145`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xplt.out](../../../evidence/AE_trall/xplt.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[INIPLT](INIPLT.md), [GETPLT](GETPLT.md), [SETPLT](SETPLT.md);
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xplt.asm](../../../probes/bios/spec/xplt.asm), [evidence/AE_xplt_msx2.out](../../../evidence/AE_xplt_msx2.out), decoded by [xplt_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xplt_decode.py) into [evidence/AE_xplt_msx2_decoded.out](../../../evidence/AE_xplt_msx2_decoded.out)). `[XP n]` = that run's step n (0-59; 17-59 added 2026-11-23, with R#16 and the VDP's VRAM pointer recorded after every step). The three references agree on every step (the SCREEN 0 / 1 tables differ by font data only).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md#the-palette).

#### Interface

- **In:** none (the VRAM palette table) [P A1 RSTPLT]. **Out:** none. AF, BC and DE may change
  [P A1 RSTPLT].

#### Behaviour

- The palette := the VRAM palette table [P A1 RSTPLT, 2§2.2 COLOR=RESTORE].
- Which table (one of six places [P A5]; the page; SCREEN 0's two places), the layout read, the bits
  of each value that reach the VDP, and SCREEN 8 are [A].
- Whether a RAM copy of the palette (one GETPLT could read) is updated too is [A].

**Measured** [M] (the same on all three references):
- RSTPLT loads the VDP's 16 palette registers from the mode's VRAM table, entry n from bytes 2n / 2n + 1 (a pattern
  written into the table by hand came out in the VDP's palette, masked to the VDP's 3-bit fields): SCREEN 5
  [XP 6], 1 [XP 19], 0 width 40 [XP 24], 0 width 80 [XP 29], 8 [XP 33] (so SCREEN 8 is not skipped).
- **It reads exactly 32 bytes:** the VDP's VRAM pointer after the call is the table + 33 in every mode -- 32 bytes
  plus the VDP's one-byte read-ahead (GETPLT's 2-byte read leaves + 2n + 3 the same way) [XP 6, 19, 24, 29, 33,
  38]. A on return is byte 31, the last byte read ($9E of the pattern, $FF of an all-$FF table) [XP 6, 38].
- Bits 3 / 7 of the table bytes do not reach the palette: an all-$FF table gives 7 / 7 / 7 in every entry
  [XP 38]; whether the call masks them or the VDP drops them needs the port $9A log (RP-02).
- R#16 is 0 after the call and the palette comes out in order although R#16 was 6 before [XP 5, 6].
- Out: F $44, B $00, C $10, D := $00 (entered $00 and $C3 [XP 6, 19]), E kept ($00 / $3C [XP 6, 19]).

**Round 2** [M] (2026-12-22, 113 cases over the palette calls, [xplt2.asm](../../../probes/bios/spec/xplt2.asm),
[evidence/AE_xplt2_msx2_decoded.out](../../../evidence/AE_xplt2_msx2_decoded.out); all three references agree in every case):

- The table: $0400 in SCREEN 0 with LINLEN 40 and below, $0F00 with LINLEN 41 and above (LINLEN alone decides, not the mode
  that is set up), $2020 in SCREEN 1 and 3, $1B80 in SCREEN 2 and 4, $7680 in SCREEN 5 and 6, $FA80 in SCREEN 7 and 8.
- SCRMOD picks the table, not the mode the VDP is in. It is in the page **ACPAGE** names, in SCREEN 1 too; DPPAGE does not count.
- Interrupts are on afterwards, also when entered with DI. HL is kept.
- VRAM is not written.

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded)
(palette snapshot, port $9A log, whole-RAM diff — the diff locates any RAM copy).

| case | inputs | state | what it separates |
|---|---|---|---|
| RP-02 | — | table bytes with bit 3 / bit 7 set | masked by the call (the port $9A bytes) vs passed and dropped by the VDP |
| RP-04 | — | SCREEN 5, ACPAGE 1, DPPAGE 2, R#2's copy showing page 3; each page's table distinct | page 0 vs active vs DPPAGE vs the displayed page |
| RP-08 | — | interrupts on / off; HL IX IY AF' BC' DE' HL' garbage; the control call | the call's interrupt state vs the path's; registers kept (D / E decided [XP 19]: D := 0, E kept) |
| RP-09 | — | FS-A1WSX SCREEN 10-12 | the place in the MSX2+ modes |
| RP-10 | — | a VDP command running (CE = 1) | VRAM read during it vs waits |

### Cases that were answered

| case | inputs | state | what it separates |
|---|---|---|---|
| RP-03 | — | 48-byte area: bytes 32-47 distinct | **decided** [XP 6, 19, 24, 29, 33]: 32 bytes (the VRAM pointer; A = byte 31) |
| RP-05 | — | RSTPLT; then the VRAM table overwritten through the ports; then GETPLT of each entry | **decided** for entry 5 [XP 4, 5, 6, 7]: GETPLT reads VRAM live, before and after RSTPLT |
| RP-06 | — | SCREEN 8 | **decided** [XP 33]: the palette is loaded from $FA80 |
| RP-07 | — | R#16 preset 9 | **decided** with R#16 6 before [XP 5, 6]: from P#0, R#16 0 after |

The test is `make msx2stage-acceptance`.
