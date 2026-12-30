<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The calls that the MSX2 adds to the main ROM

The main ROM of an MSX2 has all calls of [the MSX1](../../bios/index.md), and ten more. The MSX2+ adds another two, and the turbo R [four](../../turbor/index.md).

| address | call | |
|---|---|---|
| `$015C` | [SUBROM](SUBROM.md) | calls the sub-ROM, for a caller that keeps IX |
| `$015F` | [EXTROM](EXTROM.md) | calls the sub-ROM |
| `$0162` | [CHKSLZ](CHKSLZ.md) | don't use |
| `$0165` | [CHKNEW](CHKNEW.md) | is this SCREEN 5 or up? |
| `$0168` | [EOL](EOL.md) | clears the rest of a line |
| `$016B` | [BIGFIL](BIGFIL.md) | fills video memory |
| `$016E` | [NSETRD](NSETRD.md) | sets an address in video memory for reading |
| `$0171` | [NSETWR](NSETWR.md) | the same for writing |
| `$0174` | [NRDVRM](NRDVRM.md) | reads a byte of video memory |
| `$0177` | [NWRVRM](NWRVRM.md) | writes a byte of video memory |
| `$017A` | [RDRES](RDRES.md) | reads the reset register (MSX2+) |
| `$017D` | [WRRES](WRRES.md) | writes the reset register (MSX2+) |

## The sub-ROM

The new calls for graphics, the palette, the clock and so on are in a second BIOS ROM, the sub-ROM. It sits in page 0 of a slot of its own; `EXBRSA` (`$FAF8`) holds that slot, and is 0 on a machine without
one. A program reaches [its calls](../index.md) with EXTROM, which switches the ROM in, runs the routine, and switches back.

## The shared VRAM address matrix

`BIGFIL`, `NSETRD`, `NSETWR`, `NRDVRM` and `NWRVRM` take an address of 16 bits in HL, but there are 128 KB. The rest comes from the active page, `ACPAGE` (`$FAF6`):

| | address |
|---|---|
| SCREEN 5 and 6 | HL, plus 32 KB for each page |
| SCREEN 7 and up | HL, plus 64 KB for page 1 |
| SCREEN 0 to 4, `ACPAGE` 0 | HL |
| SCREEN 0 to 4, another `ACPAGE` | `ACPAGE` times 256 plus E. HL isn't used |

- In SCREEN 5 and 6 HL can go past the end of a page. From page 0 and 2 it then goes on in the next page, but from page 1 and 3 it wraps to the page before. That is about the address in HL: a fill that has started, or a series of reads or writes, goes on from page 1 into page 2.
- The page that is shown, `DPPAGE`, plays no part.
- On an MSX2+ the mode is that of `SCRMOD`. BASIC leaves it at 8 in SCREEN 10 to 12, so those have the pages of SCREEN 8. With 10 in `SCRMOD` a page is 32 KB.
- The calls set VDP register 14 and leave it there, without a copy in the work area.
- No interrupt comes between the writes to the VDP. Afterwards interrupts are on, also when they were off before.

## Related pages

[slots](../../concepts/slots.md), [screen modes](../../concepts/screen-modes.md), the MSX1 VRAM calls
([SETRD](../../bios/SETRD.md), [SETWRT](../../bios/SETWRT.md), [RDVRM](../../bios/RDVRM.md),
[WRTVRM](../../bios/WRTVRM.md), [FILVRM](../../bios/FILVRM.md)), [CALSLT](../../bios/CALSLT.md),
[shared state](../../bios/shared-state.md).

## How it was measured

Measured on the Sony HB-F900, the Philips NMS 8250 and the Panasonic FS-A1WSX, and compared with C-BIOS's MSX2 and MSX2+ builds.

`[M …]` marks a measured fact, `[P …]` a statement of the published documents and `[A]` an assumption.

### References and subject

- **References** (to be measured): Sony HB-F900 (openMSX `msx2`, a Japanese MSX2), Philips NMS
  8250 (`msx2_eu`, a European MSX2), Panasonic FS-A1WSX (`msx2plus`, an MSX2+). RDRES / WRRES are
  MSX2+ entries: only the FS-A1WSX is a reference for them.
