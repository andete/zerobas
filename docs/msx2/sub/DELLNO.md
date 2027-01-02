<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `DELLNO` (sub-ROM $0121) — delete a screen row

`DELLNO` removes a row of a text screen. The rows below it move up and the last one becomes empty, as with the control code ESC M.

| | |
|---|---|
| **In** | L: the row, counted from 1 |
| **Out** | nothing |
| **Changed** | AF, BC, DE, HL, IX |
| **Kept** | IY |
| **Uses** | `CRTCNT` (`$F3B1`): the number of rows; `CNSDFG` (`$F3DE`): function keys on or off; `LINTTB` (`$FBB2`): for each row, 0 when its line goes on in the next row; `NAMBAS` and `LINLEN` |

The row with the function keys doesn't move. A row past the end of the screen does nothing. The cursor stays where it is. Use it with `ACPAGE` 0 and a row of 1 or more: the empty row is always written in the first page, and row 0 changes memory outside the table.

Entered with interrupts off, an MSX2 returns with them on; an MSX2+ leaves them off, except for a row past the end of the screen. The handbook doesn't list this entry. [INSLNO](INSLNO.md) is the opposite.

This is a call in the sub-ROM: put its address, `$0121`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every byte a case writes is as on the FS-A1WSX, on both models; the only difference is the capture's last byte (xsubdln, xsubdln4) or the RAM past the last record (xsubdln2, xsubdln3), which no case writes (power-on RAM) ([AE_trall/xsubdln.out](../../../evidence/AE_trall/xsubdln.out), [AE_trall/xsubdln2.out](../../../evidence/AE_trall/xsubdln2.out), [AE_trall/xsubdln3.out](../../../evidence/AE_trall/xsubdln3.out), [AE_trall/xsubdln4.out](../../../evidence/AE_trall/xsubdln4.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Not measured

- What the early return's A is used for.
- Whether the moved rows are copied cell by cell from the row below at every LINLEN (the full-row check reads whole
  rows; only rows 4, 5 and 23 are dumped in full, at LINLEN 37, 30 and 29).
- The FS-A1WSX's interrupt state: why the delete path ends with interrupts off there (EXTROM's own handling, or the
  routine's) is not separable with these probes.
- Stack depth and time.

## Related pages

[INSLNO](INSLNO.md); [EOL](../main/EOL.md); [CLRTXT](CLRTXT.md); [the screen-modes page](../concepts/screen-modes.md);
the MSX1 [screen editor](../../concepts/screen-editor.md) and [CHPUT](../../bios/CHPUT.md) (`ESC M`, delete line).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubdln.asm](../../../probes/bios/spec/xsubdln.asm), [xsubdln2.asm](../../../probes/bios/spec/xsubdln2.asm), [xsubdln3.asm](../../../probes/bios/spec/xsubdln3.asm); [evidence/AE_xsubdln_msx2.out](../../../evidence/AE_xsubdln_msx2.out), [evidence/AE_xsubdln2_msx2.out](../../../evidence/AE_xsubdln2_msx2.out), [evidence/AE_xsubdln3_msx2.out](../../../evidence/AE_xsubdln3_msx2.out); round 4 [xsubdln4.asm](../../../probes/bios/spec/xsubdln4.asm), [evidence/AE_xsubdln4_msx2.out](../../../evidence/AE_xsubdln4_msx2.out); decoded by [evidence/xsubdln_decode.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/xsubdln_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Case numbers `[M r n]` are the decoder's: r = `xsubdln` (round 1, cases 0-16 are DELLNO), `xsubdln2` (round 2,
cases 0-9), `xsubdln3` (round 3, cases 0-5), `xsubdln4` (round 4, cases 0-15 are DELLNO: other BC / DE, L 128 / 255,
CNSDFG 1, a 0 in LINTTB[22] / [23], and LINLEN / LINL40 / LINL32 / NAMBAS / TXTNAM set after CHGMOD). Every case fills 27 name-table rows with a row-tagged pattern,
LINTTB[i] := $C0 + i, CSRX / CSRY 15 / 12, CRTCNT 24 unless stated; the same on all three references unless a
machine is named.

Below, **last** is the last text row, counted from 0: **CRTCNT − 1 + CNSDFG**, as a byte — CRTCNT − 1 with the key
line off (CNSDFG 0), CRTCNT − 2 with it on (CNSDFG $FF) [M xsubdln 0, 8, 15], and CRTCNT with CNSDFG $01 (row 24 is
the one cleared at CRTCNT 24) [M xsubdln4 5]. So the rule is not "CRTCNT − 2 for any non-zero CNSDFG". Round 5 has
$02 and $80 too.

