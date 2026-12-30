<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `DSPFNK` ($00CF) — show the function-key line

`DSPFNK` shows the function keys on the last row of the screen. [ERAFNK](ERAFNK.md) takes them away, and [FNKSB](FNKSB.md) draws them only when they are on.
This page describes all three.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing |
| **Uses** | `CNSDFG` (`$F3DE`): 0 when the keys are off; `CRTCNT` (`$F3B1`): the row they are drawn on; `FNKSTR` (`$F87F`): the ten texts of 16 bytes |

| Call | What it does |
|---|---|
| `DSPFNK` | sets `CNSDFG` to 255 and draws the first five texts. With the cursor on that row, the screen scrolls up first |
| `ERAFNK` | sets `CNSDFG` to 0 and clears the row |
| `FNKSB` | draws the row when `CNSDFG` is not 0; otherwise it does nothing |

In SCREEN 2 only `CNSDFG` changes. The texts are drawn in the table that the screen mode was set up with: changing `TXTNAM` afterwards has no effect.

The texts may hold graphic characters: a 1 and a second code, as for [CHPUT](CHPUT.md#graphic-characters). A 1 that was sent to `CHPUT` just before counts for the first letter of the
first text ([measured](../../probes/basic/answers/keylineheader.bas)), and is forgotten after it. `ERAFNK` leaves such a 1 waiting ([measured](../../evidence/CV_grphed3.out)).

With the cursor in the last row the text goes up a row to make room, and the cursor with it. A program that has switched the cursor on with `ESC y5` sees it in the new place
([measured](../../probes/basic/answers/keyoncursor.bas)).

## Differences from the reference

The values left in A and F (rule R-K-AF, D-TEXTAF). They are not documented. On the reference `ERAFNK` returns the screen's width in A, on zerobas it does not.

## On later generations (MSX2, MSX2+)

The same cases on the Sony HB-F900 and Philips NMS 8250 (MSX2) and the Panasonic FS-A1WSX (MSX2+): [evidence/AE_m1on2/xkey.out](../../evidence/AE_m1on2/xkey.out), [evidence/AE_m1on2/xfsw.out](../../evidence/AE_m1on2/xfsw.out), [evidence/AE_m1on2/xscr.out](../../evidence/AE_m1on2/xscr.out), [evidence/AE_m1on2/xscr3.out](../../evidence/AE_m1on2/xscr3.out), [evidence/AE_m1on2/xscr4.out](../../evidence/AE_m1on2/xscr4.out), [evidence/AE_m1on2/xscr5.out](../../evidence/AE_m1on2/xscr5.out); triage: [evidence/m1on2-triage-slots.md](../../evidence/m1on2-triage-slots.md), [evidence/m1on2-triage-vdp.md](../../evidence/m1on2-triage-vdp.md).

| rule | MSX2 (HB-F900, NMS 8250) | MSX2+ (FS-A1WSX) |
|---|---|---|
| **R-K-AF** | DSPFNK and FNKSB return A = the last label character drawn, not 00, and F $40 at three widths (XS 13, XS 16, XS5 10) | the same |
| every other rule | holds | holds |

The probes read name-table codes and cursor cells, not glyph patterns: the JP / EU character sets, which differ between these machines, are out of their view.

**On the turbo R** (FS-A1GT, FS-A1ST): every case gives the same bytes as on the FS-A1WSX, on both models: the FS-A1WSX column above holds (xfsw and xkey also as on the VG-8020) ([AE_trall/xfsw.out](../../evidence/AE_trall/xfsw.out), [AE_trall/xkey.out](../../evidence/AE_trall/xkey.out), [AE_trall/xscr.out](../../evidence/AE_trall/xscr.out), [AE_trall/xscr3.out](../../evidence/AE_trall/xscr3.out), [AE_trall/xscr4.out](../../evidence/AE_trall/xscr4.out), [AE_trall/xscr5.out](../../evidence/AE_trall/xscr5.out); overview: [turbor/remeasured.md](../turbor/remeasured.md)).

## Not measured

- HL on return in SCREEN 2: the cases do not capture it. The VG-8020's ERAFNK keeps it (`make biosregs-acceptance`). biosregs pins it, not this page.

- With SHIFT held it is CHSNS that draws the line again, with keys 6–10
  ([chsnskey_probe.out](../../evidence/chsnskey_probe.out)); DSPFNK called directly with SHIFT held is not measured.
- Widths below 28 or above 40, CRTCNT other than 13 and 24.
- The scroll at a width below the screen's (is the blank row the whole row or the span?), and
  with the cursor below the key line's row.
- The mode decided by SCRMOD or by the VDP's registers, when the two disagree.
- FNKFLG with different flags per key (all ten were always set the same).
- The graphic prefix's exact range (only $41 and $61 measured: $40, $5F, $60 and $3F open) and
  control codes other than $08 / $09 / $0D / $1B; a label's bytes after its terminator.
- CNSDFG values with only bits 2–5 set ($04, $20); entry A / F for the key calls.
- The scroll in SCREEN 1, and DSPFNK's scroll with CNSDFG already non-zero (FNKSB with
  CNSDFG 1 does scroll); SCREEN 2 with the cursor on row CRTCNT; "one row higher nothing scrolls" at
  CRTCNT 13; FNKSB / ERAFNK with T32NAM moved before the mode's call.
