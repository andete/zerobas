<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `INITXT` ($006C) — set up the 40-column text screen (SCREEN 0)

`INITXT` sets up SCREEN 0, the text screen of up to 40 columns.

| | |
|---|---|
| **In** | nothing |
| **Uses** | `LINL40` (`$F3AE`): the width; `TXTNAM` to `TXTPAT` (`$F3B3`-`$F3BB`): where the tables go in VRAM; `FORCLR`, `BAKCLR`: the colours; `CGPNT` (`$F91F`): the font; `CNSDFG`: whether the function keys are shown |

It programs the video chip, copies the font to VRAM, clears the screen, puts the cursor at the top left and draws the function keys when they are on, on row
`CRTCNT`. [INIT32](INIT32.md) does the same for SCREEN 1. Its rules are on this page too: it also fills the colour table and takes the 32 sprites off the screen.

Neither checks the width or `CRTCNT`. A width of 0, or function keys on a row that is not on the screen, writes in other parts of VRAM.

## Differences from the reference

- The font is C-BIOS's own, so the shapes of the characters differ (rule R-I-FONT).
- With the function keys on, unusual settings give another picture: `CRTCNT` 30 (rule R-I-KEYS) and the widths 0, 1, 80 and 255 (rules R-I-W0, R-I-KEYEDGE, R-I-EDGE4)
  (D-INITEDGES).

## The font

INITXT, INIT32 and CHGMOD 0 and 1 copy **2048 bytes from the font at CGPNT** ($F91F the slot, $F920 the address) to the pattern
table. CGPNT may point into any slot and page: a cartridge and RAM in page 3 were measured, at $4400, $4481 and $D000, and
RAM in page 0, at $1BBF ([font_ram.bas](../../probes/basic/answers/font_ram.bas)). So a
program can install its own font once, and it stays through mode changes. CHGMOD 2 loads no font (VG-8020, NMS 8250,
HB-F900 and FS-A1WSX: [xfont.asm](../../probes/bios/spec/xfont.asm),
[evidence/AE_xfont_msx1.out](../../evidence/AE_xfont_msx1.out), [evidence/AE_xfont_msx2.out](../../evidence/AE_xfont_msx2.out)).
zerobas gives the same results in every case.

The font goes in **after the names are cleared and the function-key line is drawn**, so it stays whole when a program lets the
tables overlap. In SCREEN 1 the sprite attributes come after it on the MSX1, and first of all on the MSX2 and up:

| | SCREEN 0 | SCREEN 1 |
|---|---|---|
| MSX1 (VG-8020, CF-3300) | names, key line, font | colours, names, key line, font, sprite attributes |
| MSX2 and up (NMS 8250, FS-A1WX, FS-A1GT) | names, key line, font | sprite attributes, colours, names, key line, font |

The display stays off until all of it is written ([modeorder_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/modeorder_probe.py),
[fontorder_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fontorder_probe.py)).

## On later generations (MSX2, MSX2+)

