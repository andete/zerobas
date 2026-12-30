<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CLS` (sub-ROM $0115) — clear the screen

`CLS` clears the screen, in every mode. The handbook calls it CLSSUB. The main ROM's [CLS](../../bios/CLS.md) uses this call.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing |
| **Changed** | AF, BC, DE, HL, IX |
| **Uses** | `BAKCLR` (`$F3EA`): the colour; `ACPAGE` (`$FAF6`): the page |

In SCREEN 0 and 1 the cursor goes to the top left and the function keys are drawn again if they are on. In SCREEN 5 and up 212 lines of the active page are filled; a logical operation
in `LOGOPR` doesn't count.

In SCREEN 2 to 4 the border gets the colour of `BDRCLR`, also in the copy `RG7SAV`.

SCREEN 0 and 1 leave interrupts as they were. With the function keys on, an MSX2 switches them on. In the other modes they are on after the call.

This is a call in the sub-ROM: put its address, `$0115`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None on the screen. A and F return other values. Where the MSX2 and the MSX2+ differ, C-BIOS follows the MSX2.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xsubcls.out](../../../evidence/AE_trall/xsubcls.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The screen-modes page](../concepts/screen-modes.md); [CLRTXT](CLRTXT.md); [SETPAG](SETPAG.md);
[CHGMOD](CHGMOD.md); MSX1 [CLS](../../bios/CLS.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubcls.asm](../../../probes/bios/spec/xsubcls.asm), [evidence/AE_xsubcls_msx2.out](../../../evidence/AE_xsubcls_msx2.out), decoded by [xsubcls_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubcls_decode.py) into [evidence/AE_xsubcls_msx2_decoded.out](../../../evidence/AE_xsubcls_msx2_decoded.out)). `[XC n]` = that run's case n (0-36; 21-36 added 2026-11-23).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- In: none [P App. 1, SUB-ROM CLSSUB] — unlike the main-ROM CLS, whose input is "set zero flag"
  [P App. 1, main-ROM CLS]. Whether the sub-ROM entry tests Z, [A].
- Out: none; all registers may change [P App. 1, SUB-ROM CLSSUB]. (The main-ROM CLS lists only
  AF, BC, DE [P App. 1].)
- Interrupts on return: see Measured.

**Behaviour.**
- SCREEN 0 / 1: the name table := spaces, the cursor home, LINTTB rebuilt, and the function key line drawn if it is on.
  SCREEN 2 / 3 / 4: the pattern (and colour) tables filled; the cursor cells stay [M C 0-4, 42].
- SCREEN 5-8: fills 212 lines of the page ACPAGE from BAKCLR, whatever R#9 and LOGOPR say [M C 5-8, 27-33].
- SCRMOD above 8: as SCREEN 5 [M C 44-49].
- TEXT 2: 24 rows of 80 spaces ($0000-$077F); the blink table is left where it was looked at ($0800-$08EF, four
  8-byte samples) [M C 34, 35].

**Measured** [M] (the same on all three references; FORCLR $3A, BDRCLR $F9, BAKCLR as said; per case three 16-byte
windows preset $5A -- the ones read are named below):
- SCREEN 0 / 1: the name table := spaces ($20), its start and last 16 bytes ($0000 / $03B0, $1800 / $1AF0), the 16
  past it left [XC 5-8].
- SCREEN 2: the patterns := $00 and the colour table := **BAKCLR, the whole byte** ($06 / $C5) -- read at the start
  of both [XC 9, 10] and at their last 16 bytes ($17F0, $37F0) [XC 21]; $3800 just past the colour table left; the
  name table left [XC 9, 10].
- SCREEN 3: the patterns := **(BAKCLR << 4) OR BAKCLR** ($66 / $D5 -- shifted, the high nibble not masked) [XC 11,
  12]; the fill ends at $05FF: $05F0 filled, $0600 and $07F0 left [XC 22]; the name table ($0800) left.
- SCREEN 5 / 7: the bitmap := **(BAKCLR rotated by 4) OR BAKCLR** ($66 / $DD) [XC 13, 14, 17, 18]. SCREEN 6: that
  value OR itself rotated by 2 -- BAKCLR $00 / $01 / $02 / $03 / $06 / $C5 give $00 / $55 / $AA / $FF / $FF / $FF
  [XC 15, 16, 23-26]: the rule, not a constant $FF; right as a 2-bit colour for BAKCLR 0-3 only. SCREEN 8: BAKCLR
  ($06 / $C5) [XC 19, 20].
- 212 lines in SCREEN 5-8 (the bytes after $69FF / $D3FF untouched) [XC 13-20].
- The mode is SCRMOD's: with the VDP and the register copies in SCREEN 5 and SCRMOD 0, CLS wrote spaces at $0000 /
  $03B0 and left the bitmap at $69F0 [XC 36].
- Interrupts: SCREEN 2-8 return with them ON from a DI entry [XC 9-20]. SCREEN 0 KEEPS the entry state: off from a
  DI entry [XC 5, 6], on from an EI entry [XC 33]; SCREEN 1 returns off from a DI entry [XC 7, 8] (EI entry not run).

`C n` = [xsubcls2.asm](../../../probes/bios/spec/xsubcls2.asm) case n, the same on all three references but for one byte
([evidence/AE_xsubcls2_msx2_decoded.out](../../../evidence/AE_xsubcls2_msx2_decoded.out)):
- **The fill bytes** above hold for more colours: BAKCLR $0F / $4A give $FF / $EE in SCREEN 5 and 7; $04 / $08 / $4A give
  $55 / $AA / $FF in SCREEN 6 [M C 18-26]. SCREEN 4 is filled as SCREEN 2 [M C 4, 13].
- **The page** is ACPAGE; DPPAGE does not count [M C 27-30].
- **SCRMOD 9, 10, 12 and $FF** fill as SCREEN 5 does, 256 pixels wide: in SCREEN 7 only the left half of each line
  [M C 44-48]. With the VDP in SCREEN 2 the tables' starts and ends stay [M C 49].
- **The tables** come from NAMBAS (not TXTNAM), GRPCGP and MLTCGP [M C 38-41]; the 80-column size starts at LINLEN 41
  [M C 36, 37].
- **Interrupts:** SCREEN 0 and 1 keep the entry state, SCREEN 2 and up return with them on [M C 0-17]. With the key line
  on, a DI entry in SCREEN 0 comes back with interrupts on from the two MSX2s and off from the FS-A1WSX [M C 42].

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

**R#7, HL and BC** [M] ([subrom_same_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/subrom_same_probe.py), through the main ROM's CLS; the same on an
NMS 8250, FS-A1, HB-F1XD and FS-A1WX): SCREEN 2, 3 and 4 also write BDRCLR to R#7; the other modes leave R#7 alone. The main ROM's CLS
keeps HL in every mode and BC in SCREEN 5-8.

### Open (not measured)

Recorded per case: registers, F set apart from A (§3a), interrupt state, CSRX / CSRY, LINTTB,
R#0-R#46, S#2, all copies, the palette, VRAM over 128 KB (block sums plus each page's first and last
line and the lines 192-255 of each page).

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| CL-Z | Z set / clear, A and carry set independently | SCREEN 0 and 5 | Z gate present in the sub-ROM entry or not | ? | ? | ? |
| CL-YJK | BAKCLR | SCREEN 10, 11, 12 | the fill byte | n/a | n/a | SCREEN 11, 12: as SCREEN 8; SCREEN 10: BAKCLR × 16 + 8 [M xsc10, xyjk] |
| CL-BUSY | SCREEN 5, 8 | a long VDP command running (S#2 CE = 1) at entry | waits vs overwrites | ? | ? | ? |
| CL-80 | SCREEN 0, LINL40 80 | blink table garbage | 1920 / 2160 cells cleared; blink table cleared or not | ? | ? | ? |
| CL-SPR | SCREEN 5 | sprite tables at $7400-$7FFF garbage | sprite / palette tables beyond line 212 kept | ? | ? | ? |
| CL-CMD | SCREEN 8, LOGOPR 0 (IMP) and 3 (XOR) | R#32-R#46 garbage; bitmap garbage | command registers after; LOGOPR used (XOR leaves garbage-dependent bytes) or not | ? | ? | ? |
| CL-PAL | each | palette non-default | untouched | ? | ? | ? |
| CL-MAIN | main-ROM $00C3, Z set | same | the *3 claim by a breakpoint on the sub-ROM entry and on EXTROM ($015F) as a call trace | ? | ? | ? |

The runs of C-BIOS: [AE_xsubcls2_msx2.out](../../../evidence/AE_xsubcls2_msx2.out).

The test is `make msx2stage-acceptance`.