- **Subject:** C-BIOS's MSX2 and MSX2+ builds (`main_msx2*.asm`, `main_msx2+*.asm`).

### Citation tags

The published source is the MSX2 Technical Handbook, Konamiman's English translation
([github.com/Konamiman/MSX2-Technical-Handbook](https://github.com/Konamiman/MSX2-Technical-Handbook)),
rated in [allowed-sources.md](../../allowed-sources.md). Pages cite it as:
- **[P A1]** Appendix 1, BIOS listing, MAIN-ROM, "entries appended for MSX2";
- **[P 1]** Chapter 1, the system overview (ROM sizes, memory map, VRAM size);
- **[P 2]** Chapter 2, MSX-BASIC version 2.0 (SET PAGE, VPEEK / VPOKE); **[P 2§5]** its §5, notes on
  software development (work area, VRAM capacity, BASIC version); **[P 2 T2.3]** / **[P 2 T2.9]** its
  tables of SET PAGE values / VDP() numbering;
- **[P 4§2.2]** Chapter 4 §2.2, VRAM access; **[P 4 F4.72]** the bitmap modes' page layout;
  **[P 4]** elsewhere in Chapter 4 (the register save area);
- **[P 5§7]** Chapter 5 §7, slots and inter-slot calls, with its subsections as **[P 5§7.1.2]**
  (selecting slots), **[P 5§7.2.2]** (the inter-slot routines), **[P 5§7.2.3]** (slot work areas),
  **[P 5§7.3.1]** (the cartridge header);
- **[P A6]** Appendix 6, the I/O map.

The handbook covers the MSX2 only. It lists neither CHKSLZ, CHKNEW (both MSX2 entries) nor the
MSX2+ entries RDRES / WRRES. Their interfaces are [A]; their pages cite [P] only for neighbouring
facts (the sub-ROM's header ID, the MSX2's I/O map).

**No generation's behaviour carries over to another**. Every case runs on all
three references, and each machine's reading is its own: the matrices have one column per machine
(**F900**, **8250**, **WSX**; `?` = to measure, `—` = not run, with the reason). A rule that holds
on one generation only names it. Where the MSX2+ could differ (the V9958, SCREEN 10-12, its sub-ROM),
a row's expected value is open per machine.

### The sub-ROM in the handbook

- The MSX2 has a 16 KB sub-ROM beside the 32 KB main ROM, holding the extended features' routines,
  in page 0 of its own slot [P 1] (Chapter 1's memory map). It has its own jump table [P 2§5].
- Its slot is recorded in **EXBRSA ($FAF8)**, in the slot-ID format of EXPTBL [P 5§7.1.2]
  [P 5§7.2.3]; under BASIC 2.0 or later EXBRSA = $00 means there is no sub-ROM [P 2§5]. The slot-ID
  format (bit 7 expanded, bits 3-2 secondary, bits 1-0 primary) is on [slots](../../concepts/slots.md).
- SUBROM and EXTROM call a sub-ROM routine; they differ in whether IX is on the stack [P 5§7.2.2].
  They are not for use under MSX-DOS [P 5§7.2.2].
- On the MSX2 an inter-slot call restores the interrupt state it found; on the MSX1 interrupts stay
  off [P 5§7.2]. CALSLT and CALLF destroy IX, IY and the alternate registers [P 5§7.2]. (The MSX1
  pages' measured CALSLT is on [CALSLT](../../bios/CALSLT.md).)
- **Measured for EXTROM / SUBROM** [M] (the same on all three references; the rules and evidence are on
  [EXTROM](EXTROM.md)): the routine runs with interrupts off and only page 0 switched; IY and the alternate set are
  the caller's again on return (preserved, not destroyed); on return interrupts are on if they were on at the call,
  else the routine's state; EXBRSA is read at every call.

### 128 KB VRAM

- The MSX2 has at least 64 KB of VRAM, many machines 128 KB [P 1]. MODE ($FAFC) bits 2-1 give the
  size: 00 16 KB (MSX1), 01 64 KB, 10 128 KB [P 2§5].
- A VRAM address has 17 bits. VDP register **R#14** holds A16-A14 (one of eight 16 KB banks); the
  low 14 bits go through port $99 in two bytes with the read / write flag, and port $98 then reads or
  writes, the address counting up after each access [P 4§2.2]. How a carry out of A13 reaches R#14
  is the VDP's (V9938 / V9958 data book), not the BIOS's [A].
- The save cells of R#8-R#23 lie at $FFE7-$FFF6 [P 4] (Chapter 4's VDP() note); VDP(9)-VDP(24)
  read them [P 2 T2.9]. R#14's save cell is therefore $FFED, R#17's $FFF0 [A] (derived from that
  layout).
- Bitmap pages: SCREEN 5 / 6 have four pages at $00000, $08000, $10000, $18000; SCREEN 7 / 8 two, at
  $00000 and $10000 [P 4 F4.72]. With 64 KB of VRAM SCREEN 5 / 6 have two pages and SCREEN 7 / 8 none
  [P 2 T2.3].
- SET PAGE sets a **display page** and an **active page**, in SCREEN 5-8 only [P 2 T2.3]; BASIC's
  VPEEK / VPOKE address 0-65535 from the start of the active page there [P 2]. The work-area cells
  are **DPPAGE ($FAF5)** and **ACPAGE ($FAF6)** [A] (C-BIOS's names; the handbook's tables do not
  list them).
- On the MSX2, FILVRM treats VRAM as 16 KB in SCREEN 0-3 and not otherwise [P A1, under BIGFIL].

### The cases for the video memory address

The 16-bit HL of NSETRD, NSETWR, NRDVRM, NWRVRM and BIGFIL cannot carry A16, and the handbook does
not say where it comes from. These five calls' pages run the **VA cases** below, each followed by
the call's own read-back. This is a measurement design, not a call's state.

**Rival rules** [A]. In SCREEN 5-8 (and 10-12 on the WSX):

| id | the 17-bit address |
|---|---|
| **AR-64** | HL, A16 := 0 |
| **AR-PG+** | page base + HL, 17-bit wrap (page base = ACPAGE x $8000 in SCREEN 5 / 6, x $10000 in 7 / 8) |
| **AR-PG&** | page base + (HL AND (page size - 1)) |
| **AR-PG\|** | page base OR HL |
| **AR-DP** | any AR-PG rule with DPPAGE in place of ACPAGE |
| **AR-R14** | A16 from R#14 as the VDP holds it, A15-A0 from HL |
| **AR-R14\*** | R#14 not written at all: A16-A14 as the VDP holds them, A13-A0 from HL |
| **AR-SV / AR-SV\*** | the same two, from the save cell $FFED instead of the VDP |

In SCREEN 0-4 the AR-PG rules have no page size; there the rivals are AR-64, AR-R14 / AR-SV (with
and without \*), and **AR-16K** (HL AND $3FFF, bank := 0) or **AR-16K\*** (HL AND $3FFF, R#14 kept),
plus **AR-PG32** (ACPAGE x $8000 + HL in every mode). For each rule, open too: whether R#14 and $FFED
are WRITTEN (the port log shows the writes), and whether R#14 is put back afterwards.

**Starting states** [A]:
- **S-BASE** — SCRMOD 5 (set by CHGMOD, never by the call under test), ACPAGE 0, DPPAGE 0, VDP R#14
  $06, $FFED $A1 (R#14 and its save cell disagree in A16 and in bits 2-0), MODE as booted (128 KB),
  interrupts off, display on. A case lists only what it changes: `AC` ACPAGE, `DP` DPPAGE, `R14`
  the VDP's R#14, `SV` $FFED.
- **S-FILL** — the background: every VRAM byte := (A7-A0) XOR (A15-A8) XOR (A16 ? $C3 : 0) XOR $5A.
  It is address-DEPENDENT, not unique: it repeats, and holds $00 and $FF (at $0005A, $000A5).
- **S-MARK** — after S-FILL, every address a case's rivals predict (for BIGFIL every predicted span
  and one byte beyond each end) := its own marker, $E1, $E2, ... in the order the case lists the
  addresses. So the byte read names the rule, by construction; a write call's byte ($C7, $C8)
  differs from every marker.
- **S-REGS** — every register, IX / IY and the alternate set loaded with garbage unlike the inputs;
  entry A and F loaded separately (`push` / `pop af`), F $00 and $FF.

**Read-back** (every VA case): every register; the interrupt state, read twice
([spec method](../../spec-method.md) §3a); all VDP registers and the VRAM address counter, from the
emulator's debugger; the **log of port $99 writes** during the call (which registers it writes, in
what order); $FFE7-$FFF6, ACPAGE, DPPAGE, MODE, SCRMOD; the sixteen 8 KB-block sums of VRAM (read
by hand, R#14 set explicitly), and the bytes at the case's marked addresses.

| case | HL | state (from S-BASE) | predictions / separates | F900 | 8250 | WSX |
|---|---|---|---|---|---|---|
| VA-1 | $1234 | — | AR-64 / AR-PG / AR-SV $01234; AR-R14 $11234; AR-R14\* $19234; AR-SV\* $05234 — R#14 written or kept, VDP vs save cell | $01234 [M] | $01234 [M] | $01234 [M] |
| VA-2 | $C123 | — | AR-64 / AR-PG / AR-SV $0C123; AR-16K in SCREEN 5 $00123; AR-R14 $1C123; AR-R14\* $18123; AR-SV\* $04123 | $0C123 [M] | $0C123 [M] | $0C123 [M] |
| VA-3 | $C123 | AC 2, R14 $02, SV $05 | AR-64 $0C123; AR-PG+ / AR-PG\| $1C123; AR-PG& $14123; AR-R14 $0C123; AR-R14\* $08123; AR-SV $1C123; AR-SV\* $14123 | $1C123 [M] | $1C123 [M] | $1C123 [M] |
| VA-4 | $C123 | AC 2, R14 $05, SV $02 | AR-64 $0C123; AR-PG+ / \| $1C123; AR-PG& $14123; AR-R14 $1C123; AR-R14\* $14123; AR-SV $0C123; AR-SV\* $08123. VA-3 + VA-4 give each of the seven groups (AR-64, AR-PG+ with \|, AR-PG&, AR-R14, AR-R14\*, AR-SV, AR-SV\*) a different PAIR | $1C123 [M] | $1C123 [M] | $1C123 [M] |
| VA-5 | $C123 | AC 3, R14 $00, SV $00 | AR-PG+ wraps to $04123; AR-PG\| / AR-PG& $1C123 (VA-3 parts \| from &); AR-64 $0C123 | **$14123** [M] | **$14123** [M] | **$14123** [M] |
| VA-6 | $C123 | AC 0, DP 2, R14 $02, SV $01 | ACPAGE rules $0C123; AR-DP + / \| $1C123; AR-DP& $14123; AR-R14\* $08123; AR-SV\* $04123 | $0C123 [M] | $0C123 [M] | $0C123 [M] |
| VA-7 | $1234 | SCREEN 8 (and 7), AC 1, R14 $03, SV $01 | page size 64 KB $11234 vs 32 KB $09234; AR-64 $01234; AR-R14\* $0D234; AR-SV\* $05234 | $11234 (S8 and S7) [M] | $11234 (S8 and S7) [M] | $11234 (S8 and S7) [M] |
| VA-8 | $C123 | SCREEN 1, R14 $00, SV $00 | masked (AR-16K / \*) $00123 vs not (AR-64, AR-R14) $0C123 | $0C123 [M] | $0C123 [M] | $0C123 [M] |
| VA-9 | $C123 | SCREEN 1, R14 $05, SV $02 | AR-16K $00123; AR-16K\* $14123; mask keeping the save cell's bank $08123; AR-64 / AR-SV $0C123; AR-R14 $1C123 | $0C123 [M] | $0C123 [M] | $0C123 [M] |
| VA-10 | $C123 | as VA-9 in SCREEN 0 (width 40), 0 (width 80), 2, 3, 4 | which modes mask: the 16 KB boundary at 3 / 4, and TEXT2 | $0C123 in all five [M] | $0C123 in all five [M] | $0C123 in all five [M] |
| VA-11 | $C123 | SCREEN 1, AC 1, R14 $00, SV $00 | ACPAGE ignored ($00123 / $0C123) vs AR-PG32 $14123 | **$0015A** [M] | **$0015A** [M] | **$0015A** [M] |
| VA-12 | $1234 | AC 2, R14 $00, SV $00, MODE bits 2-1 := 01 (64 KB) | only where AR-PG holds (VA-3/4): MODE masks A16 ($01234) vs not ($11234) | $11234 [M] | $11234 [M] | $11234 [M] |
| VA-13 | $C123 | AC 1, R14 $00, SV $00, on a reference CONFIGURED with 64 KB of VRAM (a different machine, said so) | what the bank becomes where the VRAM has no A16; MODE 01 at boot | $04123, as with 128 KB; AC 2 / 3 $1C123 / $14123 (R#14 := $07 / $05); MODE 01 at boot [M] | $04123, as with 128 KB; AC 2 / 3 $1C123 / $14123 (R#14 := $07 / $05); MODE 01 at boot [M] | $04123, as with 128 KB; AC 2 / 3 $1C123 / $14123 (R#14 := $07 / $05); **MODE 10 (128 KB) at boot** [M] |
| VA-14 | $1234 | SCREEN 12, 11, 10; AC 1, R14 $03, SV $01 | as VA-7 in the MSX2+ modes: page size, bank rule, open on the WSX | — (no SCREEN 10-12 on an MSX2) | — (same) | $11234 (64 KB page) with R#25 YJK / YAE set and SCRMOD 8, 11 or 12; **SCRMOD 10: $09234**, SCREEN 5's 32 KB-page rule [M] |
| VA-15 | $C123 | AC 2 (entry R14 $06: a bank only AR-R14\* yields, and it writes nothing) | after the call R#14 = $06 with a write of R#14 in the log: put back; = the call's bank: left; no write: never written | $1C123; R#14 left $07 [M] | $1C123; R#14 left $07 [M] | $1C123; R#14 left $07 [M] |
| VA-16 | $1234 | VA-1, interrupts ON, a VDP interrupt made to arrive during the call (below) | the address is still right; whether the call disables interrupts across its port $99 writes | $01234 at every step; no interrupt taken between the 1st and the 4th port $99 write -- one arriving there waits until after the 4th; IFF on at return [M] | $01234 at every step; no interrupt taken between the 1st and the 4th port $99 write -- one arriving there waits until after the 4th; IFF on at return [M] | $01234 at every step; no interrupt taken between the 1st and the 4th port $99 write -- one arriving there waits until after the 4th; IFF on at return [M] |

**Measured** [M] -- the three references give the same address and the same port $99 writes in
every case ([xva.asm](../../../probes/bios/spec/xva.asm); [evidence/AE_xva_msx2.out](../../../evidence/AE_xva_msx2.out),
decoded by [xva_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva_decode.py)): the address read back from the VDP after the call (R#14 x $4000 + the
pointer's 14 bits), not from marked VRAM.
- Every one of the four calls writes **R#14 := the bank, then the 14-bit address**: four port $99 writes, nothing
  else. **$FFED is never written** (it keeps each case's preset), and R#14 is **left** at the call's bank (VA-15).
  So AR-R14 / AR-R14\* / AR-SV / AR-SV\* are out: the bank is computed.
- **SCREEN 5 / 6:** address = (HL + (ACPAGE AND 1) x $8000 + (ACPAGE >> 2) x $100) AND $FFFF, + ((ACPAGE >> 1) AND 1)
  x $10000 -- bit 0 of ACPAGE adds $8000, bit 1 is A16, bits 7-2 are ADDED to the high byte, and the 16-bit sum loses
  its carry. For ACPAGE 0-3 this is ((ACPAGE AND 1) x $8000 + HL) AND $FFFF, + (ACPAGE AND 2) x $8000. VA-3 ($1C123)
  and VA-5 separate it from every rival above: ACPAGE 3 + $C123 gives **$14123**, where AR-PG+ wraps to $04123 and
  AR-PG\| / AR-PG& give $1C123. **DPPAGE is not used** (VA-6). **SCREEN 6** gives SCREEN 5's address in VA-1, VA-3,
  VA-5 and ACPAGE 1 + $C123 ($01234, $1C123, $14123, $04123), and SCREEN 5 ACPAGE 1 + $C123 is $04123 with 128 KB
  too ([xva3.asm](../../../probes/bios/spec/xva3.asm), [evidence/AE_xva3_msx2.out](../../../evidence/AE_xva3_msx2.out),
  decoded by [xva3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva3_decode.py); the same on all three references). **ACPAGE above 3**
  (xva3), HL $C123: ACPAGE 4 **$0C223**, 5 **$04223**, $40 **$0D123**, $FF **$18023**; ACPAGE 4 + $FF23 = **$00023**.
  ACPAGE is not masked to the four pages, its high bits are added (ACPAGE 4 / 5 / $FF part ADD from OR), and the carry
  out of the high byte is lost, not put in A16.
- **SCREEN 7 / 8:** address = (HL + (ACPAGE >> 1) x $100) AND $FFFF, + (ACPAGE AND 1) x $10000 -- bit 0 of ACPAGE is
  A16, the higher bits are added to the high byte, the carry lost. VA-7: ACPAGE 1 + $1234 = $11234; xva3: ACPAGE 2 +
  $1234 = **$01334** and 3 + $1234 = **$11334** in SCREEN 8, ACPAGE 2 the same in SCREEN 7, ACPAGE 2 + $FF34 =
  **$00034** (ADD, not OR). "ACPAGE x $10000 + HL" holds for ACPAGE 0 / 1 only.
- **The MSX1 calls with ACPAGE not 0** (the same on all three references; [xacpg.asm](../../../probes/bios/spec/xacpg.asm),
  [evidence/AE_xacpg_msx2_decoded.out](../../../evidence/AE_xacpg_msx2_decoded.out)):
  - SCREEN 5-8: FILVRM, LDIRVM, LDIRMV, CLRSPR and CLS work in the active page, by the rules above.
  - FILVRM in SCREEN 0-4 fills from ACPAGE x $100 + **the fill byte**, whatever HL is. With ACPAGE 0 it is HL AND $3FFF.
  - LDIRVM and LDIRMV in SCREEN 0-3 do not look at ACPAGE and take 14 bits. In SCREEN 4 they are at ACPAGE x $100 + the low
    byte of the RAM address; with ACPAGE 0 at the VRAM address, all 16 bits of it.
  - CLS and CLRSPR use the active page in SCREEN 0-4 too: $4000 bytes each in SCREEN 1-4, $1000 in SCREEN 0 (40 columns).
  - CHGMOD sets ACPAGE to 0 before it writes to VRAM.
- **MODE's VRAM-size bits are ignored**, all four values: 01 (VA-12), 10 (as booted), 00 and 11 (VA-3 in xva3: $1C123
  each).
- **SCREEN 0-4, ACPAGE 0:** address = HL, **no 16 KB mask** in any of SCREEN 0 (40 and 80), 1, 2, 3, 4 (VA-8 - VA-10):
  AR-16K / AR-16K\* are out.
- **SCREEN 0-4, ACPAGE not 0: HL is not used.** The address is **ACPAGE x $100 + E** -- VA-11 and its follow-ups
  (xva cases 18-24: ACPAGE 1 / 2 / 3, HL $C123 / $1234 / $0000, SCREEN 0 / 1 / 2 / 4) all land at $n5A with the
  probe's E $5A, and at $n34 with E $34 (a diagnostic run, DE $1234: [evidence/AE_xva_de1234.out](../../../evidence/AE_xva_de1234.out)). The same on all three references.
  ACPAGE above 3 (xva3, SCREEN 1): 4 **$0045A**, $40 **$0405A**, $80 **$0805A**, $FF **$0FF5A** -- the 16-bit ACPAGE
  x $100 + E with its A15-A14 in R#14 (:= 1 for $40, 2 for $80, 3 for $FF), so ACPAGE $40 does not set the write
  flag: NSETRD still writes a read setting. DPPAGE 2 with ACPAGE 1 changes nothing ($0015A).
- **The rest of the call** (xva3, the same on all three references; entered with interrupts OFF, S-REGS): every call
  returns with **interrupts ON** (IFF2 1 on both reads) -- as BIGFIL does entered on or off (BF-6). BC, DE, HL, IX,
  IY, BC', DE', HL' and AF' are kept (BIGFIL: BC := 0). The calls write no port $9A / $9B, port $98 only NWRVRM's and
  BIGFIL's one byte, and no save cell $FFE7-$FFF6 ($FFED included). The whole 128 KB of VRAM, summed before and after
  (VA-1, VA-3 and VA-11, the address preset to $5A): NSETRD, NSETWR and NRDVRM change nothing; NWRVRM and BIGFIL (BC 1)
  change only the byte at the address. A probe write of R#7 right after the call takes effect (R#7 := $5A, the
  pointer unchanged): no byte is left in the port $99 latch. AF: on each call's page.
- **The counter past the end (VC-1, VC-2; xva3):** HL $FFFF in SCREEN 5 -- NSETRD's pre-fetch leaves the pointer at
  $10000 (R#14 3 -> 4, the VDP's carry), NRDVRM at $10001, NWRVRM at $10000, NSETWR at $0FFFF; HL $3FFF in SCREEN 1 --
  NSETRD $00000, NRDVRM $00001, NWRVRM $00000 (that mode's 14-bit counter, R#14 kept 0). The calls' own port writes
  are the usual four.
- **SCREEN 10-12 (VA-14, the FS-A1WSX; [xva14.asm](../../../probes/bios/spec/xva14.asm),
  [evidence/AE_xva14_msx2.out](../../../evidence/AE_xva14_msx2.out), decoded by [xva14_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva14_decode.py)).**
  The rule follows **SCRMOD, not the VDP's mode**: R#25's YJK / YAE bits change nothing. SCRMOD 8, 11 and 12 take
  SCREEN 7 / 8's 64 KB page (ACPAGE 1 + $1234 = $11234; + $C123 = $1C123); **SCRMOD 10 takes SCREEN 5 / 6's whole
  32 KB-page rule** -- $09234, and ACPAGE 1 / 3 + $C123 = $04123 / $14123, ACPAGE 2 + $1234 = $11234 -- with R#25 $18,
  $08 or 0 alike. Main CHGMOD does not enter SCREEN 10-12 (A = 12 left the previous case's SCRMOD 8 and R#25 0; the
  sub-ROM's [CHGMOD](../sub/CHGMOD.md): 10-12 change nothing), so the probe sets R#25 (and $FFFA) and SCRMOD by hand
  after CHGMOD 8. Which SCRMOD BASIC's SCREEN 10 / 11 / 12 leave is NOT measured here [A]: if SCREEN 10 leaves 10,
  these calls address it in 32 KB pages although its VDP layout is SCREEN 8's.
- **64 KB of VRAM (VA-13; [xva13.asm](../../../probes/bios/spec/xva13.asm), run by [xva13_run.py](../../../evidence/xva13_run.py),
  [evidence/AE_xva13_msx2.out](../../../evidence/AE_xva13_msx2.out)).** DIFFERENT MACHINES: each reference's
  openMSX config (and C-BIOS's) with the VDP's `<vram>` set to 64 -- none of the three was sold so; the variants
  answer what these BIOSes do on a VDP without A16. **Every case VA-1 - VA-15 gives the same address as with
  128 KB**, and VA-13's own: ACPAGE 1 / 2 / 3 + $C123 in SCREEN 5 = $04123 / $1C123 / $14123 (the 128 KB readings:
  xva3 case 3, VA-3, VA-5), SCREEN 8 ACPAGE 1 +
  $C123 = $1C123 -- R#14 := $07 / $05 written, an A16 the VRAM does not have. Neither MODE nor the VRAM size masks
  the bank (as VA-12). MODE at boot: **01 (64 KB) on the HB-F900 and NMS 8250, 10 (128 KB) on the FS-A1WSX** -- the
  WSX's boot does not report the smaller VRAM -- the one reference-vs-reference difference in the matrix.
- **The later cases did not start from the boot MODE** (xva.asm and xva13.asm alike): VA-12 (case 16) sets MODE bits
  2-1 := 01 and no case puts it back, so xva cases 17-24 ran with MODE bits 01, and on the FS-A1WSX xva13 cases 17-21
  with MODE $42, not its boot $44. MODE changes no address (above), so no reading moves; xva3 puts MODE back to the
  boot value before every case. In xva13.asm / xva14.asm the record's call byte (+15) is 3 for BIGFIL and 4 for NWRVRM
  (the dispatch's order; their headers said the reverse before, no address claim depended on it).
- **An interrupt during the call (VA-16; [xva16.asm](../../../probes/bios/spec/xva16.asm),
  [evidence/AE_xva16_msx2.out](../../../evidence/AE_xva16_msx2.out), decoded by [xva16_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva16_decode.py)).**
  VA-1 with interrupts on, BIGFIL with BC 1 as a fifth call; per call 96 steps, the frame interrupt moved 5
  T-states a step from after the return, through the call, to before it (a delay calibrated on the VBLANK flag).
  An H.TIMI handler records whether the call had begun and how many port $99 writes it had made. On all three
  references and for all five calls, the interrupt landed **inside the call before its first write** (41-59 steps
  of 96) or **after its fourth** (4-32 steps), never between the first and the fourth: one arriving during the
  writes is held until after them. The address is right at every step; interrupts are on at the return.
  **Where the window ends** (rerun; the handler also records SP, and a port $98 log runs; the added
  instructions moved every step, so the step counts above are the first run's): SP below the probe's own level parts
  an interrupt taken in the probe's instructions round the call (the base depth, 24 on all three) from one inside the
  call (26-38). On all three references every interrupt after the fourth write came **inside** the call (depth
  NSETRD / NSETWR 32, NRDVRM 34, NWRVRM / BIGFIL 36; a few NSETRD / NRDVRM steps 28-30), none after its RET: the call
  re-enables interrupts itself after the fourth write, not by an EI just before its RET -- and NWRVRM and BIGFIL do so
  **before their port $98 write** (no $98 write logged at any of those interrupts), so the data byte is outside the
  protected window. NRDVRM's port $98 read: not measured (the log sees OUTs only). "Interrupts on at the return"
  rests on the second of the two `ld a, i`: in the first run three NMS 8250 NSETRD steps (k = 0-2) read IFF2 0 on the
  first -- an interrupt accepted during that instruction (the Z80's LD A,I quirk); in the rerun every call step reads
  1 twice, only the control shows 01 / 10.
  **Positive control** (the probe's own four port writes, interrupts on): the same sweep lands the interrupt after
  write 1, 2 or 3 in 9-11 steps on each machine, and after write 1 or 3 -- inside a register / address byte pair --
  the address is wrong ($1B48F, $00A88, ...: the interrupt routine's status read resets the VDP's byte latch);
  after write 2 it is right. So the timing was forced, and the calls' protection is what kept them right.
- **C-BIOS's MSX2 / MSX2+ builds** give every address above, with the same four port $99 writes. With 64 KB of VRAM (VA-13)
  C-BIOS sets MODE 01 at boot on all three variants, the FS-A1WSX 10. VA-16: the same protection as the references, address right,
  interrupts on at the return; NSETRD / NSETWR take an interrupt after the fourth write only after their RET (depth 24),
  NRDVRM / NWRVRM / BIGFIL inside (26 / 28), NWRVRM / BIGFIL before their port $98 write. Boot MODE with 128 KB: $04 on C-BIOS's
  three builds and on the HB-F900 / NMS 8250, **$44** on the FS-A1WSX (bit 6 set; outside these calls, not looked into).

**VDP-model rows (not BIOS rules).** Where the counter goes after HL $FFFF (SCREEN 5) or $3FFF
(SCREEN 1) is decided by the VDP's auto-increment, which carries into R#14 as the BIOS would; the
two cannot be told apart from outside. These rows (VC-1 HL $FFFF, S-BASE; VC-2 HL $3FFF, SCREEN 1,
R14 $00) check the emulator's VDP and that the call leaves the counter at its address + 1, nothing
more. Both ran in xva3 ("Measured" above).

**Open** [A]: NRDVRM's port $98 read before or after its interrupts come back on (VA-16 logs OUTs only; a handler
that reads VRAM would show it); the stack depth and time of each call (methods below).

**Methods for the open items.**
- *An interrupt during the call:* done for VA-16 ([xva16.asm](../../../probes/bios/spec/xva16.asm) above), BIGFIL's
  long fill across a frame (BF-8) still open on its page.
- *The time it takes:* the emulator's machine time, read by debugger breakpoints at the call and at
  the return, per machine.
- *The stack it uses:* the 128 bytes below SP set to marker words before the call; the lowest one
  overwritten after it gives the depth.
