<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `BLTVD` (sub-ROM $019D) — draw an array from a disk file

`BLTVD` draws an array from a file on disk, as `COPY "PICTURE.PIC" TO (x,y)` in BASIC.

| | |
|---|---|
| **In** | HL: `$F562`, where the parameters are |
| **Out** | carry: set when the size is wrong. The drawing is finished, and interrupts are on |
| **Changed** | AF, BC, DE, HL and IX |

| address | name | |
|---|---|---|
| `$F562` | FNPTR | the address of the file name |
| `$F566`, `$F568` | DX, DY | the destination |
| `$F56F` | ARG | the direction, as VDP register 45: bit 2 left, bit 3 up, 0 for right and down. All other bits 0 |
| `$F570` | LOGOP | the logical operation, 0 for a plain copy |

Each is a word, except ARG and LOGOP. An array starts with the width and the height, a word each. The dots follow without gaps, also between the rows: 2 in a byte in SCREEN 5 and 7, 4 in SCREEN 6, 1 in SCREEN 8. The call writes the width and height in the parameters, at `$F56A` and `$F56C`, and overwrites the address of the name at `$F562` and the word at `$F571`. So fill in the name again before the next call. Y counts through all pages: page 1 starts at 256.

The carry means that the width or height is 0, or larger than the screen (256 or 512 dots, 212 lines); nothing is drawn then. Dots past the right edge are not drawn.

The name is written as in BASIC, with quotes and a 0 at the end: `"A:PICTURE.PIC"`, 0. After an error the call does not return: BASIC's error routine takes over, through the hook `H.ERRO` (`$FFB1`) with the error in E: 13 when the quotes are missing, 53 when there is no such file, 55 when it is empty, 56 for a wrong name, 62 for a drive that isn't there. A program without BASIC has to set that hook. In the hook interrupts are off, and pages 0 and 1 have the slots they had at the call. Give the stack pointer its old value there and go on; a `RET` goes into BASIC's error routine.
It needs a disk drive whose disk ROM has started. While the cartridges are started that is not so yet.
Keep the parameters, the name and the data at `$8000` and up: page 1 was not tried.

This is a call in the sub-ROM: put its address, `$019D`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

- **In SCREEN 6 the original MSX2 draws the first dot in the colour of the third.** That is a mistake in its ROM, which the MSX2+ doesn't have. C-BIOS draws it right.

Otherwise none in the data and the errors, except that interrupts are on in the hook `H.ERRO`. C-BIOS leaves the address of the name in the parameters. The other registers return other values. Without a disk ROM, C-BIOS gives error 5; that was not measured on an original machine.

## On the turbo R