- The label cut in cells vs bytes with several $01 prefixes in one label; a $01 before the
  terminator with non-zero bytes after it; FNKSB's scroll at CRTCNT 13; ERAFNK / FNKSB with T32NAM
  changed after INIT32; FNKSTR / FNKFLG after the calls (not read back).
- Entry HL / BC / DE for the key calls; NAMBAS vs RG2SAV as "the base the mode's call set
  up" (they coincide in every late case).
- A scroll's rows other than 1, 12, CRTCNT − 1, CRTCNT and 24 are read only through sums (at
  CRTCNT 24: rows 2–11 and 13–22); whether the moved
  rows' margins move at a width below the screen's; a 16-byte label's bound is not observable (the
  cut uses at most 14 bytes).
- The registers and flags on return; the hooks H.DSPF / H.ERAF.
- SCREEN 3.

## How it was measured

> **Spec:** FINAL (2026-11-18)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in
all of them. The results are the reference's first, then zerobas's.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/bios/spec/xkey_rules.py -- do not edit; `python3 tools/spec_rules.py probes/bios/spec/xkey_rules.py --write` -->

**17 rules; 17 hold on the reference. Of the 16794 recorded outputs (each case's cursor, cells, A, table entries ...): 16785 read by a rule's check, 9 declared NOT evidence (below), 0 unread.**

#### 1. DSPFNK ($00CF): show the key line

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-K-DSP** DSPFNK sets CNSDFG to 255 (from 0, 1 or $80) and draws the key line on row CRTCNT (24 or 13; NOT row 24 when CRTCNT is 13). Within the width's span (LINLEN cells from the left margin (columns − width + 1) ÷ 2, the cells outside it left as found): spaces, then the FIRST five labels from column margin + k × slot, slot = (width + 1) ÷ 5 (8 at 40, 7 at 37, 6 at 32 / 29), each cut to slot − 1 cells. Every other cell of the name table is left as found. | 11 | ✓ | ✓ |
| **R-K-LABELS** A label shows as its bytes, with a $01 prefix making the next character a graphic one (its code − $40 for $40..$5F: `$01 'A'` shows cell 01; R-K-LABELS2 for the rest), a control character below $20 (CR, ESC) as a space, DEL as itself, and the label cut to slot − 1 cells ('abcdefghijklmno' shows 'abcdefg' at width 40, 'abcde' at 32); an empty label leaves its slot blank. | 3 | ✓ | ✓ |
| **R-K-SCROLL** With the cursor ON the key line's row (CSRY = CRTCNT: 24, or 13), DSPFNK -- and FNKSB when it draws -- first scrolls the text rows up by one: row k takes row k + 1's cells for k up to CRTCNT − 2, row CRTCNT − 1 comes in BLANK (spaces; width 40 measured) and its LINTTB entry becomes 175; LINTTB's entries move up with their rows (XSCR3's address-dependent entries: 41 42 … 56 AF, entry 24 kept); the cursor moves up a row (CSRX kept). Then it draws the key line. With the cursor one row higher nothing scrolls. XSCR4 reads row 12 and row CRTCNT − 1 too: the middle rows moved and the blank row is blank, not only in the sums. | 9 | ✓ | ✓ |
| **R-K-LABELS2** More label bytes: TAB and BS show as spaces (as CR and ESC); $80, $FF and DEL as themselves; a $01 at a label's end shows nothing; `$01 'a'` shows 'a' -- the graphic prefix acts only on $40..$5F ('A' gave 01); a 16-byte label with no terminating 0 is cut like any other (to slot − 1). | 3 | ✓ | ✓ |
| **R-K-LINLEN** The width the key-line calls use is LINLEN AS FOUND, not the width the mode's call was given: with LINLEN set to 37 after a width-40 INITXT (29 after a width-32 INIT32), DSPFNK draws with margin 2 and slot 7 (2 and 6) and ERAFNK clears that span; and ERAFNK / FNKSB with TXTNAM changed late, DSPFNK with T32NAM changed late, all use the base the mode's call set up. The label cut is slot − 1 at every width: 15-letter labels show 6 cells at width 37, 7 at 39, 5 at 29 -- not width ÷ 5 − 1, not a fixed 7 / 5 (XSCR5 run 2). | 10 | ✓ | ✓ |
| **R-K-NOLT** DSPFNK -- and FNKSB when it draws -- without a scroll leave LINTTB untouched, the key line's own entry included (ERAFNK marks it: R-K-ERALT). | 25 | ✓ | ✓ |
| **R-K-FNKSWI** DSPFNK does NOT take the label set from FNKSWI ($FBCD): with no SHIFT held it shows keys 1-5 whatever FNKSWI held (0, 1, $5A, $FF) and leaves FNKSWI = 1. The set follows the keyboard; FNKSWI is written, not read. | 4 | ✓ | ✓ |

