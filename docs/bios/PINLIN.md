<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `PINLIN` ($00AE) — read a line from the screen editor

`PINLIN` lets the user type and edit a line on the screen, as BASIC's own prompt does, until Enter. [INLIN](INLIN.md) and [QINLIN](QINLIN.md) do
the same with another starting column, and this page describes all three.

| | |
|---|---|
| **In** | nothing |
| **Out** | HL: the address before the line, `BUF` - 1 (`BUF` is `$F55E`). The line ends with a 0. Carry clear: Enter; carry set: CTRL+STOP or CTRL+C |

| Call | Returns |
|---|---|
| `PINLIN` | the whole line from column 1, with whatever was on it already |
| `INLIN` | the line from the column where the cursor was. When `AUTFLG` is set, from column 1 |
| `QINLIN` | prints `? ` first, and returns the line behind it |

The calls read the line from the screen, not from the keys: over a row that shows `ABCDEF`, `QINLIN` puts `? ` over `AB` and returns `CDEF` when the user only
presses Enter. Spaces at the end are dropped. When the user moves to another line and presses Enter there, that line is returned from column 1.

## Editing keys

A line can be longer than a row; these keys work on the whole of it.

| Key | What it does |
|---|---|
| BS, DEL | take out the character to the left, or under the cursor. The rest of the line moves up, also from the next row. BS on the first column of the line's first row deletes there and stays |
| INS | turns insert mode on: what is typed pushes the rest of the line to the right, and a row is added below when it no longer fits. Enter and every control key but ESC, BS, DEL and TAB end it; a graphic character (1 and a letter) does not |
| TAB | in insert mode, puts spaces up to the next stop |
| CTRL+U | clears the line, from the column where it starts |
| CTRL+E | clears from the cursor to the end of the line |
| CTRL+N | goes behind the last character on the line's last row; to column 1 of that row when it is blank |
| CTRL+F, CTRL+B | go to the next or the previous word, over the whole screen. A word that starts on column 2 of row 1 is missed: CTRL+F from row 1, column 1 goes past it, CTRL+B goes on to column 1 |
| CTRL+STOP, CTRL+C | stop: `BUF` starts with a 0, the text stays on the screen and the cursor goes to the row below it |

Enter on the last row scrolls the screen.

## Differences from the reference

| | Rules |
|---|---|
| Bits 3 and 5 of F on return, which are not documented, are set on the VG-8020 and clear on zerobas | R-L-F, R-L-F2, R-L-F3, R-L-F4, R-L-F5, R-L-F6 |

## On later generations (MSX2, MSX2+)

The same cases on the Sony HB-F900 and Philips NMS 8250 (MSX2) and the Panasonic FS-A1WSX (MSX2+): ([evidence/AE_m1on2/xlin.out](../../evidence/AE_m1on2/xlin.out), [evidence/AE_m1on2/xlin2a.out](../../evidence/AE_m1on2/xlin2a.out), [evidence/AE_m1on2/xlin2b.out](../../evidence/AE_m1on2/xlin2b.out), [evidence/AE_m1on2/xlin2c.out](../../evidence/AE_m1on2/xlin2c.out), [evidence/AE_m1on2/xlin3.out](../../evidence/AE_m1on2/xlin3.out), [evidence/AE_m1on2/xlin4.out](../../evidence/AE_m1on2/xlin4.out), [evidence/AE_m1on2/xlin5.out](../../evidence/AE_m1on2/xlin5.out), [evidence/AE_m1on2/xlin6.out](../../evidence/AE_m1on2/xlin6.out)); every byte that differs from the VG-8020 is triaged in [evidence/m1on2-triage-gfx.md](../../evidence/m1on2-triage-gfx.md).

| rule | MSX2 (HB-F900, NMS 8250) | MSX2+ (FS-A1WSX) |
|---|---|---|
| every rule | holds | holds |

