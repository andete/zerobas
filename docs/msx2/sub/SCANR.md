<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SCANR` (sub-ROM $00C1) — colour a line to the right, for PAINT

`SCANR` colours a line to the right, from the current position up to the border colour. `PAINT` uses it.

| | |
|---|---|
| **In** | the current position; DE: how far it may look for a start: 1 when the first dot has to be free, one more for each dot of the border colour that it may skip |
| **Out** | HL: the number of dots; C: 0 when all of them had the colour of `ATRBYT` already. DE: what is left of the count. Interrupts are on |
| **Changed** | AF, B, `CLOC` and `CMASK` |
| **Uses** | `CLOC` (`$F92A`) and `CMASK` (`$F92C`): the position, as [MAPXYC](MAPXYC.md) sets it; `BRDATR` (`$FCB2`): the border colour; `ATRBYT` (`$F3F2`): the colour to fill with; `ACPAGE` (`$FAF6`): the page |

It first skips dots of the border colour. If that uses up the count in DE, HL is 0 and in SCREEN 5 to 8 nothing changes. X plus DE must stay below 65536: a DE of `$FFFF` finds nothing at all.

Otherwise HL is the length of the line, also when it had the right colour already; only C tells that. The start of the line is in `CSAVEA` and `CSAVEM` (`$F942`, `$F944`). The position ends on the border, or on the last dot of the row when there is no border.

Only as many bits of `BRDATR` count as a dot has: 2 in SCREEN 6, 4 in SCREEN 5 and 7. In SCREEN 3 the whole byte is compared, so a border colour above 15 is never found ([measured](../../../evidence/msx2calls_probe.out)).

In SCREEN 2 to 4 it works on the blocks of SCREEN 3. The handbook doesn't list this entry.

This is a call in the sub-ROM: put its address, `$00C1`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None in the result and in what is sent to the VDP. A and F return other values.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xsubscan.out](../../../evidence/AE_trall/xsubscan.out), [AE_trall/xsubscan2.out](../../../evidence/AE_trall/xsubscan2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The concept page](../concepts/graphics-cursor.md); the MSX1 [SCANR](../../bios/SCANR.md) and
[PNTINI](../../bios/PNTINI.md); [SCANL](SCANL.md), [READC](READC.md), [SETC](SETC.md).

## How it was measured

> **Spec:** DRAFT 1

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubscan.asm](../../../probes/bios/spec/xsubscan.asm), [evidence/AE_xsubscan_msx2.out](../../../evidence/AE_xsubscan_msx2.out); [xsubscan2.asm](../../../probes/bios/spec/xsubscan2.asm), [evidence/AE_xsubscan2_msx2.out](../../../evidence/AE_xsubscan2_msx2.out), decoded by [xsubscan2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubscan2_decode.py) into [AE_xsubscan2_msx2_decoded.out](../../../evidence/AE_xsubscan2_msx2_decoded.out)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- No published entry at $00C1 [P TH A1 SUB-ROM, by absence]; the entry is callable [M xsubscan, SCREEN 8].
- In: CLOC / CMASK (the start, as MAPXYC leaves them), DE (the skip count), the border colour BRDATR ($FCB2: "the
  border colour used by PAINT" [P TH A4]), ATRBYT ($F3F2); B is NOT read [M, see Measured]. Out: HL the run's length,
  DE the counted-down skip, CLOC / CMASK the stopping pixel, CSAVEA ($F942) the run's start X and $F944 (CSAVEM) its Y
  [M]; [P TH A4] calls CSAVEA / CSAVEM a reservation area.
- The scan: SRCH [M, the port log; the command P TH 4 §6.5.10]. The paint: HMMV [M; the command P TH 4 §6.5.4],
  which takes no logical operation, so LOGOPR plays no part in SCREEN 8 [the command's definition, P; SR-06 open].
- The right edge: X 255 (SCREEN 5 / 8) or 511 (6 / 7) [M]; interrupts on after [M].

**Measured** [M] (the same on all three references; SCREEN 8, line 50 $00 with the border $0F at X 30 and 100
unless named, the start (60, 50) set by MAPXYC, ATRBYT $05, CSAVEA / CSAVEM preset to $1357 / $2468 in xsubscan2;
every OUT to $99 / $9B logged in xsubscan2):
- **The run.** With DE 1 it paints X 60-99 -- the start pixel included, up to the border -- and returns HL 40 (the
  run), CLOC 100 / CMASK 50 (the border pixel), DE 1, CSAVEA 60, $F944 50 ($F945 kept) [M xsubscan op 3; xsubscan2
  case 1]. Interrupts ON [M every case].
- **B is not read**: B 0, 1 and $80 give the same run, HL and paint [M xsubscan2 cases 0-2].
- **The stop is BRDATR only.** A $07 pixel at X 80 inside the run is painted over (the run still ends at 100, HL
  40); a line of $07 is painted from 60 to 99 like a line of $00 [M xsubscan2 cases 9, 12].
- **The skip.** Starting on 3 border pixels (X 60-62): with DE 4 it paints X 63-99 and returns HL 37, DE 1 (4 - 3),
  CSAVEA 63, CLOC 100 [M xsubscan2 case 5]. With DE 3 or 2 it returns HL 0, DE 0, CLOC / CMASK and CSAVEA / CSAVEM
  unchanged, nothing painted [M cases 3, 4]; so does DE 0 on one border pixel [M case 14] and DE 0 on none [M xsubscan
  op 0]. With no border pixel at the start, DE 2, $7FFF and $8000 paint the run and come back unchanged [M xsubscan2
  cases 6-8] -- DE is not signed -- while DE $FFFF returns at once with DE 0 [M xsubscan op 4]. The rule:
  return (HL 0, DE 0) when DE <= the number of border pixels skipped, or when start X + DE passes 65535; otherwise
  DE -= the number skipped [M C 13-16: from X 60 DE $FFC4 returns at once and $FFC3 runs; from X 0 DE $FFFF runs].
- **The commands** [M xsubscan2, the logs]: a SRCH from the start (R#32-R#35 = CLOC, CMASK) for BRDATR with ARG $02
  (EQ set, rightwards), then S#8 / S#9 read; if the skip did not exhaust DE, a SRCH for BRDATR with ARG $00 (EQ clear)
  from the first non-border pixel, S#8 / S#9 read; a SRCH for ATRBYT with ARG $02 from the same pixel, S#8 / S#9 read;
  then HMMV with DX / DY = the first non-border pixel, NX = the run, NY 1, CLR = ATRBYT, ARG $00 (the paint runs
  rightwards); each command after a wait for CE. The third SRCH decides whether to paint (C 0-8 below).

**Measured** [M] (the same on all three references). `C n` = [xsubscan3.asm](../../../probes/bios/spec/xsubscan3.asm) case n
([evidence/AE_xsubscan3_msx2_decoded.out](../../../evidence/AE_xsubscan3_msx2_decoded.out)):
- **An already painted run is not painted again.** The third SRCH looks for a pixel that is not ATRBYT; when there is
  none before the run's end, no paint command is sent [M C 0, 7, 17]. One such pixel anywhere in the run is enough to
  paint all of it [M C 1-4]. HL, DE and the cells are the same either way.
- **C = $FF when it painted, $00 when it did not** (nothing to paint, or no run) [M C 0-25].
- **The edge.** With no border pixel to the right the run includes the row's last pixel and CLOC is that pixel: X 255
  [M C 6-8, 11], 511 in SCREEN 6 [M C 23]. A border pixel at X 255 ends the run at 254 with CLOC 255 [M C 10]. When
  the skip reaches the edge: HL 0, DE 0, the cells kept [M C 9, 12].
- **The page** is ACPAGE, for the scans and the paint [M C 18, 21, 25].
- **The paint command** is HMMV ($C0) in SCREEN 8 and LMMV ($80) in SCREEN 5-7, so odd ends are exact; LOGOPR plays no
  part in either [M C 19, 21-25, 53].
- **SCREEN 2, 3 and 4** use the multicolour grid (64 blocks a row, CLOC / CMASK as [MAPXYC](MAPXYC.md) leaves them)
  [M C 41-47, 56, 57]: each border pixel skipped counts DE down first, so DE 0 becomes $FFFF and goes on [M C 57], where
  SCREEN 8 returns; the call ends with HL 0 when DE reaches 0 [M C 43] or, with DE 0, at the row's end [M C 56], CLOC
  then being the last pixel looked at. In the run each pixel that is not ATRBYT is read, changed and written back;
  C = $01 if any was, else $00 [M C 41, 45].
- **Scratch:** A, F and B. DE and HL are results.

**The main ROM's entry** ($012C) does the same in SCREEN 5-8, on all three references: the same registers, cells and
commands in all 48 cases, and B is not read there either: B 0, "do not paint" on an MSX1, paints
([xmscan.asm](../../../probes/bios/spec/xmscan.asm), [evidence/AE_xmscan_msx2_decoded.out](../../../evidence/AE_xmscan_msx2_decoded.out)).
C-BIOS's forwards to the sub-ROM and gives the same.

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

### Open (not measured)

The sets [PG], [LG], [LN], [MD] and [SN] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| SR-05 | B 1 | BRDATR 9 vs ATRBYT 9 vs $F3F3 9 (one at a time); a non-border non-zero pixel in the run | which cell is the border (SCREEN 8: a $07 pixel in the run, and a run of $07, are painted over -- the stop is not "non-zero" or "not the start colour") | S8 part | S8 part | S8 part |
| SR-08 | B 1 | S#8 / S#9 garbage, R#44 garbage | SRCH used vs CPU scan (SCREEN 8: SRCH, port log) | S8: SRCH | S8: SRCH | S8: SRCH |
| SR-11 | garbage in all registers; DI / EI | SCREEN 5 | registers left; interrupts after | — | — | — |
| SR-12 | — | SCRMOD 2, 3, 4 with [MD]; 10-12 (FS-A1WSX only) | the MSX1 rules through the sub-ROM; the YJK modes | — | — | — |
| SR-13 | B 1 | SCREEN 2 with R#25 CMD set and clear | SRCH outside 5-8 on the V9958 -- per machine (on the V9938 there is no R#25: the MSX2 rows are the baseline) | — | — | — |
| SR-14 | B 1 | a long LMMV running at entry; [SN] | waits for CE; S#2 on return; command residue and count (SCREEN 8: SRCH x 3 + HMMV, a CE wait before each) | S8: count | S8: count | S8: count |
| SR-15 | B 1 | [SN] whole-RAM diff | every cell written: the run's start (CSAVEA / CSAVEM?) and length (the cell SCANL's join reads) | — | — | — |

**Unusual positions and pages** [M] ([evidence/cursorcalls_probe.out](../../../evidence/cursorcalls_probe.out), NMS 8250 and FS-A1WX): below SCREEN 5 the pixels are read and
written as the sub-ROM's READC and SETC do it: on page ACPAGE, READC with the low 14 bits of CLOC and SETC with all 16, and any
CMASK is taken as it is.
A start past the right edge (SCREEN 5 to 8) with no border pixel after it gives a negative length in HL, and nothing is painted. C-BIOS gives the same in all of these cases.

The runs of C-BIOS: [AE_xsubscan3_msx2.out](../../../evidence/AE_xsubscan3_msx2.out).

The test is `make msx2stage-acceptance`.
