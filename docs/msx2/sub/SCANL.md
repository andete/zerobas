<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SCANL` (sub-ROM $00C5) — scan left for the PAINT border, and paint

> **Spec:** DRAFT 1 (2026-11-23): MEASURED on the HB-F900, NMS 8250 and FS-A1WSX ([xsubscan.asm](../../../probes/bios/spec/xsubscan.asm), [evidence/AE_xsubscan_msx2.out](../../../evidence/AE_xsubscan_msx2.out); [xsubscan2.asm](../../../probes/bios/spec/xsubscan2.asm), [evidence/AE_xsubscan2_msx2.out](../../../evidence/AE_xsubscan2_msx2.out), decoded by [xsubscan2_decode.py](../../../evidence/xsubscan2_decode.py) into [AE_xsubscan2_msx2_decoded.out](../../../evidence/AE_xsubscan2_msx2_decoded.out)).
> Goldfish pass 1 (test writer) 2026-11-23: 7 findings, 4 measured, 0 moved to open.

## Summary

`SCANL` is the sub-ROM's counterpart of the main ROM's [SCANL](../../bios/SCANL.md) ($012F), PAINT's left-hand
scan. In SCREEN 5-8, from the pixel left of the current position it finds the border to the left with the
VDP's SRCH command, then fills from the pixel after the border rightwards up to (not including) the start in ATRBYT by
one command, unless all of it has that colour already. C says whether it painted. SCREEN 2-4 follow the same rules
pixel by pixel on the multicolour grid. The MSX1 call's join with the run the last [SCANR](SCANR.md) found is in none
of these modes.

## The specification

**Interface.**
- No published entry at $00C5 [P TH A1 SUB-ROM, by absence]; the entry is callable [M xsubscan, SCREEN 8].
- In: CLOC / CMASK, BRDATR ($FCB2, [P TH A4]), ATRBYT; B and DE are not read [M, see Measured]. Out: HL the count,
  DE and CLOC the leftmost painted X, CMASK the Y; the run painted in ATRBYT [M].
- There is no join with SCANR's run: SCANL right after SCANR paints only its own pixels, in SCREEN 8 and SCREEN 2 [M C
  36, 49].
- The scan by SRCH, the paint by HMMV [M, the port log; the commands P TH 4 §6.5.4, §6.5.10]; HMMV takes no logical
  operation, so LOGOPR plays no part in SCREEN 8 [the command's definition, P; SL-07 open].

**Measured** [M] (the same on all three references; SCREEN 8, line 50 $00 with the border $0F at X 30 and 100
unless named, the start (60, 50) set by MAPXYC, ATRBYT $05, CSAVEA / CSAVEM preset to $1357 / $2468 in xsubscan2; every
OUT to $99 / $9B logged in xsubscan2):
- **The run.** It paints X 31-59 -- the start pixel NOT included -- between the border (30) and the start, and returns
  HL 29 (the run), CLOC 31 (the leftmost painted pixel) / CMASK 50, DE 31 [M xsubscan op 2; xsubscan2 case 11].
  CSAVEA / CSAVEM keep the markers $1357 / $2468 [M xsubscan2 cases 10, 11, 13, 15]. Interrupts ON.
- **B and DE are not read**: B 0 and 1 give the same result, and DE $5A5A in still comes back 31 [M xsubscan2 cases 11,
  15].
- **The stop is BRDATR only.** A $07 pixel at X 45 is painted over; on a line of $07 the run 31-59 is painted the same
  [M xsubscan2 cases 10, 13].
- **The commands, and the direction** [M xsubscan2 cases 10, 11, 13, 15, the logs]: a SRCH from (start X - 1, Y) for
  BRDATR with ARG $04 (leftwards, EQ clear), S#8 / S#9 read; a SRCH from the same pixel for ATRBYT with ARG $06
  (leftwards, EQ set), S#8 / S#9 read; then **HMMV with DX = the border + 1 (31), NX 29, NY 1, CLR = ATRBYT, ARG $00:
  the paint runs RIGHTWARDS** from the leftmost pixel. Each command after a wait for CE.

**Measured** [M] (the same on all three references). `C n` = [xsubscan3.asm](../../../probes/bios/spec/xsubscan3.asm) case n
([evidence/AE_xsubscan3_msx2_decoded.out](../../../evidence/AE_xsubscan3_msx2_decoded.out)):
- **An already painted run is not painted again:** the second SRCH looks for a pixel that is not ATRBYT, and when there
  is none before the run's left end no paint command is sent [M C 26, 32]. One such pixel is enough to paint all of
  the run [M C 27-30].
- **C = $FF when it painted, $00 when it did not** [M C 26-40].
- **The edge.** With no border pixel to the left the run goes down to X 0 and CLOC = DE = 0 [M C 31, 34, 40]. If all
  of that is ATRBYT, DE comes back $0054, not 0 [M C 32]; CLOC is 0. With the start at X 0 nothing is sent to the VDP:
  HL 0, DE and the cells kept [M C 33, 52]. A border pixel right beside the start: HL 0, CLOC and DE = the start
  [M C 35].
- **The page** is ACPAGE [M C 37, 39, 40]; **the paint command** is HMMV ($C0) in SCREEN 8, LMMV ($80) in SCREEN 5 and 7
  [M C 27, 39, 40]; LOGOPR plays no part in SCREEN 8 [M C 37].
- **SCREEN 2 and 4** use the multicolour grid [M C 48-51, 54, 55]: each pixel that is not ATRBYT is read, changed and
  written back; C = $01 if any was, else $00; DE is kept; CLOC / CMASK end on the leftmost pixel of the run.
- **Scratch:** A, F and B.

**The main ROM's entry** ($012F) does the same in SCREEN 5-8, on all three references: the same registers, cells and
commands in all 48 cases, and B is not read there either: B 0, "do not paint" on an MSX1, paints
([xmscan.asm](../../../probes/bios/spec/xmscan.asm), [evidence/AE_xmscan_msx2_decoded.out](../../../evidence/AE_xmscan_msx2_decoded.out)).
C-BIOS's forwards to the sub-ROM and gives the same.

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

## Differences from the reference

None measured beyond scratch registers: C-BIOS's MSX2 / MSX2+ builds (the subject, cbios/src/sub.asm) send the VDP the
same bytes and return the same C, DE, HL and cells in all 58 cases of xsubscan3, on all three rows
([evidence/AE_xsubscan3_msx2.out](../../../evidence/AE_xsubscan3_msx2.out); gated by `make msx2stage-acceptance`). In
xsubscan and xsubscan2 A and F differ, and the number of busy-wait polls.

**Unusual positions and pages** [M] ([evidence/cursorcalls_probe.out](../../../evidence/cursorcalls_probe.out), NMS 8250 and FS-A1WX): below SCREEN 5 the pixels are read and
written as the sub-ROM's READC and SETC do it: on page ACPAGE, READC with the low 14 bits of CLOC and SETC with all 16, and any
CMASK is taken as it is. C-BIOS gives the same in all of these cases.

## On the turbo R

Measured 2026-11-23 (D-TRSPEC) on the FS-A1GT / FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models [M] ([AE_trall/xsubscan.out](../../../evidence/AE_trall/xsubscan.out), [AE_trall/xsubscan2.out](../../../evidence/AE_trall/xsubscan2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Open (not measured)

The sets [PG], [LG], [LN], [MD] and [SN] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| SL-06 | — | BRDATR vs ATRBYT vs $F3F3 as the border; a non-border non-zero pixel in the run | the border cell (SCREEN 8: $07 pixels are painted over -- not "non-zero" or "not the start colour") | S8 part | S8 part | S8 part |
| SL-07 | — | [LG] | LOGOPR applied | — | — | — |
| SL-09 | — | S#8 / S#9, R#44 garbage | SRCH used vs CPU scan (SCREEN 8: SRCH, port log) | S8: SRCH | S8: SRCH | S8: SRCH |
| SL-11 | garbage in all registers; DI / EI | SCREEN 5 | registers left; interrupts after | — | — | — |
| SL-12 | — | SCRMOD 2, 3, 4 with [MD]; 6, 7, 8; 10-12 (FS-A1WSX only) | per-mode colour width; the MSX1 rules; the YJK modes | — | — | — |
| SL-13 | — | SCREEN 2 with R#25 CMD set and clear | SRCH outside 5-8 on the V9958 -- per machine (on the V9938 there is no R#25: the MSX2 rows are the baseline) | — | — | — |
| SL-14 | — | a long LMMV running at entry; [SN] | waits for CE; S#2 on return; command residue and count; the paint direction (SCREEN 8: SRCH x 2 + HMMV rightwards from the border + 1) | S8: count, direction | S8: count, direction | S8: count, direction |

## Related pages

[The concept page](../concepts/graphics-cursor.md); the MSX1 [SCANL](../../bios/SCANL.md);
[SCANR](SCANR.md), [SETC](SETC.md).

## Tests that cover it

`make msx2stage-acceptance` (xsubscan, xsubscan2, xsubscan3, xmscan, xsc10).
