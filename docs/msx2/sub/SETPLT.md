<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SETPLT` (sub-ROM $014D) — set a palette entry

`SETPLT` changes one palette colour, as `COLOR=(n,r,g,b)` in BASIC:

```asm
        ld   d,4            ; colour 4
        ld   a,$70          ; red 7, blue 0
        ld   e,3            ; green 3
        ld   ix,$014D       ; SETPLT
        call $015F          ; EXTROM
```

| | |
|---|---|
| **In** | D: the colour, 0 to 15; A: red times 16 plus blue; E: green. Each is 0 to 7 |
| **Out** | nothing. Interrupts are on |
| **Changed** | A |
| **Kept** | F, BC, DE, HL |

The colour also goes to the palette table, so that [GETPLT](GETPLT.md) and [RSTPLT](RSTPLT.md) know it. The table is in video memory, at a place that depends on the mode ([the list](../concepts/vdp-and-palette.md#the-palette)), on the active page (`ACPAGE`). In SCREEN 0 to 4 a page is 4 KB (SCREEN 0), 8 KB (80 columns) or 16 KB. The mode is that of `SCRMOD`, and in SCREEN 0 `LINLEN` above 40 stands for 80 columns, whatever the VDP shows.

A number above 15 is not refused: the VDP uses its low four bits, but the bytes in video memory end up past the table.

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xplt.out](../../../evidence/AE_trall/xplt.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[GETPLT](GETPLT.md), [INIPLT](INIPLT.md), [RSTPLT](RSTPLT.md);
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xplt.asm](../../../probes/bios/spec/xplt.asm), [evidence/AE_xplt_msx2.out](../../../evidence/AE_xplt_msx2.out), decoded by [xplt_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xplt_decode.py) into [evidence/AE_xplt_msx2_decoded.out](../../../evidence/AE_xplt_msx2_decoded.out)). `[XP n]` = that run's step n (0-59; 17-59 added 2026-11-23, with R#16 and the VDP's VRAM pointer recorded after every step). The three references agree on every step (the SCREEN 0 / 1 tables differ by font data only).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md#the-palette).

#### Interface

- **In:** D, the palette number, 0 to 15; A's high nibble red, A's low nibble blue; E's low nibble
  green [P A1 SETPLT].
- **Out:** none. Only AF changes [P A1 SETPLT].

#### Behaviour

- P#D := the colour [P A1 SETPLT]; through R#16 and port #2 [P 4§2.1.2 for the port; that the call
  uses it is A].
- The VRAM table or a RAM copy updated too, D above 15, the nibbles' bit 3, E's high nibble, SCREEN
  8 (BASIC's `COLOR=` does nothing there [P 2§2.2]), and R#16 afterwards are [A].

**Measured** [M] (the same on all three references; D 5, A $73, E $04):
- SETPLT writes the VDP's palette register AND the mode's VRAM table entry (bytes 10 / 11 := $73 / $04): SCREEN 5
  [XP 2, 54], 8 (which shows no palette) [XP 16], 1 [XP 21], 0 width 40 [XP 26]. In SCREEN 5 the other five places
  (preset to the pattern) were left [XP 53-59]; the VRAM pointer after is the table + 12 (2 bytes at 10 / 11)
  [XP 2, 54].
- GETPLT reads that table entry live, not a RAM copy SETPLT keeps: a hand write after SETPLT is what GETPLT returns
  [XP 2-5].
- R#16 is D + 1 (6) after the call [XP 2, 16, 21, 26, 54].
- Out: A = E, F $03, B $5A and C kept (our inputs), D, E kept.

**Round 2** [M] (2026-12-22, 113 cases over the palette calls, [xplt2.asm](../../../probes/bios/spec/xplt2.asm),
[evidence/AE_xplt2_msx2_decoded.out](../../../evidence/AE_xplt2_msx2_decoded.out); all three references agree in every case):

- The table: $0400 in SCREEN 0 with LINLEN 40 and below, $0F00 with LINLEN 41 and above (LINLEN alone decides, not the mode
  that is set up), $2020 in SCREEN 1 and 3, $1B80 in SCREEN 2 and 4, $7680 in SCREEN 5 and 6, $FA80 in SCREEN 7 and 8.
- SCRMOD picks the table, not the mode the VDP is in. It is in the page **ACPAGE** names, in SCREEN 1 too; DPPAGE does not count.
- Interrupts are on afterwards, also when entered with DI. HL is kept.
- D is not masked for VRAM: 16 and up write at the table + 2 x D, past the table. The VDP register is D's low four bits;
  R#16 is the next one after, 0 after register 15.
- A and E go to VRAM as given ($FF / $FF stored as $FF / $FF). F is kept.

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded)
(palette snapshot, port $99 / $9A log, the whole of RAM and the six table places diffed).

| case | inputs | state | what it separates |
|---|---|---|---|
| SP-01 | D 0, 7, 15; A $5A, E $03 | — | the VDP gets red 5 / blue 2 / green 3 (A's nibble order); any RAM copy written (the diff) |
| SP-07 | D 7 | SCREEN 5, ACPAGE 1, DPPAGE 2, R#2's copy page 3; each page's table distinct | the page's table |
| SP-08 | D 7; D 15 | R#16 preset 3 | R#16 left at D + 1 (measured for D 5, R#16 $00 before [XP 1-2, 15-16, 20-21, 25-26, 53-54]) vs restored; D 15's wrap still open |
| SP-09 | — | BC, DE, HL, IX, IY, AF' BC' DE' HL', entry F garbage; interrupts on / off; the control call | registers kept; the call's interrupt state vs the path's |
| SP-10 | D 7 | a VDP command running (CE = 1) | VRAM written during it vs waits |

### Cases that were answered

| case | inputs | state | what it separates |
|---|---|---|---|
| SP-03 | D 7, then VRAM entry 7 overwritten through the ports, then GETPLT 7 | — | **decided** for entry 5 [XP 2-5]: GETPLT reads VRAM live |
| SP-06 | D 7 | SCREEN 8 | **decided** for D 5 [XP 16]: VDP and table both written |

The test is `make msx2stage-acceptance`.