**On the turbo R** (FS-A1GT, FS-A1ST): every case gives the same bytes as on the VG-8020 and the FS-A1WSX, on both models: every rule holds as above ([AE_trall/xlin.out](../../evidence/AE_trall/xlin.out), [AE_trall/xlin2a.out](../../evidence/AE_trall/xlin2a.out), [AE_trall/xlin2b.out](../../evidence/AE_trall/xlin2b.out), [AE_trall/xlin2c.out](../../evidence/AE_trall/xlin2c.out), [AE_trall/xlin3.out](../../evidence/AE_trall/xlin3.out), [AE_trall/xlin4.out](../../evidence/AE_trall/xlin4.out), [AE_trall/xlin5.out](../../evidence/AE_trall/xlin5.out), [AE_trall/xlin6.out](../../evidence/AE_trall/xlin6.out); overview: [turbor/remeasured.md](../turbor/remeasured.md)).

## Not measured

- A on return after Enter: the cases do not capture it. The VG-8020 returns A = $0D (`make biosregs-acceptance`). biosregs pins it, not this page.

- CTRL+STOP pressed at the very start of the call (round 3 presses it 10 frames into the wait); STOP
  pressed between typed keys (round 3 sets INTFLG 4 by hand); CTRL+STOP in
  INLIN / QINLIN on a line that continues from the row above.
- Other AUTFLG values than $FF.
- CSTYLE while insert mode is on (each case records it after Enter, 0); insert mode in INLIN and QINLIN.
- Characters of $80 and above on the line; a key arriving while the call already waits.
- INLIN / QINLIN on row 24; QINLIN with AUTFLG set; leading blanks at INLIN's / QINLIN's
  entry column; QINLIN's prompt at columns 39 / 40.
- Cursor keys in PINLIN; Enter on another row of a line that STARTS on the entry row (rounds
  3-4 pressed it on the entry line or a separate line).
- Work-area cells after the call other than LINTTB, INTFLG, INSFLG, CSTYLE (AUTFLG); how far BUF is written past the 0 (16 /
  24 bytes read).
- The registers other than HL and F. The hooks were seen only as BASIC calls them, on the VG-8020 and the NMS 8250: PINLIN calls
  H.PINL, and with AUTFLG set H.INLI too; QINLIN calls H.QINL and H.INLI ([linein_probe.out](../../evidence/linein_probe.out)).

## How it was measured

> **Spec:** FINAL (2026-11-18)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in
all of them. The results are the reference's first, then zerobas's.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/bios/spec/xlin_rules.py -- do not edit; `python3 tools/spec_rules.py probes/bios/spec/xlin_rules.py --write` -->