#### 2. ERAFNK ($00CC): erase the key line

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-K-ERA** ERAFNK sets CNSDFG to 0 and clears the key line's row (row CRTCNT) to spaces WITHIN the width's span only -- at width 37 / 39 / 29 the margin cells are left as found. Every other cell is left as found. | 11 | ✓ | ✓ |
| **R-K-ERALT** ERAFNK also marks the key line's row in LINTTB: its entry becomes 175 (from $55, $AA and address-dependent garbage alike), whatever CNSDFG was (0 too), in SCREEN 0 and 1; in SCREEN 2 LINTTB is left alone; the other entries stay. | 13 | ✓ | ✓ |
| **R-K-ERA-A** ERAFNK returns A = LINLEN in SCREEN 0 / 1 (40 → 28, 37 → 25, 32 → 20, 29 → 1D) -- LINLEN as found: set to 37 / 29 after a width-40 / 32 INITXT / INIT32 it gives 25 / 1D (XSCR5). | 12 | ✓ | ✓ |

#### 3. FNKSB ($00C9): show it if it is on

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-K-SB-ON** FNKSB with CNSDFG non-zero (1, $80) is DSPFNK: CNSDFG 255 and the key line drawn. | 9 | ✓ | ✓ |
| **R-K-SB-OFF** FNKSB with CNSDFG 0 does NOTHING: it does not erase; the name table keeps its garbage and CNSDFG stays 0. | 6 | ✓ | ✓ |
| **R-K-FNKFLG** FNKFLG (the ten function-key trap flags, 1 or $FF) makes no difference to FNKSB. | 4 | ✓ | ✓ |