**Interface.**
- Not published: the handbook's sub-ROM listing goes from DSPFNK ($011D) to WRTVDP ($012D) [P App. 1, SUB-ROM].
  An entry on all three references [M xsubdln 0-16].
- In: **L = the screen row, counted from 1** (L 5 deletes row 4, L 9 row 8, L 1 row 0) [M xsubdln 0, 1, 5].
  H, A, CSRX, CSRY, BC and DE are not inputs: H 20, A 3, the cursor at (3, 18), and BC $2468 / DE $9ABC give the
  same result as the base case [M xsubdln 2, 3, 4; xsubdln4 0].
- Out: no result is documented. Registers on return:
  - after a delete or a clear (the first two rules below): A = LINLEN, H = LINLEN + 1, L = last + 1, DE = the
    name-table offset of the first cleared cell (last × row length + the window's margin), IX = $0168, IY kept;
    BC = $0098 when rows moved, kept when only the last row was cleared ($B1C1, $2468); F $BB at LINLEN 40 and 60,
    $93 at 80, $B3 at 32 and 37, $9B at 30, 29 and 72 [M xsubdln 0, 6, 10, 11, 12, 15; xsubdln2 8, 9; xsubdln4 1, 8,
    11, 13, 14]. These are the values
    [EOL](../main/EOL.md) returns for H 1, L = last + 1 (its page): that DELLNO ends in the same code is [A];
  - after the early return (L > last + 1): A = (last + 1) − L as a byte ($FF, $FE, $98, $19 for L 25, 26, 128,
    255 at CRTCNT 24), F = the flags of that `SUB` ($BB, $BB, $8F, $1B: bits 5 / 3 from the result, P/V the
    overflow, C set); BC, DE, HL and IX ($0121) kept (also BC $2468 / DE $9ABC) [M xsubdln 7; xsubdln3 1-4;
    xsubdln4 2-4].
- Interrupts on return, entered with DI: **after a delete or a clear, ON on the HB-F900 and NMS 8250, OFF on the
  FS-A1WSX** [M xsubdln 0-6, 8, 10-16; xsubdln2 0-9; xsubdln3 0, 5; xsubdln4 0, 1, 5-15]; after the early return
  ON on all three [M xsubdln 7; xsubdln3 1-4; xsubdln4 2-4]. Entered with EI: on [M xsubdln 9].

**Behaviour.**
- **L − 1 before last (L 1 to last):** the rows L .. last move up one (row r := the old row r + 1 for
  L − 1 ≤ r < last), and row last := $20 over the text window [M xsubdln 0, 1, 5, 8, 10, 11, 15, 16]. The
  deleted row's content is gone. Rows after last are not touched: row 23 with the key line on, rows 24-26, and rows 20-23
  with CRTCNT 20 [M xsubdln 0, 8, 15].
- **L − 1 = last:** row last := $20; nothing moves [M xsubdln 6; xsubdln3 0].
- **L > last + 1, unsigned** (L 25, 26, 128 and 255 at CRTCNT 24, L 21 and 22 at CRTCNT 20, L 24 with the key line
  on): nothing changes — VRAM, LINTTB and $FBCA as found [M xsubdln 7; xsubdln3 1-4; xsubdln4 2-4]. The test is on L
  itself, not on L − 1: L 0 is not early (below).
- **L 0** does what L 1 does (row 0 deleted, rows 1-23 up, row 23 cleared, the same registers) [M xsubdln 5;
  xsubdln3 5].
- **The text window only:** with LINLEN below the screen width, only LINLEN cells of each row move or are
  cleared, from column ⌊(W − LINLEN + 1) / 2⌋; the columns outside keep their old content. Measured: LINLEN 37 →
  columns 2-38, LINLEN 30 → columns 5-34, SCREEN 1 LINLEN 29 → columns 2-30 [M xsubdln2 7, 8, 9]. At width 80 and
  SCREEN 1 width 32 the whole row [M xsubdln 10, 11]. The margin follows **LINLEN**, not LINL40 / LINL32 (LINLEN 37,
  LINL40 33, LINL32 29 → margin 2; SCREEN 1 LINLEN 29, LINL32 25 → 2; 80 columns LINLEN 72, LINL40 75 → 4)
  [M xsubdln4 9, 10, 11].
- **The row width W** is 32 when SCRMOD ≠ 0 (SCREEN 1, also with LINLEN 40); in SCREEN 0 it is **80 when LINLEN >
  40, else 40, whatever the VDP's 40 / 80-column mode**: the 80-column mode with LINLEN 40 moved 40-cell rows
  (DE $0398 = 23 × 40), the 40-column mode with LINLEN 60 moved 80-cell rows (DE $073A = 23 × 80 + 10), LINLEN 29
  in SCREEN 0 used W 40 (DE $039E = 23 × 40 + 6) [M xsubdln4 12, 13, 14, 15]. With LINLEN > W (SCREEN 1, LINLEN 40)
  the margin is the byte W − LINLEN + 1 halved unsigned, $F9 / 2 = 124 (DE $035C = 23 × 32 + 124) [M xsubdln4 15].
  The same rule as [PUTVRM](PUTVRM.md)'s.
- **The table is NAMBAS ($F922)**, not TXTNAM / T32NAM or the VDP's R#2 table: with NAMBAS $2000, TXTNAM $3000 and
  R#2's table at $0000 the rows at $2000 moved and the 27 rows at $0000 kept their sum (SCREEN 1: NAMBAS $3000, the
  table at $1800 unchanged) [M xsubdln4 9, 10, 11].
