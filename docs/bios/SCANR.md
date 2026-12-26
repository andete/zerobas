<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SCANR` ($012C) — scan right for the PAINT border

> **Spec:** FINAL (2026-11-19), the core rules: the second test-writer review found no new behaviour; the
> separating cases it asked for (run 10) all confirmed the rules. Measured on the VG-8020, alone and with a disk
> interface.

## Summary

`SCANR` is PAINT's right-hand scan along one pixel row (SCREEN 3: block row). From the current
position (CLOC, CMASK) it first skips pixels of the border colour (BDRATR), counting DE down for each
-- and if DE reaches 0 on a border pixel it ends there with HL 0, nothing painted --, then counts the run of non-border pixels to the next border pixel or the row's end. HL returns the
run's length, DE the counted-down skip, CLOC / CMASK the stopping pixel; CSAVEA / CSAVEM ($F942 /
$F944) keep the run's start, and in SCREEN 2 FILNAM+1 ($F867) its length, the K SCANL paints on top of its
own count. In SCREEN 2 it paints the run in ATRBYT when B is not 0; in SCREEN 3 it
always does. A, F and BC are left with working values; interrupts are **on** after.

zerobas does the same (D-SCANSTOP, 2026-11-19: the run counted first, then painted; D-SCANRSAVE,
2026-11-20: the run's start in CSAVEA / CSAVEM -- the RAM interrupt trampoline that sat there went; D-SCANLPAINT,
2026-11-20: SCREEN 2's run length at FILNAM+1).

## The specification

References: the Philips VG-8020's main BIOS, alone (row `N`) and with an NMS 1200 disk interface
(row `D`). Ours: the C-BIOS repack, diskless on row `N`, the disk build on `D`.

**Evidence.** **[XQ rNN]**: case `NN` of the XGFX6 probe, run 10, on row `r`, both rows in
[`evidence/XGFX6_run10.out`](../../evidence/XGFX6_run10.out) (the two rows recorded the same bytes).
**[XK n]**: case `n` of the XSCANK probe (`probes/bios/spec/xscank.asm`), run 3,
[`evidence/XSCANK_run3.out`](../../evidence/XSCANK_run3.out), row `N` only: SCREEN 2 set by CHGMOD, one border
pixel in pixel row 0 at X 8 / 2 / 5, SCANR from X 0 with B 0 and DE 1, then the whole of $F380-$FFFF recorded.
`probes/bios/spec/xgfx6.asm` documents the presets, the case table and the 128-byte record:
- Before each case the probe sets, by hand: the screen-table cells to the published defaults; SCRMOD,
  CLOC, CMASK, ATRBYT ($0C for the scans) and BDRATR to the case's; RG0SAV-RG7SAV to $A5; the 41
  bytes $F92D-$F955 (the graphics work area) to a known pattern; every VRAM byte to ((address low)
  XOR (address high) XOR $5A) OR (address high AND $3C) -- which gives each pixel a colour the rules
  compute; the VDP registers to a preset with the display off. It reads the VDP status last.
- B, DE and HL ($2468 unless named) as the case lists them, C $57, IX $4321, IY $8765 (C, IX, IY
  complemented when bit 2 of the case number is set), A, F and the interrupt state as listed. After
  the call it records every register, the interrupt state (read twice), RG0SAV-RG7SAV, SCRMOD, the
  VDP registers, VRAM's 1 KB block sums and two windows, CLOC, CMASK, ATRBYT, BDRATR and the
  work-area bytes $F92D-$F933, $F942-$F954. FORCLR / BAKCLR / BDRCLR, recorded too, are not preset
  and not compared.
- SCREEN 2 cases start on pixel row Y 50 at X 96-111 (CLOC $0662 / $066A) unless named.
- SCANR: 09-17 (BDRATR 6, $E, 3, $F; B 0 / 1; DE 0, 3, $0100; F $FF and interrupts on), 18-19
  (SCREEN 3, block (24, 20)), 58 (as 18 with F $FF), 59 (SCREEN 3, near the right edge with B 1), 60 (X 254, no border to
  the edge), 61 (HL 0, A 0), 62 (a skip over 4 border pixels with DE 5, B 1).
- From round 7 the probe also sets the alternate registers BC' / DE' / HL' (`altset`, by the case's
  ALT field), the 64 bytes below the call's stack and the 16 from SP up; none of them changed a
  SCANL result (80, 81 and the cut sweep; SCANR and PNTINI cases use ALT 0).
- Run 5-9 cases: SCANR with DE 1 / 2 over 4 border pixels (63, 64), ATRBYT $0E / $03 painting (65,
  66), B $02 / $80 (70, 71), a mid-byte stop with B 1 (77); PNTINI with ATRBYT $00 / $0A / $1A
  (67-69), SCRMOD 0 / 1 (72, 73), SCREEN 3 A $80 (76); SCANL at X 254 with windows on the next
  character row (74), X 105 BDRATR 3 (75), B 2 (78, 79), alternate-register sets 0 and 4 (80, 81).
- A skip that reaches the row's last pixel, still the border's, ends there: HL 0, DE 0, CLOC / CMASK on that pixel, nothing
  painted ([`scankskip_probe.out`](../../evidence/scankskip_probe.out)).
- Run 10: SCANR B 1 (run 8) then SCANR B 0 (run 4) then SCANL -- K is 4 (82-84); SCANR skips with DE
  $0101 (85) and ended by DE 1 with B 1 (86); SCREEN 3 SCANL with a border block to the left (87);
  SCREEN 3 SCANR from an odd block (88). Case numbers are the table's indices (the probe's comments
  give the same).
- SCANL: 20-30 (as SCANR's 09-19), 31-38 (X 96-103, BDRATR 6), 39-43 (X 110, 105, 112, 103, 104 with
  BDRATR 6, $E, 3), 44-47 (DE 1, 8, $FFFF, 0), 48-52 (A 0 / $FF, HL 0 / $FFFF / 3), 53-55 (X 254 and
  248 with BDRATR $D -- runs to X 0 -- and X 0), 56-57 (SCREEN 3, blocks 24 / 25).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/bios/spec/xscanr_rules.py -- do not edit; `python3 tools/spec_rules.py probes/bios/spec/xscanr_rules.py --write` -->

**5 rules; 5 hold on the reference. Of the 790 recorded outputs (each case's cursor, cells, A, table entries ...): 790 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. SCANR ($012C): scan right for the PAINT border

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SR-SCAN** From the pixel at CLOC / CMASK (SCREEN 3: the block), first a skip: while the pixel is BDRATR's colour, count DE down; when that makes it 0 the call ends there -- CLOC / CMASK on that pixel, HL 0, nothing painted or saved (DE 1 stops on the first border pixel, DE 2 on the second) -- otherwise step right (from DE 0 it goes on below 0: 4 border pixels give $FFFC). Then the run: count the pixels that are not BDRATR's, rightwards, to the first that is or to the row's last (X 255 / block 63). HL := that count; DE := the counted-down skip; CLOC / CMASK := the stopping pixel (the row's last if none stopped it). | 56 | ✓ | ✓ |
| **R-SR-PAINT** The run is painted in ATRBYT -- in SCREEN 2 when B is not 0, as NSETCX sets pixels (a whole byte to pattern $00, colour ATRBYT); in SCREEN 3 whatever B is. Nothing else in VRAM changes. | 56 | ✓ | ✓ |
| **R-SR-SAVE** CSAVEA / CSAVEM ($F942 / $F944) := the run's first pixel (kept when the skip ended the call); the rest of the work area recorded ($F92D-$F933, $F945-$F954), ATRBYT and BDRATR are kept. | 56 | ✓ | ✓ |
| **R-SR-K** In SCREEN 2 it keeps the run's length -- HL, 16-bit -- at FILNAM+1 ($F867-$F868), the K that SCANL paints on top of its own count (docs/bios/SCANL.md); runs of 8, 2 and 5 pixels measured. | 3 | ✓ | ✓ |
| **R-SR-KEEP** IX and IY are kept; RG0SAV-RG7SAV, SCRMOD and the VDP registers are kept; interrupts are on after. (A, F and BC are left holding working values: not compared, the group `XR`.) | 56 | ✓ | ✓ |

<!-- RULES END -->

## Differences from the reference

None measured: every rule holds on zerobas.


## On later generations (MSX2, MSX2+)

Measured 2026-11-23 on the HB-F900 and NMS 8250 (MSX2) and the FS-A1WSX (MSX2+): this page's probes through `probes/bios/biosl_run.py --row msx2all` ([evidence/AE_m1on2/xgfx6.out](../../evidence/AE_m1on2/xgfx6.out), [evidence/AE_m1on2/xscank.out](../../evidence/AE_m1on2/xscank.out); xscank's bytes in [evidence/m1on2-triage-vdp.md](../../evidence/m1on2-triage-vdp.md)); every byte that differs from the VG-8020 is triaged in [evidence/m1on2-triage-gfx.md](../../evidence/m1on2-triage-gfx.md).

| rule | MSX2 (HB-F900, NMS 8250) | MSX2+ (FS-A1WSX) |
|---|---|---|
| every rule | holds [M] | holds [M] |

Machine differences, not the call's: the V9938 / V9958 has no R#1 bit 7, so the probe's R#1 preset $80 reads back $00 after every case [M]; the rule's "VDP registers kept" holds for the bits the VDP has.

**On the turbo R** (FS-A1GT / FS-A1ST, measured 2026-11-23, D-TRSPEC): xgfx6 gives the same bytes as on the FS-A1WSX, on both models, and SCANR's HL in xscank is the A1WSX's in all 3 cases; xscank's work-area dump differs only in machine cells -- BUF's boot leftover ("512" on the A1GT, "256" on the A1ST), JIFFY / SCNCNT, $FCB1, SLTTBL's slot-0 entry, $FFF8 and CHGCPU's stack cell $FFFD-$FFFE [M] ([AE_trall/xgfx6.out](../../evidence/AE_trall/xgfx6.out), [AE_trall/xscank.out](../../evidence/AE_trall/xscank.out); overview: [turbor/remeasured.md](../turbor/remeasured.md)).

## Open (not measured)

- **[A]** DE's high byte only $00 / $01; B
  only 0, 1, $02, $80; ATRBYT only $0C, $0E, $03 (the NSETCX step for a byte whose other bits are all
  set never ran in a SCANR); a skip ended by DE in SCREEN 3.
- **[A]** SCRMOD other than 2 and 3; moved tables (only the published defaults); rows other than Y
  50 (SCREEN 2) and block row 20 (SCREEN 3).
- **[A]** Entry with a VDP interrupt pending; the alternate registers and SP;
  the time it takes.
- **[A]** VRAM beyond the block sums and two windows; RAM other than the cells recorded.
- **[A]** The CF-3300 (the second reference).

## Related pages

[PNTINI](PNTINI.md), which sets BDRATR; [SCANR](SCANR.md) / [SCANL](SCANL.md); [NSETCX](NSETCX.md),
whose per-byte rule the painting follows; the other graphics calls in [the index](index.md);
[screen modes](../concepts/screen-modes.md).

## Tests that cover it

**`spec-live`** ([tools/spec_live.py](../../tools/spec_live.py), in every gate): every rule above, run live on zerobas against these cases' measured reference values. It fails if a rule fails that *Differences from the reference* does not name, or a named one holds ([docs/spec-method.md](../spec-method.md) §8).

Also the suites `tools/entry_table.py --bios` lists for $012C.