#### 4. All three

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-K-GRP** In SCREEN 2 all three only set CNSDFG (DSPFNK 255, ERAFNK 0, FNKSB 255 if it was non-zero) and leave the name table as found. | 6 | ✓ | ✓ |
| **R-K-STATE** None of them moves the cursor (CSRX 7, CSRY 5 stay; the cursor ON the key line's row is the exception: R-K-SCROLL), or changes CRTCNT, LINLEN or SCRMOD. | 46 | ✓ | ✓ |
| **R-K-SEVERAL** Every rule above holds with the inputs at several values (XSCR): the name table moved (TXTNAM $1000, T32NAM $1C00 -- drawn there); CNSDFG $FF, 2 and $40 counted as on (FNKSB draws, CNSDFG becomes 255); FNKSB with CNSDFG 0 doing nothing, also with the cursor on the key line's row (no scroll); TXTNAM changed AFTER INITXT -- the line goes where the mode's call set the table up, not where TXTNAM now points; widths 33 / 38 / 30 (SCREEN 0) and 28 (SCREEN 1), which pin slot = (width + 1) ÷ 5 against (width + 2) ÷ 5; CRTCNT 13 in SCREEN 1 at width 29 and in SCREEN 0 at 37; FNKFLG $FF; a second garbage set (cursor, LINTTB, an address-dependent name table that no write of a space or a label reproduces) -- every cell, the cursor, LINTTB, LINL40 / LINL32 and the whole VRAM's sum as the model says. | 26 | ✓ | ✓ |
| **R-K-AF** The whole A / F on return (not published): the reference's values -- DSPFNK / FNKSB 00 / 44 when they draw (00 / 54 for FNKSB with CNSDFG 0), ERAFNK LINLEN with F BB / B3 / 9B, 02 / 42 in SCREEN 2. | 51 | ✓ | ✗ 48: XS 00, XS 01, XS 02, XS 03, XS 04, XS 05 … (+42) |

Declared NOT evidence (9 cases: XK 10, XK 12, XK 23, XK 25 … (+5)): linlen — SCREEN 2 cases: the setup does not set LINLEN there (INIGRP does not), so its value is the previous case's

<!-- RULES END -->

### The runs

Reference: the Philips VG-8020's main BIOS. Ours: zerobas. The key line's other writer is
INITXT / INIT32 ([INITXT.md](INITXT.md)); what the calls touch is on
[the shared-state map](shared-state.md).

**[XK n]**: case `n` of the XKEY matrix, run 1,
[`evidence/XKEY_run1.out`](../../evidence/XKEY_run1.out). The case list, the setup and the record
are in `probes/bios/spec/xkey_cases.py`, which also generates `probes/bios/spec/xkey.asm` and decodes
the run.
- The matrix: each call in SCREEN 0 (widths 40, 37, 39), SCREEN 1 (widths 32, 29) and SCREEN 2.
  CNSDFG is 0, 1 or $80 and CRTCNT 24 or 13. FNKSB also runs with FNKFLG 1 / $FF, and DSPFNK with odd
  labels.
- **A separating setup:**
  - the screen is set up by INITXT / INIT32 / INIGRP with the key line off, then LINL40 := LINL32 := 77,
    so the width used is LINLEN's;
  - the labels are written to FNKSTR ("key0".."key9", or the odd set);
  - the name table is filled with $5A garbage, and the cursor is put at (7, 5).
- Each record ends in a sentinel byte that the decoder requires.
- **[XS n]**: case `n` of the XSCR supplement, run 2,
  [`evidence/XSCR_run2.out`](../../evidence/XSCR_run2.out), shared with [CLS's page](CLS.md). The cases, the
  setup and the record are in `probes/bios/spec/xscr_cases.py`. The expected outputs are computed per
  case by `probes/bios/spec/xscr_model.py`, from the case's inputs alone.

  XSCR followed this page's first review, which found inputs with ONE value and outputs read only
  as sums that alias. It gives the inputs several values:
  - two garbage sets, with an address-dependent name table that no write of a space or a label
    reproduces;
  - the cursor on and off the key line's row;
  - moved name tables, and several CNSDFG values and widths;
  - more label bytes, and A / F set independently on entry.

  It reads LINTTB's entries, and the SCREEN 2 / 3 tables byte for byte. Run 1
  ([`XSCR_run1.out`](../../evidence/XSCR_run1.out), its first 50 cases) kept LINTTB only as a sum.
  A first try at run 2 with a longer record crashed the VG-8020 (the capture reached its stack).

- **[XS3 n]**: case `n` of the XSCR3 supplement,
  [`evidence/XSCR3_run1.out`](../../evidence/XSCR3_run1.out); the cases are in
  `probes/bios/spec/xscr3_cases.py`, the model is the same. It adds:
  - LINTTB's garbage address-dependent, so a scroll's shift shows;
  - FNKSB off, with the cursor on and off the key row;
  - ERAFNK at widths 37 / 32 and with CNSDFG 0;
  - CLS with the cursor on the key line's row;
  - POSIT with CNSDFG 2 / $80, and CRTCNT 13 with $FF;
  - TXTNAM / T32NAM changed AFTER INITXT / INIT32.
- A / F on return are the one exception to "from the case's inputs alone": R-K-AF checks them against
  the reference's own per-case values (ERAFNK's F, BB / B3 / 9B at the measured widths 40 / 37 / 32 /
  29, is not modelled: it may copy LINLEN's bits 5 / 3, $93 OR (LINLEN AND $28), unseparated).
- **[XS5 n]**: the second confirming pass's XSCR5 ([`XSCR5_run2.out`](../../evidence/XSCR5_run2.out),
  `probes/bios/spec/xscr5_cases.py`). LINLEN set after the mode's call, separating "LINLEN as found"
  from "the width the mode's call was given". Also ERAFNK / FNKSB with TXTNAM changed late, DSPFNK
  with T32NAM changed late, and FNKSB in SCREEN 2 read whole.
- **[XS4 n]**: the confirming pass's XSCR4 ([`XSCR4_run1.out`](../../evidence/XSCR4_run1.out),
  `probes/bios/spec/xscr4_cases.py`). Four scroll cases that also read rows 12 and CRTCNT − 1: the
  scroll's middle rows were pinned only by sums.

The tests are `make biosl-acceptance`.