- **LINTTB** moves with the rows: LINTTB[r] := the old LINTTB[r + 1] for L − 1 ≤ r < last, then LINTTB[last] :=
  $AF; on the clear-only path LINTTB[last] := $AF alone [M xsubdln 0, 5, 6, 8, 15]; $AF is a constant: with
  LINTTB[last] = 0 it is still $AF, on both paths (the 0 moves to LINTTB[last − 1] on a delete) [M xsubdln4 7, 8].
  Entries after last are kept [M xsubdln 8, 15] (in xsubdln 0, 5 and 6 last = 23, the last entry, so there are
  none after it).
  A 0 entry (a continued logical line) moves like any other and the delete is still one screen row:
  LINTTB[5] = 0 → LINTTB[4] = 0 after it; LINTTB[4] = 0 is dropped with its row; LINTTB[22] = 0 → LINTTB[21] = 0
  [M xsubdln 13, 14; xsubdln4 6].
- With CNSDFG $01 (last = 24 at CRTCNT 24) "LINTTB[24]" is $FBCA: LINTTB[23] := the old $FBCA and $FBCA := $AF,
  its decrement lost under that write [M xsubdln4 5]. A state BASIC does not produce; it shows the routine indexes
  LINTTB by last without a bound.
- **$FBCA := $FBCA − 1** (8-bit; $00 → $FF) whenever rows moved, whatever its value relative to L (3, 4, 5, 6, 24, 0
  and 30 with L 5) [M xsubdln 0; xsubdln2 0-5, 7-9]; kept on the clear-only path and on the early return
  [M xsubdln 6; xsubdln2 6; xsubdln3 0-4]; $FBCB kept [M xsubdln2 0-9]. The work-area listings name $FBCA FSTPOS (the start of the line being input) [A: not in this
  repo's sources].
- **Not changed:** CSRX, CSRY, CNSDFG, CRTCNT, LINLEN, SCRMOD; the key-line row (row 23 with CNSDFG $FF) is not
  redrawn [M xsubdln 0-16].

**Round 5** [M] (2026-12-22, 117 cases over DELLNO, INSLNO and EOL with all 128 KB of VRAM checked,
[xdlnm.asm](../../../probes/bios/spec/xdlnm.asm),
[evidence/AE_xdlnm_msx2_decoded.out](../../../evidence/AE_xdlnm_msx2_decoded.out); all three references agree, but for the interrupt state above):

- SCREEN 2 to 8 follow the text-mode rules, with a row width of 32 and LINLEN as it stands.
- **The active page:** the rows are copied in the page ACPAGE names, at the full NAMBAS (past $4000 and $8000 too). The
  blank row is written by EOL, always in the first 16 KB of VRAM: with ACPAGE not 0 the row that should be blank in the
  active page keeps its old cells.
- last = CRTCNT - 1 + CNSDFG holds for CNSDFG $02 and $80 and for CRTCNT 26 too; LINTTB is then moved past its end, over
  $FBCA and on.
- L 0 copies row 0 to row 255 (offset 255 x W) and LINTTB[0] to $FBB1, then does what L 1 does.

The test is `make msx2stage-acceptance`.