From the MSX2 on, the call waits until the VDP has just finished a picture, and comes back at that moment ([measured](../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second. On an MSX1 it does not wait.

The same cases on the Sony HB-F900 and Philips NMS 8250 (MSX2) and the Panasonic FS-A1WSX (MSX2+): [evidence/AE_m1on2/xinit.out](../../evidence/AE_m1on2/xinit.out), [evidence/AE_m1on2/xinit3.out](../../evidence/AE_m1on2/xinit3.out), [evidence/AE_m1on2/xinit4.out](../../evidence/AE_m1on2/xinit4.out), [evidence/AE_m1on2/b1text.out](../../evidence/AE_m1on2/b1text.out); triage: [evidence/m1on2-triage-vdp.md](../../evidence/m1on2-triage-vdp.md) (xinit3 and xinit4 were read after it, with an H.KEYI guard in the probe: see R-I-R0).

| rule | MSX2 (HB-F900, NMS 8250) | MSX2+ (FS-A1WSX) |
|---|---|---|
| **R-I-R0** | R0 = the copy AND $F1 -- bits 7-4 and 0 kept ($A5 gives A1, $5A 50, $FE F0, $20 20); a copy with bit 4 set turns the line interrupt on and nothing acknowledges it: RG0SAV $1A hangs the NMS 8250, $4A does not | the same |
| **R-I-REGS-TXT** | R1 = (the copy AND $07) OR $70 -- bit 7 cleared, bit 5 set ($A5 gives 75, $5A 72); R3, R5 and R6 are not written (the copies stay as found); R2 / R4 as stated; R7 from FORCLR AND 15 and BAKCLR AND 15 ($3A / $C5 give A5) | the same |
| **R-I-REGS-32** | R1 = (the copy AND $07) OR $60 ($A5 gives 65, $5A 62); R2-R7 as stated | the same |
| **R-I-COL32** | the colour bytes are (FORCLR AND 15)·16 OR (BAKCLR AND 15): $3A / $C5 give $A5, not $E5 | the same |
| **R-I-READBACK** | INITXT writes TXTCOL := $0800 (from $0000 and from $2000); INIT32 stores FORCLR AND 15 ($CA becomes $0A) | the same |
| **R-I-CLEAR**, **R-I-KEYEDGE**, **R-I-EDGE4** | INITXT with LINL40 41, 80 or 255 sets up 80-column text (R0 bit 2 set, R2 $03, R3 $27, R4 $02), so the 40-column rows and sums read differ; INIT32 at width 255: row 13 as stated, the name table's sum $6820, not $5F05 | the same |
| **R-I-W0** | width 0 with the key line on: the two rows read are spaces, not 0 / $FF pairs, and the name-table sums differ (INITXT $6552, INIT32 $57BB) | the same |
| **R-I-KEYS** | the key line's cells hold; INITXT's colour / attribute sums are R-I-NOCOL-TXT's reading, INIT32's with FORCLR $3A R-I-COL32's, width 41 R-I-CLEAR's | the same |
| **R-I-ATR-TXT**, **R-I-NOCOL-TXT** | not decided: the probe reads at R3's / R5's base, which this INITXT does not write | the same |
| **R-I-VRAM** | holds, except with the copies $5A (XJ 00-01): the whole-VRAM sum is 7521 lower; not separated | the same |
| every other rule | holds | holds |

Machine differences, not the call's: the HB-F900 and FS-A1WSX carry the Japanese font (R-I-FONT's sum differs there; the NMS 8250 holds it); the HB-F900 and FS-A1WSX boot with BDRCLR 7 and LINL40 39 (the NMS 8250, like the VG-8020, 4 and 37) ([b1text](../../evidence/AE_m1on2/b1text.out)); the V9938 holds other register bits than the TMS9918 (R#1 has no bit 7, the 4 / 16 KB bit: the preset $C0 reads $40; R#0 keeps $7E, R#2 $7F, R#4 and R#6 $3F, R#5 all 8) and has 128 KB of VRAM.


**On the turbo R** (FS-A1GT and FS-A1ST, which agree: [AE_trall/xinit.out](../../evidence/AE_trall/xinit.out), [AE_trall/xinit3.out](../../evidence/AE_trall/xinit3.out), [AE_trall/xinit4.out](../../evidence/AE_trall/xinit4.out); this page's rules run on that capture by [trnew_recheck.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/trnew_recheck.py): [AE_trnew_recheck.out](../../evidence/AE_trnew_recheck.out); overview: [turbor/remeasured.md](../turbor/remeasured.md)):

- Every rule's cells as in the FS-A1WSX's column above, except the function-key line at out-of-range widths with the key line on:
  - INIT32 at width 255: row 13 holds "key0" at column 18 but not "key1" at column 34, which every earlier machine writes; the name table's sum is $5849, the A1WSX's $6AD1 (XI 39, XJ4 20).
  - INITXT at width 255 (80-column text): the cells read agree, but the whole-VRAM sum is $2CF1, the A1WSX's $3F79 -- the same deficit, $1288, as INIT32's, so most likely the same missing labels; not separated (XJ4 18) for the sum, [P] for the cause.
  - Width 0: the name table's sum differs -- INITXT $6595 (A1WSX $6683), INIT32 $5290 ($59BC) -- while the rows read agree (XI 01, 23, XJ4 16, 19). The pattern-table sums agree everywhere.

## Not measured

- The real VDP registers. They are write-only from the Z80, so only their RAM copies are
  recorded; reading them needs an emulator-side dump.
- The registers and flags on return; the interrupt state; whether a hook is called.
- The key line with a key HELD (SHIFT: the VG-8020 should then show keys 6–10).
- Key labels holding control characters (DSPFNK's page measures them for DSPFNK:
  [DSPFNK.md](DSPFNK.md) R-K-LABELS); a label exactly as long as the slot.
- Width 0 with the key line on: its whole-VRAM sum, and INIT32's colour table, are not
  reproducible on the reference (declared UNSTABLE); where the off-screen writes land; the name
  table's rows other than 13 and 24 (only those two are read).
- Widths 80 and 255 with the key line on: where the cells land and what they hold (only
  sums and row 13 are read); width 255 read as the formula mod 256 (row 14 would separate it); other
  key-on widths past the columns (INITXT 42–79, 81–254; INIT32 34–254).
- The edge widths and CRTCNT 0 / 30 with a second VRAM garbage value (only $5A); entries from
  SCREEN 2 / display off reach the call with the case's register copies, not SCREEN 2's (the
  probe overwrites RG0SAV..RG7SAV after the mode switch).
- FNKSTR read back
  only as a sum; a label with a 0 inside it ("ab\0cd"); INIT32 one width past the screen (33) as a
  formula case; VRAM "as found" checked by 16-bit sums.
- The low byte of TXTCOL / TXTATR for INITXT ($1234 / $3456 do not separate it); screen-table
  cells at $4000 and above; FORCLR with bit 6 / 7 set for INITXT's R7; OLDSCR's entry value; CRTCNT
  1–12 and above 30; VRAM garbage other than $5A outside the key-line cases.
- Where exactly the off-screen key line lands for CRTCNT 0 / 30 (the whole-VRAM sum shows one
  key line outside the name table; its address is not read).
- Entering from SCREEN 3, and from a table layout that overlaps itself.
- INIT32's sprite pattern table: not read.
- The work-area cells NAMBAS / CGPBAS / PATBAS / ATRBAS ($F922–$F929) and STATFL: not
  recorded (CLS and DSPFNK use the base the call set up, docs/bios/CLS.md).
- Where width 41's extra 0 cell lands; CRTCNT 25–29 (rows on the tail / sprite table);
  where the width-0 key line's cells go (only sums and three rows are read).

## How it was measured

> **Spec:** FINAL (2026-11-18)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in
all of them. The results are the reference's first, then zerobas's.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/bios/spec/xinit_rules.py -- do not edit; `python3 tools/spec_rules.py probes/bios/spec/xinit_rules.py --write` -->

**24 rules; 24 hold on the reference. Of the 21746 recorded outputs (each case's cursor, cells, A, table entries ...): 21681 read by a rule's check, 65 declared NOT evidence (below), 0 unread.**

#### 1. INITXT ($006C): 40-column text (SCREEN 0)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-I-REGS-TXT** R1..R7 (their copies RG1SAV..RG7SAV) are computed, never left as found: R1 = (the copy AND $A7) OR $50 -- bits 7, 5, 2, 1, 0 kept, bits 6 and 4 set, bit 3 cleared ($A5 gives F5, $A7 F7, $5A 52; each bit alone by XINIT4's walking copies, bit 1 included; from RG1SAV, not RG0SAV); R2 / R3 / R4 / R5 / R6 from TXTNAM / TXTCOL / TXTCGP / TXTATR / TXTPAT (moved: 04 48 05 68 07); R7 = (FORCLR·16) OR BAKCLR in 8 bits ($3A, $C5 gives E5, not the sum's 65; the border colour is not used). | 66 | ✓ | ✓ |
| **R-I-TAIL-TXT** The 64 bytes after the 960 name cells are left as found, at widths 1 to 255 (41, 80, 255 included) -- not at width 0 with the key line on, which writes them (R-I-W0). | 64 | ✓ | ✓ |
| **R-I-ATR-TXT** No sprite attribute table is written: moved (TXTATR $3456), the 128 bytes at R5's base are left as found. | 4 | ✓ | ✓ |
| **R-I-NOCOL-TXT** INITXT writes no colour table: moved out of every other table (TXTCOL $2000) its 32 bytes stay $5A; at the default TXTCOL 0 they are the name table's first row (spaces), and TXTATR $1800's 128 bytes stay $5A. | 30 | ✓ | ✓ |

#### 2. INIT32 ($006F): 32-column text (SCREEN 1)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-I-REGS-32** R1 = (the copy AND $A7) OR $40 -- bit 6 set, bits 4 and 3 cleared ($A5 gives E5, $A7 E7, $5A 42); R2..R6 from T32NAM / T32COL / T32CGP / T32ATR / T32PAT (moved: 07 BF 06 3F 01); R7 = BDRCLR as it is ($F9 stays F9). | 62 | ✓ | ✓ |
| **R-I-COL32** The colour table's 32 bytes all become (FORCLR·16) OR BAKCLR in 8 bits (their sum read). | 60 | ✓ | ✓ |
| **R-I-SPR32** The sprite attribute table (32 entries at T32ATR) is written: each entry Y = 209 ($D1, the sprite is off screen), X left as found, the pattern = the sprite's number -- times 4 when R1's size bit is set (copies $5A / $A7: 16 × 16 sprites) -- the colour = FORCLR as it is ($3A stays 3A). Read byte for byte in entries 0 and 1 (the 8 cells after the name table, default tables) and as the sum for all 32; the rest of the 1 KB name block is left as found. | 60 | ✓ | ✓ |

#### 3. Both

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-I-R0** R0 (RG0SAV) keeps only bit 0 (external video) of the copy: $A5 / $A7 give 01, $5A (M3 and bits 3, 4, 6 set) gives 00 -- pinned bit by bit by XINIT4's walking copies ($01, $02, $04, $20, $80 and their complements), with RG0SAV and RG1SAV given different values: R0 reads RG0SAV. | 128 | ✓ | ✓ |
| **R-I-MODE** SCRMOD and OLDSCR become 0 (INITXT) / 1 (INIT32), also from SCREEN 2. | 128 | ✓ | ✓ |
| **R-I-LINLEN** LINLEN becomes LINL40 (INITXT) / LINL32 (INIT32) AS IT IS: 0, 1, 80, 255 included -- no validation; the other call's cell (77) is not used. | 128 | ✓ | ✓ |
| **R-I-HOME** The cursor goes home: CSRX 1, CSRY 1. | 128 | ✓ | ✓ |
| **R-I-CRTCNT** CRTCNT is NOT written, and not clamped: 13, 24, 20, 0 and 30 all stay, key line on or off. | 128 | ✓ | ✓ |
| **R-I-CNSDFG** CNSDFG becomes 255 when it was non-zero (1, 2, $80, $FF), 0 when it was 0. | 128 | ✓ | ✓ |
| **R-I-LT** LINTTB becomes 24, 23, …, 1 down the rows. | 128 | ✓ | ✓ |
| **R-I-KEYPLACE** Where the key line goes, as a formula (XINIT3 pins it on widths no other case has: INITXT 33–35, INIT32 2 / 10 / 20 / 27; XINIT4 adds INITXT 39, INIT32 24 / 19): on row CRTCNT (13, 20 or 24), within the width's span from the left margin (columns − width + 1) ÷ 2; label k (k = 0..4, the FIRST five keys) from column margin + k × slot, slot = (width + 1) ÷ 5, cut to slot − 1 cells (width 2: none). Every other row is spaces. For widths up to the screen's columns only: one past (INITXT 41) leaves an extra 0 cell (R-I-KEYS' cells). | 54 | ✓ | ✓ |
| **R-I-KEYOUT** With CRTCNT 0 or 30 (off the screen's rows) the key line is still drawn, somewhere OUTSIDE the name table: every row of the name table reads spaces, and the whole-VRAM sum holds exactly one more key line (INIT32 30: in the 256 bytes after the name table; the address itself is not read). | 4 | ✓ | ✓ |
| **R-I-READBACK** The call changes none of its inputs: LINL40 / LINL32 (the other call's cell keeps its 77), FORCLR / BAKCLR / BDRCLR, the ten screen-table cells, FNKSTR. | 66 | ✓ | ✓ |
| **R-I-VRAM** Nothing else in VRAM is written: the whole 16 KB less the name, pattern, colour (INIT32) and sprite attribute (INIT32) tables stays as found -- INITXT writes no colour and no sprite table -- except, with CRTCNT 0 or 30, the one key line drawn off the screen's rows (R-I-KEYOUT). | 61 | ✓ | ✓ |
| **R-I-EDGE4** The key line at the edge widths, with the whole VRAM read (XINIT4): widths 80 and 255 write only inside the name table (the whole-VRAM sum moves exactly as the name table's). Every cell read and every table sum as the reference's (widths 80 / 255: INITXT's name table moves +231 / −253, INIT32's −251 at 255). Width 0: R-I-W0. | 3 | ✓ | ✗ 3: XJ4 17, XJ4 18, XJ4 20 |
| **R-I-W0** Width 0 with the key line on: the name table is NOT cleared to spaces -- the two rows read hold 0 and $FF pairs, and its sum (INITXT 582, INIT32 54388; the 64-byte tail 8160, INIT32's tail 24494 and sprite sum 8174) shows other bytes too -- the cells and these sums the same in XINIT run 4 and XINIT4's runs. Depending on RAM OUTSIDE the call's inputs -- the whole-VRAM sum, and INIT32's colour table, whose bytes copy the probe's own capture area (XINIT4: record 0's bytes; 1375 in XINIT, 960 in XINIT4) -- declared UNSTABLE, not compared. | 4 | ✓ | ✗ 4: XI 01, XI 23, XJ4 16, XJ4 19 |
| **R-I-CLEAR** With the key line off the name table is cleared to spaces (960 / 768 cells): row 13 and the last row read blank. | 58 | ✓ | ✓ |
| **R-I-KEYS** With the key line on, the key line is drawn on row CRTCNT -- row 13 here, NOT the last row (which stays blank) -- and shows the FIRST five function keys' labels, placed by the width ('key0' at column 1 for INITXT 40 / 41 and INIT32 32 / 33, 8 / 6 cells apart; elsewhere by the cases' cells); with CRTCNT 24 it is the last row (XJ 03, XJ 11: R-I-KEYPLACE). Entering from SCREEN 2, with the display off, or with CNSDFG 2 / $80 / $FF gives the same cells. Every cell and sum as the reference's. | 27 | ✓ | ✗ 1: XI 17 |
| **R-I-KEYEDGE** Key line on with width 1, 80 or 255: as the reference leaves it. Width 1 / 80: row 13 blank (80: the name sum moves +231 -- more than spaces and labels could, so bytes below $20 are written too; where is not read); width 255: labels from column 22 (INITXT) / 18 (INIT32) of row 13, 16 cells apart (which the formula computed mod 256 may also explain: margin 21 / 17, slot 51 reading on through the labels' padding -- not separated). (Width 0: R-I-W0.) | 5 | ✓ | ✗ 3: XI 19, XI 21, XI 39 |
| **R-I-FONT** The pattern table holds the font (the VG-8020's sums to 31375). | 128 | ✓ | ✗ 128: XI 00, XI 01, XI 02, XI 03, XI 04, XI 05 … (+122) |

Declared NOT evidence (14 cases: XI 00, XI 02, XI 04, XI 06 … (+10)): colsum, atrsum — INITXT has no colour table and no sprites: with the key line off the bytes at R3's / R5's base are name-table cells (already in namesum) or, moved, left as found

Declared NOT evidence (1 cases: XI 49): colsum — INITXT has no colour table and no sprites: with the key line off the bytes at R3's / R5's base are name-table cells (already in namesum) or, moved, left as found

Declared UNSTABLE on the reference itself (1 cases: XI 23): colsum — INIT32 width 0, key line on: the colour table's bytes copy RAM outside the call's inputs, the probe's own capture area (XINIT4 run 4: record 0's bytes; sum 1375 in XINIT run 4, 960 in XINIT4)

Declared UNSTABLE on the reference itself (1 cases: XJ4 16): vsum — width 0, key line on: the whole-VRAM sum follows RAM outside the call's inputs -- it differs in each of XINIT4's runs 1-4, whose capture areas differ

Declared UNSTABLE on the reference itself (1 cases: XJ4 19): vsum, colsum, col — width 0, key line on: the whole-VRAM sum follows RAM outside the call's inputs -- it differs in each of XINIT4's runs 1-4, whose capture areas differ; INIT32 width 0, key line on: the colour table's bytes copy RAM outside the call's inputs, the probe's own capture area (XINIT4 run 4: record 0's bytes; sum 1375 in XINIT run 4, 960 in XINIT4)

<!-- RULES END -->

### The runs

Reference: the Philips VG-8020's main BIOS. Ours: zerobas. What the two calls touch is on
[the shared-state map](shared-state.md); the screen and its cells are on
[the screen editor page](../concepts/screen-editor.md).

**[XI n]**: case `n` of the XINIT matrix, run 4,
[`evidence/XINIT_run4.out`](../../evidence/XINIT_run4.out); **[XJ n]**: case `n` of its
supplement XINIT3, run 1, [`evidence/XINIT3_run1.out`](../../evidence/XINIT3_run1.out). The case
lists, setups and records are in `probes/bios/spec/xinit_cases.py` / `xinit3_cases.py`, which also
generate the probes and decode the runs.
- The matrix: INITXT with LINL40 = 0, 1, 32, 36–41, 80, 255 and INIT32 with LINL32 = 0, 1, 28–33,
  255, each with the key line off and on. Then CNSDFG 2 / $80 / $FF, colours above 15, moved
  screen-table cells, entries from SCREEN 2 and with the display off.
- **A separating setup:**
  - the other call's width cell holds 77;
  - CRTCNT is set to 13;
  - the register copies RG0SAV..RG7SAV hold $A5;
  - the cursor, LINTTB and LINLEN hold garbage, and VRAM is filled with $5A.

  So an output that is a constant cannot pass as one computed from its input.
- **XINIT3 gives those inputs SEVERAL values** (the second review: one garbage value is itself a
  constant):
  - the register copies $A5, $5A and $A7;
  - CRTCNT 13, 24, 20, 0 and 30;
  - TXTCOL / TXTATR outside every other table;
  - the widths INITXT 33–35 and INIT32 2 / 10 / 20 / 27.

  It also reads the input cells back after the call, the colour table byte for byte, and the whole
  16 KB of VRAM's sum.
- **[XJ4 n]**: case `n` of XINIT4, run 4, [`evidence/XINIT4_run4.out`](../../evidence/XINIT4_run4.out)
(run 4 adds widths 5n + 4 with binding labels: INITXT 39, INIT32 24 / 19; run 3,
[`XINIT4_run3.out`](../../evidence/XINIT4_run3.out), is its first 38 cases)
(run 3 adds 10-character labels at INITXT widths 40 and 33, where the cut to slot − 1 binds, and
FORCLR $CA; run 2, [`XINIT4_run2.out`](../../evidence/XINIT4_run2.out), is its first 35 cases,
identical but for the width-0 cases' whole-VRAM sum, which differs in every run)
(run 1, [`XINIT4_run1.out`](../../evidence/XINIT4_run1.out), is its first 27 cases, identical but for
the width-0 cases' whole-VRAM sum; run 2 adds bit 1 walked alone and RG0SAV / RG1SAV told apart, the
confirming pass's findings).
  It is XINIT3's probe with two more case fields, generated by `probes/bios/spec/xinit4_cases.py`,
  and answers the third review:
  - walking-bit register copies ($01, $04, $20, $80 and their complements), since $A5 / $5A / $A7
    moved bits 7, 5, 2 and 0 together;
  - the key line at widths 0, 80 and 255, and INIT32 with moved tables, with the whole-VRAM sum;
  - a second VRAM garbage ($A3);
  - 7-character labels (the cut binds at INIT32 32), and in run 3 10-character labels (it binds at
    INITXT 40 and 33), and in run 4 widths of the form 5n + 4 (INITXT 39, INIT32 24 / 19), where
    "slot − 1" and "width ÷ 5 − 1" differ.
- The function-key strings are written too ("key0".."key9"); at cartridge INIT the two machines already
  hold the ten defaults there ([`XFNK_fix1.out`](../../evidence/XFNK_fix1.out)).
- Each record ends in a sentinel byte that the decoder requires.
- Runs 1 and 2 ([`XINIT_run1.out`](../../evidence/XINIT_run1.out),
  [`XINIT_run2.out`](../../evidence/XINIT_run2.out)) used round 1's setup, which separated less. Run
  2 is cited only for CRTCNT = 24 as found: the key line was then on the last row.

The tests are `make biosl-acceptance`.