**49 rules; 49 hold on the reference. Of the 3645 recorded outputs (each case's cursor, cells, A, table entries ...): 3645 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. PINLIN ($00AE), QINLIN ($00B4), INLIN ($00B1): read a line

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-L-PIN** PINLIN returns the WHOLE screen line the cursor is on, from column 1 -- text that was on the line before the call included ('XYZ' + typed 'Q' gives 'XYZQ'; Enter alone over 'XYZ' gives 'XYZ'), with BS editing applied ('AB' BS 'C' gives 'AC') -- in BUF, terminated by 0. | 4 | ✓ | ✓ |
| **R-L-INLIN** INLIN returns only the text from the column the cursor was at when it was called ('XYZ' before the cursor, typed 'Q': 'Q'). | 1 | ✓ | ✓ |
| **R-L-QIN** QINLIN first prints '? ' and returns the screen cells after the prompt (the prompt not included) -- here an empty row, so they are the keys typed; over existing text they are the screen's (R-L-QSCREEN). | 1 | ✓ | ✓ |
| **R-L-RET** All three return HL = BUF − 1 ($F55D) with the carry clear (Enter, not STOP), echo the line on the screen, and leave the cursor at column 1 of the next row. | 6 | ✓ | ✓ |
| **R-L-F** The whole F on return (only the carry published): 18. | 6 | ✓ | ✗ 6: XL 1, XL 2, XL 3, XL 4, XL 5, XL 6 |

#### 2. Round 2: where the line starts and ends (XLIN2A / XLIN2B)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-L-START** INLIN and QINLIN read the SCREEN, not the keys typed: from the entry column -- Enter alone at column 1 over 'XYZ' gives 'XYZ'; 'Q' typed at column 4 over 'XYZWV' gives 'QV' (the text right of the cursor included); with a gap ('XYZ', cursor at 6) 'Q' -- and QINLIN prints '? ' AT the entry column (column 4 over 'XYZ': the row reads 'XYZ? R') and reads after it. | 4 | ✓ | ✓ |
| **R-L-AUTFLG** With AUTFLG set ($FF), INLIN reads from column 1 like PINLIN ('XYZ' + 'Q' at column 4: 'XYZQ'); PINLIN does so either way. | 2 | ✓ | ✓ |
| **R-L-EDGES** PINLIN's line: leading spaces kept ('  XYZ' at columns 3-5, cursor at 6: '  XYZ'), inner spaces kept ('A B'; 'XYZ' and a 'W' at column 18: everything between), trailing spaces dropped ('A B  ' typed: 'A B'); an empty row gives an empty line; BUF holds the line, its 0, then the rest of the row. | 5 | ✓ | ✓ |
| **R-L-RET2** Each returns HL = BUF − 1 with the carry clear, and the cursor at column 1 of the next row -- on row 24 the screen scrolls and the cursor stays on row 24; each call's own STAGE byte shows it returned. | 11 | ✓ | ✓ |
| **R-L-F2** The whole F (not published) is 18 here too. | 13 | ✓ | ✗ 13: XL2A 1, XL2A 2, XL2A 3, XL2A 4, XL2A 5, XL2A 6 … (+7) |
| **R-L-QSCREEN** QINLIN too reads the SCREEN after its prompt: at column 1 over 'ABCDEF' with Enter alone it prints '? ' over 'AB' and returns 'CDEF' -- the cells after the prompt, not the keys typed (none). | 1 | ✓ | ✓ |
| **R-L-SCROLL24** On row 24, Enter SCROLLS the screen: after 'AB' typed on row 24 the line read is 'AB', row 23 holds 'AB', row 24 is blank, and the row above moved up (row 5's '? CDEF' is on row 4); the cursor is at column 1 of row 24. | 1 | ✓ | ✓ |
| **R-L-RET3** Both return HL = BUF − 1 with the carry clear, the cursor at column 1 of the next row (of row 24 after the scroll). | 2 | ✓ | ✓ |

#### 3. Round 3: CTRL+STOP and CTRL+C end the line; a STOP pause (XLIN3)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-L-STOP** CTRL+STOP held, or CTRL+C typed, ends all three with the carry set: F $45, HL = BUF − 1, BUF's first byte 0 and the rest as it was ($FF here), the key buffer empty, insert mode off (INSFLG 0, CSTYLE 0; case 1 entered with INSFLG $FF), and the text left on the screen. | 8 | ✓ | ✓ |
| **R-L-STOPCSR** The cursor goes to column 1 of the row after the LOGICAL line -- from either of its rows (a 42-character line on rows 7-8: row 9) -- and on row 24 the screen scrolls (the line moves to row 23, the cursor stays on row 24). | 8 | ✓ | ✓ |
| **R-L-STOPLT** The line's last row gets LINTTB $AF (after the scroll: rows 23 and 24); the line's inner rows stay 0 (continued) and the other rows keep an ending entry. | 8 | ✓ | ✓ |
| **R-L-ABOVE** INLIN and QINLIN also leave the row ABOVE their start row LINTTB $AF (PINLIN does not): the line they read starts on their own row. | 3 | ✓ | ✓ |
| **R-L-STOPINT** INTFLG is 3 after CTRL+STOP (the interrupt's latch, left set) and 0 after CTRL+C (a key like any other). | 8 | ✓ | ✓ |
| **R-L-STOPHELD** CTRL+STOP ends the call while the keys are still DOWN (rows 6 / 7 read $FD / $EF right after it): the editor does not wait for the release. (CTRL+C: nothing held, $FF / $FF.) | 8 | ✓ | ✓ |
| **R-L-PAUSE** With a STOP pause pending (INTFLG 4) the editor reads on: 'C' and Enter after 'AB' give 'ABC' with the carry clear, HL = BUF − 1, INTFLG 0 after, the key buffer empty, the cursor at column 1 of the next row, nothing held. | 1 | ✓ | ✓ |
| **R-L-ENTERLT** Enter leaves the line's last row LINTTB $AF; the other rows keep an ending entry. | 1 | ✓ | ✓ |
| **R-L-F3** The whole F after Enter is 18 here too. | 1 | ✓ | ✗ 1: XL3 9 |

#### 4. Round 4: DEL and BS, the start column, Enter on another line (XLIN4)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-L-DEL** DEL deletes the character under the cursor and pulls the rest of the LOGICAL line left across the row end: a 42-character line on rows 7-8, DEL at row 7 column 3, reads 'ABDE...' with row 8 holding 'f'; with 41 characters row 8 empties and stays part of the line (its row 7 LINTTB still 0). | 2 | ✓ | ✓ |
| **R-L-BS1** BS at column 1 of a line's FIRST row stays there and still deletes: 'XYZ' gives 'YZ'; with 'Q' typed after it, 'ABC' gives 'QC' (the line above, 'XYZ', untouched). | 2 | ✓ | ✓ |
| **R-L-BSUP** BS at column 1 of a row the row above runs on into goes to that row's LAST column and deletes there: a 42-character line, BS at row 8 column 1, then 'Z' -- row 8 still reads 'f' (the 'Z' went to row 7 column 40), the line from column 1 'ABCDEFGH...'. | 1 | ✓ | ✓ |
| **R-L-BSSTART** BS may delete INLIN's start column and QINLIN's '? ' (INLIN at column 4 over 'XYZ', BS BS 'Q': the row reads 'XQ'; QINLIN, BS x3 'A': the row reads 'A'), and the line is still read from the start column: an empty line. | 2 | ✓ | ✓ |
| **R-L-OTHERROW** Enter on ANOTHER line than the one input started on (INLIN at row 5 column 4, UP UP to 'HELLO' on row 3): INLIN reads that line from column 1, 'HELLO' (not 'LO'), and the cursor goes to the row after it. | 1 | ✓ | ✓ |
| **R-L-INL4** The plain read for comparison: INLIN at column 4 over 'XYZ', 'Q' Enter gives 'Q'. | 1 | ✓ | ✓ |
| **R-L-RET4** Every case returns with the carry clear, HL = BUF − 1, the cursor at column 1 of the row after the line Enter read, INTFLG 0, the key buffer empty, insert mode off, no key held. | 9 | ✓ | ✓ |
| **R-L-LT4** LINTTB after Enter: the line's last row $AF (INLIN / QINLIN: the row above their start row too); the line's inner rows 0 (a DEL that empties the last row keeps it); every other row an ending entry. | 9 | ✓ | ✓ |
| **R-L-F4** The whole F is 18 here too. | 9 | ✓ | ✗ 9: XL4 1, XL4 2, XL4 3, XL4 4, XL4 5, XL4 6 … (+3) |

#### 5. Round 5: insert mode (XLIN5)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-L-INSPUSH** INS, then a character: it is INSERTED, the rest of the LOGICAL line moving right across the row end ('ABCDE' at column 2: 'AXBCDE'; a 42-character line on rows 7-8 at row 7 column 3: row 8 reads 'def'). | 2 | ✓ | ✓ |
| **R-L-INSROW** A one-row line whose last cell is not a space first gets a NEW row below it: the rows below move down ('XYZ' from row 6 to 7) with their LINTTB entries, the bottom row's entry becomes $FB, and the pushed-out last character starts the new row ('9'); the line reads '0Q1234...'. | 1 | ✓ | ✓ |
| **R-L-INSBOT** The same on the bottom row SCROLLS the screen instead (and Enter scrolls again): the line ends on rows 22-23, '9' on row 23, row 24 blank. | 1 | ✓ | ✓ |
| **R-L-INSTAB** TAB in insert mode inserts spaces to the next tab stop ('ABCDE' at column 2: 'A', 7 spaces, 'BCDE'). | 1 | ✓ | ✓ |
| **R-L-INSKEEP** ESC, BS and DEL keep insert mode: the 'X' typed after them is inserted (ESC: 'AXBCDE'; BS at column 3 and DEL at column 2 delete the 'B' first: 'AXCDE'). | 3 | ✓ | ✓ |
| **R-L-INSEND** Every other control key ends insert mode: the 'X' after RIGHT overwrites ('ABXDE'), after CTRL+B (to the word's start) 'XBCDE', after SELECT ($18) and CTRL+G ($07) 'AXCDE'. | 4 | ✓ | ✓ |
| **R-L-RET5** Every case returns with the carry clear, HL = BUF − 1, the cursor at column 1 of the row after the line, INTFLG 0, the key buffer empty, insert mode off after Enter (INSFLG 0, CSTYLE 0), no key held. | 12 | ✓ | ✓ |
| **R-L-INSLT** LINTTB after Enter: the line's last row $AF (after the bottom row's scroll, rows 23 and 24), its inner rows 0, every other row an ending entry. | 12 | ✓ | ✓ |
| **R-L-F5** The whole F is 18 here too. | 12 | ✓ | ✗ 12: XL5 1, XL5 2, XL5 3, XL5 4, XL5 5, XL5 6 … (+6) |

#### 6. Round 6: CTRL+U, CTRL+E, CTRL+N, CTRL+F, CTRL+B (XLIN6)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-L-CTLU** CTRL+U moves the cursor to where the line is read from and clears the rest of the LOGICAL line: PINLIN's column 1 ('ABC DEF', then 'X': 'X'); INLIN's start column on the row input started on ('XYZ' + 'QRS': 'XYZW', the line 'W'); column 1 on another line ('HELLO', reached with UP UP: 'W'); the FIRST row of a two-row line, from its second row (row 7 'X', row 8 blank). | 4 | ✓ | ✓ |
| **R-L-CTLE** CTRL+E clears from the cursor to the end of the logical line, the linked row too, and the cursor stays ('X' at row 7 column 3: 'ABX', row 8 blank). | 1 | ✓ | ✓ |
| **R-L-CTLN** CTRL+N goes to the cell after the last non-space on the line's last row ('ABC': 'ABCX'); a character in the last column sends it to column 1 of the NEXT row, outside the line (a full row 5: the 'X' on row 6); an empty line: column 1. | 3 | ✓ | ✓ |
| **R-L-CTLF** CTRL+F goes to the next word's start -- words are runs of letters and digits ('AB CD.EF': 'C', then 'E') -- over the whole screen (no word left on row 5: row 7's 'CD'). | 3 | ✓ | ✓ |
| **R-L-CTLB** CTRL+B goes to the previous word's start (from 'F': 'E'; from 'C', a word's start: 'A'); with no word before the cursor, to row 1 column 1. | 3 | ✓ | ✓ |
| **R-L-CTLINS** They end insert mode: INS, CTRL+F, 'X' over 'AB CD' overwrites ('AB XD'). | 1 | ✓ | ✓ |
| **R-L-RET6** Every case returns with the carry clear, HL = BUF − 1, the cursor at column 1 of the row after the line Enter read, INTFLG 0, the key buffer empty, insert mode off, no key held. | 15 | ✓ | ✓ |
| **R-L-CTLLT** LINTTB: every row CTRL+U / CTRL+E cleared is $AF (both rows of the two-row line), the line Enter read $AF (INLIN: the row above its start row too), every other row an ending entry. | 15 | ✓ | ✓ |
| **R-L-F6** The whole F is 18 here too. | 15 | ✓ | ✗ 15: XL6 1, XL6 2, XL6 3, XL6 4, XL6 5, XL6 6 … (+9) |

<!-- RULES END -->

### The runs

Reference: the Philips VG-8020's main BIOS. Ours: zerobas. The screen editor is on
[the screen editor page](../concepts/screen-editor.md).

**[XL n]**: call `n` of the keyed XLIN probe,
[`evidence/XLIN_run1.out`](../../evidence/XLIN_run1.out). `probes/bios/spec/xlin.asm`
documents it.
- One burst of keys is typed at 4 emulated seconds and waits in the key buffer. Six calls in a row
  consume it, each on its own row of a cleared 40-column screen:
  1. PINLIN, typed "AB";
  2. QINLIN, typed "CD";
  3. PINLIN, typed "Q" after "XYZ" written before the cursor;
  4. INLIN, the same;
  5. PINLIN, typed "AB" BS "C";
  6. PINLIN, Enter alone over "XYZ".
- A STAGE byte and a sentinel show that all six returned.
- **[XL2A n] / [XL2B n]**: the round-2 keyed probes, generated by `probes/bios/spec/xlin2_gen.py`,
  [`XLIN2A_run1.out`](../../evidence/XLIN2A_run1.out) and
  [`XLIN2B_run1.out`](../../evidence/XLIN2B_run1.out). They add:
  - INLIN at column 1 over "XYZ" with Enter alone (screen text against typed keys), over "XYZWV",
    and with a gap before the cursor;
  - QINLIN at column 4;
  - PINLIN and INLIN with AUTFLG $FF;
  - PINLIN with leading, inner and trailing spaces, text at column 18, an empty row, and row 24.

  BUF is filled with $FF before each call, and each call records its own STAGE byte.
- **[XL3 n]**: round 3, `probes/bios/spec/xlin3.asm`,
  [`XLIN3_run4.out`](../../evidence/XLIN3_run4.out) (the rules read
  [`run5`](../../evidence/XLIN3_run5.out), the same reference). Each case clears the screen, prints its text through
  CHPUT (so LINTTB is the editor's own), fills the key buffer and calls the entry with interrupts on; CTRL+STOP
  is pressed through the key matrix 10 timer interrupts into the wait and released 25 later. Cases: CTRL+STOP
  in PINLIN / INLIN / QINLIN on row 5, in a two-row line (the cursor on either row), on row 24; CTRL+C ($03
  queued) in PINLIN and INLIN; a STOP pause pending (INTFLG 4) with 'C' Enter queued. The record: F, HL, the
  cursor, INTFLG, INSFLG, CSTYLE, the key buffer's pointers, BUF, LINTTB, two rows, SNSMAT rows 6 / 7 right
  after the return. (Run 1 pressed CTRL+STOP before the call, and runs 1-2 never released it: zerobas's
  editor waits for a key held at its start, and for the release after a break, so it never returned.)
- **[XL4 n]**: round 4, `probes/bios/spec/xlin4.asm`: round 3's frame and record, the
  keys queued (none held). DEL and BS across a row end, BS at column 1 of a line's first row and of a
  continued row, BS into INLIN's start column and QINLIN's prompt, Enter on another line than the one input
  started on, and a plain INLIN read. [`XLIN4_run1.out`](../../evidence/XLIN4_run1.out) (zerobas before
  the fix), [`run2`](../../evidence/XLIN4_run2.out) (after; the rules read it).
- **[XL5 n]**: round 5, `probes/bios/spec/xlin5.asm`: round 3's frame and record, all
  PINLIN, the keys queued with INS first; a case may fill a row with 40 characters through WRTVRM first (a
  one-row line whose last cell is not a space). The push across a row end, the new row a full line gets, the
  bottom row, TAB, and which keys keep or end insert mode -- seen in the 'X' typed after them, inserted or
  overwritten. [`XLIN5_run1.out`](../../evidence/XLIN5_run1.out) (zerobas before the fixes),
  [`run3`](../../evidence/XLIN5_run3.out) (after; the rules read it).
- **[XL6 n]**: round 6, `probes/bios/spec/xlin6.asm`: round 5's frame and record. CTRL+U
  in PINLIN, in INLIN on its start row and on another line, on a two-row line; CTRL+E across a row end;
  CTRL+N after text, after a full row, on an empty row; CTRL+F / CTRL+B within a row, across rows and with no
  word left; CTRL+F in insert mode. Where each key leaves the cursor shows in the character typed after it.
  [`XLIN6_run1.out`](../../evidence/XLIN6_run1.out) (zerobas before the fix),
  [`run2`](../../evidence/XLIN6_run2.out) (after; the rules read it).
- **[XL2C n]**: the confirming pass's keyed probe (`xlin2_gen.py` probe c,
  [`XLIN2C_run1.out`](../../evidence/XLIN2C_run1.out)). QINLIN at column 1 over "ABCDEF" with Enter
  alone, then PINLIN on row 24; rows 4, 23 and 24 are read after each call, so the scroll shows.

The tests are `make biosl-acceptance`.