On the FS-A1GT and FS-A1ST: A, F, the block and the files are the FS-A1WSX's, on both models; what differs is VDP S#2 (read at a random moment) and case 16's unwritten window (power-on RAM) ([AE_trall/xsubbltd.out](../../../evidence/AE_trall/xsubbltd.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[BLTDV](BLTDV.md) (the inverse), [BLTVM](BLTVM.md), [BLTMD](BLTMD.md);
[block-transfer.md](../concepts/block-transfer.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubbltd.asm](../../../probes/bios/spec/xsubbltd.asm), [evidence/AE_xsubbltd_msx2.out](../../../evidence/AE_xsubbltd_msx2.out), decoded with the files read back from each machine's disk image by `probes/bios/xsubbltd.py` into [evidence/AE_xsubbltd_msx2_decoded.out](../../../evidence/AE_xsubbltd_msx2_decoded.out)). `[XD n]` = that run's case n.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

The block, the array and the recording: [block-transfer.md](../concepts/block-transfer.md).

**How it was called** [M]: from H.STKE (every ROM, the disk ROM included, initialised; BASIC's work area set
up), through EXTROM with IX = the entry, A $5A, F $01 (carry set), BC $BC0C, DE $DE0E, interrupts ON, block
fields the call does not name filled with garbage ($51 + offset), and H.ERRO hooked to record E and abandon the
case. Drive A held an image the probe's script made. Calls from MSX-DOS, or with interrupts off, were not made.
What each case records, and what it does not, is in [block-transfer.md](../concepts/block-transfer.md#how-the-disk-cases-are-recorded):
the block and the two bytes either side of it, LOGOPR, a 16 x 6 VRAM window, R#32-R#45 and S#2 — not the whole
VRAM, ACPAGE / DPPAGE, R#46 or the time taken.

#### Interface

- **In:** HL = $F562; FNPTR +0, a dummy +2, DX +4, DY +6, CDUMMY +12, ARG +13, LOGOP +14 [P A3 §3]. DX, DY
  read [M XD 10, 19, 25, 26: DX 40 / 252 / 47, DY 8 / 100]; LOGOP read [M XD 11, 25]; ARG read [M XD 26].
  Whether HL or the fixed $F562 is read is [A] (VD-10). FNPTR: a quoted name, then 0 [M XD 10, 28]; the name
  unquoted (`DM3.BIN`, 0) gives error 13 (Type mismatch) through H.ERRO, nothing drawn [M XD 32].
- **Out, normal return:** carry reset [P A3 §3; M XD 10-12, 14, 19, 23-28: entered with carry set, F $54 after].
  Interrupts ON after (entered on) [M]. **The VDP command has ended at return:** S#2's CE bit was clear at the
  first read after the return, before the probe's own wait [M XD 10-12, 14, 19, 23-28, on all three].
- **Registers on return (not a contract):** A $00, BC $0300, DE $F2C4, HL $0300, IX $56D3 in every normal return
  on all three references [M XD 10-12, 14, 19, 23-28], from one entry state (A $5A, BC $BC0C, DE $DE0E); IY
  carries over from earlier calls (its value changes after an error path, not by machine). A caller should treat
  every register but F's carry as destroyed [A].
- **Out, on an error:** a missing file calls H.ERRO with E = 53 [M XD 15], an unquoted name with E = 13 [M XD
  32]; interrupts OFF; nothing drawn, NX / NY and FNPTR's field not written, $F571-$F572 not written [M XD 15,
  32].

#### Behaviour

- **The file is an array:** NX (2), NY (2), then the dots. A file BLTDV wrote (DV1.PIC, SCREEN 8 8 x 4) was
  drawn exactly [M XD 10]; so were ARR.PIC, a 4 x 2 RAM array written to disk as raw bytes (no $FE header) [M
  XD 12], and LONGNAME.PIC, the same form under a 14-byte quoted name [M XD 28]. The SCREEN 5 DV5.PIC (7 x 3,
  packed over the array) was drawn as 7 dots a row; **the 8th dot of each row is left as it was** — 0 over a $00
  preset, 9 over a $99 preset [M XD 14, 27].
- **LOGOP is applied as given:** over a $55 preset, LOGOP 0 drew the dots as they are (IMP; AND / OR / EOR would
  not) [M XD 24] and LOGOP 3 drew each dot XOR $55 (EOR; OR, NOT or an off-by-one code would not) [M XD 25];
  over $FF, LOGOP 3 gave each dot XOR $FF [M XD 11]. The other codes and the T forms were not tried [A] (VD-06).
  LOGOPR ($FB02) is neither used nor written: preset to $0E (a no-op code), every case drew with the block's
  LOGOP and left LOGOPR $0E [M XD 10-12, 14, 19, 23-28].
- **ARG is obeyed:** ARG $04 (DIX) with DX 47 drew each row right to left, its first dot at x 47 [M XD 26].
  DIY, MXD and the other bits were not tried [A] (VD-08).
- **Past the right edge the dots are dropped:** DX 252 with NX 8: columns 252-255 of each row drawn with the
  row's first four dots [M XD 19]; nothing at x 0-15 of those rows or the rows below (a $99 window over x 0-15,
  Y 7-12, read back unchanged), no carry, no error [M XD 23]. R#44 ended at $43, the 4th dot of the last row,
  not $47: the call does not send the dots past the edge to the VDP at all [M XD 19, 23].
- **The block:** NX (+8) and NY (+10) := the file's NX, NY; FNPTR's field (+0, +1) := $8003, whatever the name's
  length — 9-byte names [M XD 10-12, 14, 19, 23-27] and a 14-byte one [M XD 28]; every other byte (CDUMMY,
  ARG, LOGOP, the dummy, DX, DY) left as given [M XD 10-12, 14, 19, 23-28]. What $8003 means is [A].
- **Past the block:** $F571-$F572 (in BUF, right after LOGOP) := $8003 [M XD 10-12, 14, 19, 23-28: preset $A4
  $A5]; $F55E-$F561 (before the block) are left [M].
- **The VDP's command registers after:** R#32-R#35 = the block's +0..+3 after the call, as masked by the VDP
  (FNPTR's field $8003 and the dummy: with the dummy $0123, R#34-R#35 = $23 $01) [M XD 10, 24], R#36 = DX, R#38 =
  DY advanced by NY [M XD 10, 25: 8 + 4, 100 + 4], R#40 = NX, R#44 = the last dot sent, R#45 = ARG [M XD 26: $04]
  — a CPU-to-VRAM transfer. R#46 (the command code) read $00 in every record, also where a command with a
  nonzero code must have run: it is not captured once the command has ended, so which command and code the call
  issued is not read [A] (VD-16).
- **An empty file** calls H.ERRO with E = 55 (Input past end); the block is left as given and $F571-$F572 := $8003 [M XD 39].
- **NX = 0 in the file:** nothing is drawn and the call returns with carry set [M XD 40]. The same for NY = 0, for 257 dots in SCREEN 5 and for 213 lines; 212 lines are drawn ([msx2calls_probe.out](../../../evidence/msx2calls_probe.out)).
- **SCREEN 6:** four dots in a byte. On the three MSX2s the first dot of the array gets the colour of its third; only that one, the next rows are right. The FS-A1WSX draws it right ([msx2calls_probe.out](../../../evidence/msx2calls_probe.out)).
- **The name** [M XD 41-48]: spaces before the opening quote are skipped and the closing quote may be missing; without a dot the
  characters after the eighth are the extension (`"LONGNAMEPIC"` is LONGNAME.PIC); after a full extension the rest is dropped
  (`"ARR.PIC.X"` is ARR.PIC). A second dot after a shorter extension (`"ARR.P.X"`) and a ninth character before the dot (`"LONGNAMEX.PIC"`: the X is the extension, so the dot is a second one) give error 56 (Bad file name), a drive the machine does not have (`"C:"`, `"1:"`) error 62 (Bad drive name).
- The three references agree in every other case [M].

### Open (not measured)

| case | inputs | state | what it separates |
|---|---|---|---|
| VD-02 | the data saved by BSAVE ... ,S | — | the other file layouts |
| VD-03 | name `"A:X.PIC"`, a string expression | — | the name syntax (unquoted: error 13, XD 32; BLTDV takes `"A:"`, XD 30) |
| VD-05 | a file shorter than its header claims | — | carry ("error in the parameters") vs error vs partial draw |
| VD-06 | LOGOP 1, 2, 4, 8-15, $13 | — | each operation, the T forms, the no-op codes, masking of bits 4-7 (0 and 3 measured, XD 24, 25) |
| VD-07 | DY ≥ 256 (page 1+); DY 1000 / DY 500 (SCREEN 7 / 8) + NY 50; DX 600 | — | page crossing; range check vs the VDP's masking; the VRAM end (the right edge: dropped, XD 23) |
| VD-08 | ARG DIY, bit 5 (MXD), bits 0, 1, 6, 7 | file data asymmetric in X and Y | the order of the rows; expansion RAM (DIX measured, XD 26) |
| VD-09 | FNPTR pointing inside the block / BUF | — | the name read before the block is reused vs after |
| VD-10 | HL ≠ $F562, a block at HL differing in every byte | — | HL read vs fixed (BLTDM reads HL) |
| VD-11 | — | SCREEN 1, 4, 7; FS-A1WSX SCREEN 10-12 | refused vs run; bytes per dot |
| VD-12 | — | a command running at entry (CE = 1) | waits vs overrides |
| VD-13 | — | a diskless MSX2 reference | error, carry, or crash |
| VD-14 | — | called from MSX-DOS with H.ERRO hooked | the error path outside BASIC |
| VD-15 | — | interrupts off; the control call; the whole VRAM diffed | the call's interrupt state vs the path's; nothing else written |
| VD-16 | — | R#46 read while the command runs (or the emulated time per case) | which command (LMMC / HMMC) and which code the call issues |
| VD-17 | — | ACPAGE ≠ DPPAGE, both ≠ 0 | absolute coordinates vs a page added; ACPAGE / DPPAGE written |
| VD-18 | — | the emulated time from just before to just after the call | the cost of the call (speed parity) |

The runs of C-BIOS: [AE_xhookorder.out](../../../evidence/AE_xhookorder.out).

The test is `make msx2stage-acceptance`.
