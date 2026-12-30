<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `GETPLT` (sub-ROM $0149) — read a palette entry

`GETPLT` reads one palette colour.

| | |
|---|---|
| **In** | A: the colour, 0 to 15 |
| **Out** | B: red times 16 plus blue; C: green; D: the number of the colour. Interrupts are on |
| **Changed** | AF |
| **Kept** | E, HL |

The VDP can't give its palette back, so the call reads the palette table. The table is in video memory, at a place that depends on the mode ([the list](../concepts/vdp-and-palette.md#the-palette)), on the active page (`ACPAGE`). In SCREEN 0 to 4 a page is 4 KB (SCREEN 0), 8 KB (80 columns) or 16 KB. The mode is that of `SCRMOD`, and in SCREEN 0 `LINLEN` above 40 stands for 80 columns, whatever the VDP shows.

If a program changed the VDP's palette in another way, or drew over the table, the answer is wrong. It is also wrong after [CHGMOD](CHGMOD.md), which doesn't fill in the table of the new mode: use [CHGMDP](CHGMDP.md), or [INIPLT](INIPLT.md) after it.

A number above 15 reads past the table.

This is a call in the sub-ROM: put its address, `$0149`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xplt.out](../../../evidence/AE_trall/xplt.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[SETPLT](SETPLT.md), [INIPLT](INIPLT.md), [RSTPLT](RSTPLT.md);
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xplt.asm](../../../probes/bios/spec/xplt.asm), [evidence/AE_xplt_msx2.out](../../../evidence/AE_xplt_msx2.out), decoded by [xplt_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xplt_decode.py) into [evidence/AE_xplt_msx2_decoded.out](../../../evidence/AE_xplt_msx2_decoded.out)). `[XP n]` = that run's step n (0-59; 17-59 added 2026-11-23, with R#16 and the VDP's VRAM pointer recorded after every step). The three references agree on every step (the SCREEN 0 / 1 tables differ by font data only).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md#the-palette).

#### Interface

- **In:** A, the palette number, 0 to 15 [P A1 GETPLT].
- **Out:** B's high nibble red, B's low nibble blue, C's low nibble green [P A1 GETPLT]. AF and DE
  may change [P A1 GETPLT] (B and C are the outputs).

#### Behaviour

- The source is a copy, since port #2 is write-only [P 4§1.3]; which copy is [A].
- A above 15 is [A]. (C's high nibble and bit 3 of each nibble: Measured, below.)

**Measured** [M] (the same on all three references):
- **GETPLT reads the VRAM table, not the VDP and not a RAM copy**: after the table was overwritten by hand (no call
  in between), GETPLT 5 returned the table's bytes 10 / 11 (B $35, C $3A) [XP 4, 5] -- and the same after RSTPLT
  [XP 7]. The table is the mode's: SCREEN 5 [XP 5], 1 [XP 20], 0 width 40 [XP 25], 0 width 80 [XP 30], 8 [XP 34].
- Entry n is bytes 2n (B: red x 16 + blue) and 2n + 1 (C: green), **unmasked** in both: an all-$FF table gives B
  $FF, C $FF [XP 37], all-$88 gives B $88, C $88 [XP 40]. Two bytes are read: the VRAM pointer after is the
  table + 2n + 3 (2 bytes plus the VDP's read-ahead) [XP 5, 20, 25, 30, 34].
- Out: A = C; **D := A, the palette number** (D entered $00 and $C3, came back $05 [XP 3, 20]); E kept ($00 / $3C
  [XP 3, 20]); F $34 in SCREEN 5 but $30 / $10 / $1C / $3C in SCREEN 1 / 0-40 / 0-80 / 8 [XP 20, 25, 30, 34]: F is
  not a constant of the call.

**Round 2** [M] (2026-12-22, 113 cases over the palette calls, [xplt2.asm](../../../probes/bios/spec/xplt2.asm),
[evidence/AE_xplt2_msx2_decoded.out](../../../evidence/AE_xplt2_msx2_decoded.out); all three references agree in every case):

- The table: $0400 in SCREEN 0 with LINLEN 40 and below, $0F00 with LINLEN 41 and above (LINLEN alone decides, not the mode
  that is set up), $2020 in SCREEN 1 and 3, $1B80 in SCREEN 2 and 4, $7680 in SCREEN 5 and 6, $FA80 in SCREEN 7 and 8.
- SCRMOD picks the table, not the mode the VDP is in. It is in the page **ACPAGE** names, in SCREEN 1 too; DPPAGE does not count.
- Interrupts are on afterwards, also when entered with DI. HL is kept.
- A is not masked: 16 and up read at the table + 2 x A, so past the table ($FF: + $1FE). VRAM and R#16 are not touched.

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded).
"A RAM copy" means the one SETPLT's / RSTPLT's whole-RAM diffs locate (SP-01, RP-01); those run
first, and GETPLT's cases then preset that copy distinct from the VDP, the VRAM table and the
power-on table.

| case | inputs | state | what it separates |
|---|---|---|---|
| GL-03 | A 5 | after a port #2 write only | sees it (impossible unless snooped) vs not |
| GL-07 | — | C, HL, IX, IY, AF' BC' DE' HL', entry F garbage | C's high nibble (decided: the table byte's [XP 37]); D := A, E kept (decided [XP 20]); HL IX IY and the alternates still open |
| GL-08 | A 5 | SCREEN 5, ACPAGE 1, DPPAGE 2, R#2's copy page 3; each page's table distinct | the page read |
| GL-09 | — | interrupts on / off; the control call | the call's interrupt state vs the path's |
| GL-10 | A 5 | a VDP command running (CE = 1) | VRAM read during it vs waits |

### Cases that were answered

| case | inputs | state | what it separates |
|---|---|---|---|
| GL-02 | A 5 | SETPLT 5; then VRAM entry 5 overwritten through the ports | **decided** [XP 2-5]: the VRAM table read live |
| GL-06 | A 5 | table byte with bits 3 / 7 set | **decided** [XP 37, 40]: as stored, unmasked |

The test is `make msx2stage-acceptance`.
