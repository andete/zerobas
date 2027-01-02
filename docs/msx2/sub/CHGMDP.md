<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CHGMDP` (sub-ROM $01B5) — change the screen mode and reset the palette

`CHGMDP` switches the screen to another mode, as [CHGMOD](CHGMOD.md), and resets the palette to the start-up colours, as [INIPLT](INIPLT.md).

| | |
|---|---|
| **In** | A: the mode, 0 to 8 |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF, BC, DE, HL, IX |
| **Kept** | IY and the other register set |

With a mode of 9 or more the screen stays as it is, but the palette is still reset.

It changes the mode as [CHGMOD](CHGMOD.md) does, so it does not come back either while the line interrupt is on; that page says what to do.

This is a call in the sub-ROM: put its address, `$01B5`, in IX and call [EXTROM](../main/EXTROM.md).

The call waits until the VDP has just finished a picture, and sets the palette after that ([measured](../../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second.

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every register, VRAM sum and work-area byte is the FS-A1WSX's, on both models. What differs is the machine and the timing, not the call: $FFF8 = $FF as the boot leaves it (the A1WSX $00; no screen-mode call touches it), VDP S#2 read at a random moment, R#36 = $80 before case 0 (the boot's last VDP command), power-on cells, and one JIFFY count in xmode2 case 27 ([AE_trall/xmode.out](../../../evidence/AE_trall/xmode.out), [AE_trall/xmode2.out](../../../evidence/AE_trall/xmode2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The screen-modes page](../concepts/screen-modes.md); [CHGMOD](CHGMOD.md); [INIPLT](INIPLT.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xmode.asm](../../../probes/bios/spec/xmode.asm), [evidence/AE_xmode_msx2.out](../../../evidence/AE_xmode_msx2.out), decoded by [evidence/xmode_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xmode_decode.py) into [evidence/AE_xmode_msx2_decoded.out](../../../evidence/AE_xmode_msx2_decoded.out); round 2 [xmode2.asm](../../../probes/bios/spec/xmode2.asm), [evidence/AE_xmode2_msx2.out](../../../evidence/AE_xmode2_msx2.out), decoded by [evidence/xmode2_decode.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/xmode2_decode.py) into [evidence/AE_xmode2_msx2_decoded.out](../../../evidence/AE_xmode2_msx2_decoded.out)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Case numbers as on [CHGMOD](CHGMOD.md#the-specification): `[M xmode r]` round 1, `[M xmode2 n]` round 2 (palette
:= 16 non-default entries and VRAM := $5A before the call). The three references agree on every output.

**Interface.**
- In: A = the screen mode, 0 to 8 [P App. 1, SUB-ROM CHGMDP]; A 0, 5 and 8 measured [M xmode2 9-11; xmode 22].
- Out: A $07, F $10, BC $0001, DE $1007; IX the entry ($01B5) for A 5 / 8, $000C for A 0; IY and the alternates kept
  [M xmode2 9-11]. Registers: all may change [P App. 1, SUB-ROM CHGMDP].
- Interrupts on return: **ON**, after a DI entry and after an EI entry [M xmode2 9-11; xmode 22] -- unlike CHGMOD,
  which returns them as entered.

**Behaviour.**
- The mode: as CHGMOD with the same A -- the same VDP registers, copies and cells [M xmode2 9 vs 0, 11 vs 5 (equal
  but for the inputs the cases set differently: colours, RG9SAV); xmode 22 vs 5].
- The palette: all 16 entries := the default palette, the same for A 0, 5 and 8 (SCREEN 8 included): entries 0-15
  (R·16 + B, G) = 00 00, 00 00, 11 06, 33 07, 17 01, 27 03, 51 01, 27 06, 71 01, 73 03, 61 06, 64 06, 11 04, 65 02,
  55 05, 77 07 [M xmode2 9-11].
- Saved in VRAM at the **new** mode's palette table [P App. 1, INIPLT; App. 5]: $0400 for A 0, $7680 for A 5,
  $FA80 for A 8 hold the 16 entries, 2 bytes each in the order above (the first 6 entries read back), and exactly
  **32** bytes are written there (VRAM counts: CHGMOD's + 32) [M xmode2 9-11]. App. 5's 48-byte bound is not filled.
- So "CHGMDP = CHGMOD then INIPLT" holds for the VDP, the cells, VRAM and the palette; the outputs that differ are the
  registers on return and the interrupt state (CHGMOD: as entered; CHGMDP: on) [M xmode2 9-11 vs 0, 5].

**Round 2** [M] (2026-12-22, 113 cases over the palette calls, [xplt2.asm](../../../probes/bios/spec/xplt2.asm),
[evidence/AE_xplt2_msx2_decoded.out](../../../evidence/AE_xplt2_msx2_decoded.out); all three references agree in every case):

- A 0 to 8: CHGMOD, then INIPLT in the new mode: the palette and its table there, page 0 (ACPAGE is 0 afterwards).
- A 9, $80 and $FF: the mode stays, the palette and its table are still reset.
- Out: A $07, F $10, interrupts on. BC, DE and HL were not compared.

### Open (not measured)

Recorded per case: as [CHGMOD](CHGMOD.md#open-not-measured) (the palette and the palette table included).

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| IE | A 0 | entered once with DI, once with EI | interrupt state on return | on / on [M xmode2 9, 10] | on / on | on / on |
| CP-YJK | A = 10..12 on the MSX2+ | — | palette in YJK modes (CHGMOD ignores 10-12); A 0-8 from [SCREEN 10-12](../concepts/screen-modes.md#screen-10-12) ends them [M xyjk] | ? | ? | ? |

The test is `make msx2stage-acceptance`.
