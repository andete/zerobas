<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Copying rectangles: the block transfer calls

BASIC's `COPY` moves rectangles between the screen, an array in memory and a file on disk. Seven calls in the sub-ROM do the same for machine code. Their names say
where to and where from: V is video memory, M is memory, D is disk, and the destination comes first.

| call | from | to |
|---|---|---|
| [BLTVV](../sub/BLTVV.md) | screen | screen |
| [BLTVM](../sub/BLTVM.md) | memory | screen |
| [BLTMV](../sub/BLTMV.md) | screen | memory |
| [BLTVD](../sub/BLTVD.md) | file | screen |
| [BLTDV](../sub/BLTDV.md) | screen | file |
| [BLTMD](../sub/BLTMD.md) | file | memory |
| [BLTDM](../sub/BLTDM.md) | memory | file |

They are for SCREEN 5 to 8, and SCREEN 10 to 12 on an MSX2+.

## The parameter block

The parameters are in memory from `$F562`, and HL points there. Each is a word, except the last three.

| address | BLTVV | BLTVM | BLTMV | BLTVD | BLTDV | BLTMD | BLTDM |
|---|---|---|---|---|---|---|---|
| `$F562` | SX | array | SX | file name | SX | file name | first address |
| `$F564` | SY | | SY | | SY | | last address |
| `$F566` | DX | DX | array | DX | file name | first address | file name |
| `$F568` | DY | DY | | DY | | last address | |
| `$F56A` | width | (written) | width | (written) | width | | |
| `$F56C` | height | (written) | height | (written) | height | | |
| `$F56E` | | | | | | | |
| `$F56F` | ARG | ARG | ARG | ARG | ARG | | |
| `$F570` | LOGOP | LOGOP | | LOGOP | | | |

- **SX, SY** and **DX, DY** are the corner to start at. Y counts through all pages: page 1 starts at 256.
- **ARG** is the direction: bit 2 goes left, bit 3 goes up, 0 is right and down.
- **LOGOP** is the logical operation: 0 a plain copy, 1 AND, 2 OR, 3 XOR, 4 NOT. Add 8 to skip dots of colour 0.
- The block lies in BASIC's buffer for typed lines, so fill it just before the call.
- In C-BIOS the calls with a disk file go through a small buffer behind the block. `COPY` in BASIC uses BASIC's free memory instead, which is several times as fast.

## The array

An array, and also a file that was saved from the screen, starts with the width and the height, a word each. Then come the dots, without gaps, also between the
rows: 2 in a byte in SCREEN 5 and 7, 4 in SCREEN 6, and 1 in SCREEN 8. So a picture of 32 by 16 dots takes 260 bytes in SCREEN 5 and 516 in SCREEN 8.
(The handbook's formula for SCREEN 8 divides by 2; that is wrong.)

## File names and errors

A name is written as in BASIC: quotes round it and a 0 at the end, `"B:TEST.PIC"`, 0. Without the quotes you get error 13.

After an error these calls don't return. BASIC's error routine takes over, through the hook `H.ERRO` (`$FFB1`), with the number of the error in E; 53 for a file that isn't there.
A program that wants to go on sets that hook. The calls can be used again afterwards.

## Related pages

[vdp-and-palette.md](vdp-and-palette.md); the MSX1 VRAM copies
[LDIRVM](../../bios/LDIRVM.md) / [LDIRMV](../../bios/LDIRMV.md).

## How it was measured

Taken from the published interface [P], plus the disk calls' measured shared
facts ([M], in "The disk forms", each cited to the call page that measured it). The [A]s elsewhere on this page
are the published interface's open questions; where a call page has measured one, the answer is on that page.
Tags and references as in [vdp-and-palette.md](vdp-and-palette.md#sources-and-tags).

`[M …]` marks a measured fact, `[P …]` a statement of the published documents and `[A]` an assumption.

### The parameter block in the handbook

Every call is entered with HL = $F562, the block's start, and the fields set there [P A3]. Whether
the calls read HL or the fixed address is [A]. The block lies inside BUF ($F55E, 258 bytes, the
line-input buffer) [P A4 BUF]. What BASIC's own line input does to it is a property of BASIC, not
of these calls: a machine-code probe cannot reach it, so it is outside these pages' measurable
set [A].

| address | size | BLTVV | BLTVM | BLTMV | BLTVD | BLTDV | BLTMD | BLTDM |
|---|---|---|---|---|---|---|---|---|
| $F562 | 2 | SX | DPTR (source in RAM) | SX | FNPTR | SX | FNPTR | SPTR |
| $F564 | 2 | SY | dummy | SY | dummy | SY | "SY", dummy | EPTR |
| $F566 | 2 | DX | DX | DPTR (destination in RAM) | DX | FNPTR | SPTR | FNPTR |
| $F568 | 2 | DY | DY | dummy | DY | dummy | EPTR | — |
| $F56A | 2 | NX | (from the data) | NX | (from the file) | NX | — | — |
| $F56C | 2 | NY | (from the data) | NY | (from the file) | NY | — | — |
| $F56E | 1 | CDUMMY | CDUMMY | CDUMMY | CDUMMY | CDUMMY | — | — |
| $F56F | 1 | ARG | ARG | ARG | ARG | — (but read) | — | — |
| $F570 | 1 | LOGOP | LOGOP | — | LOGOP | — | — | — |

All from [P A3 §1-§3]; "—" means the handbook names no field there for that call. BLTDV reads ARG all the
same, its direction and expansion-RAM bits included [M, [BLTDV](../sub/BLTDV.md)]. "dummy" and
CDUMMY are "not required to be set". Whether a call ever WRITES a field (BLTVM / BLTVD filling NX
/ NY from the data, a coordinate left advanced as the VDP leaves it) is [A].

### Coordinates, ARG and LOGOP

- Commands see VRAM as one coordinate space without page division: 256 or 512 dots wide; Y runs
  0-1023 in SCREEN 5 / 6 (four pages of 256 lines) and 0-511 in SCREEN 7 / 8 (two pages)
  [P 4§6.1, Fig 4.72]. The VDP's SX / DX / NX take 9 bits and SY / DY / NY 10 [P 4§6.5.7, Fig 4.91].
  Whether a call range-checks a larger value or lets the VDP drop the high bits is [A].
- A rectangle is a vertex (SX, SY) plus NX x NY, extended in the directions DIX / DIY give
  [P 4§6.4, Fig 4.73].
- ARG is "the same as VDP R#45" [P A3 §1]: bit 2 DIX and bit 3 DIY (the direction, X and Y),
  bit 4 MXS and bit 5 MXD (source / destination in expansion RAM); bit 7 is 0
  [P 4§6.5.7, Fig 4.91].
- LOGOP is the VDP's logical-operation code: 0 IMP, 1 AND, 2 OR, 3 EOR, 4 NOT; 8-12 the same with
  T (a source dot of colour 0 leaves the destination); 5-7 and 13-15 have no operation
  [P 4§6.3, Table 4.6]. In BASIC the codes are PSET, PRESET, XOR, OR, AND and their T forms
  [P 2§2.4, Table 2.7]. LOGOPR ($FB02) is the graphics calls' own cell [P A4 LOGOPR]; whether a
  BLT call reads or writes it is [A].
- The VDP has high-speed commands, in byte units, and logical ones, in dot units [P 4§6.2,
  Table 4.5]; only the logical ones carry the operation in R#46's low bits (LMMM: [P 4§6.5.7,
  Fig 4.91]; HMMM is started by writing $D0 [P 4§6.5.3]). Which a call issues is [A].
- VDP commands are guaranteed only in GRAPHIC 4-7 (SCREEN 5-8) [P 4§6.2]. What a BLT call does in
  SCREEN 0-4 is [A]. The FS-A1WSX (MSX2+) has a later VDP with further modes (SCREEN 10-12) and
  registers the MSX2 handbook does not cover; how the calls behave there is measured [below](#screen-10-12).
- A command sets S#2's CE bit while it runs [P 4§6.2]; at its end the VDP leaves SY / DY advanced
  by the lines done (back for DIY = 1) and NY reduced when it met the screen edge, the other
  command registers unchanged [P 4§6.7, Table 4.7]. Whether a call returns before the command
  ends is [A].

### The array format (RAM and disk)

- An array begins with 4 bytes: NX (2 bytes), then NY (2 bytes); the dots follow [P A3 §2].
- Its size, rounded up, is NX x NY / 4 + 4 in SCREEN 6 and NX x NY / 2 + 4 in SCREEN 5, 7 and
  — as the handbook prints it — also SCREEN 8 [P A3 §2]. SCREEN 8 shows 256 colours at once
  [P 4§3.9], which needs a byte per dot [A]; whether "/ 2" there is a misprint the reference
  corrects is [A].
- "Rounded up" over the whole array, or per row, and how a row starting mid-byte is packed, are
  [A].

### SCREEN 10-12

In SCREEN 10 (YJK with palette colours) and SCREEN 12 (YJK) BLTVV, BLTVM and BLTMV move plain bytes, exactly as in SCREEN 8: six
logical operations, an overlapping copy and one over the right edge give the same bytes in all three modes on the FS-A1WSX [M]
([xbltyjk.asm](../../../probes/bios/spec/xbltyjk.asm), 37 cases,
[evidence/AE_xbltyjk_msx2.out](../../../evidence/AE_xbltyjk_msx2.out)). Unlike the calls that draw, they do not keep SCREEN 10's YJK
bits. C-BIOS does the same.

### The disk forms

- FNPTR points at a file name written as BASIC writes it: a quoted string, then a 0 byte (the
  handbook's example: `"B:TEST.PIC"`) [P A3 §3].
- On an error, control jumps to the BASIC interpreter's error handler; a program calling from
  MSX-DOS or a cartridge sets the hook H.ERRO ($FFB1) to handle it [P A3 §3]. That the hook is
  reached before BASIC state is changed, which errors occur with which numbers, and what is left
  open (the file, the FCB) are [A].
- The file's layout (a BSAVE-style header, or the 4-byte array header only) is not given [A].
  Calls made with no disk BASIC present (a diskless machine) are [A].
- **Measured** (the HB-F900, NMS 8250 and FS-A1WSX alike; the rules and citations are on the four
  pages, [BLTDV](../sub/BLTDV.md) first): a BLTDV file is the array exactly (NX, NY, the dots, no $FE header) —
  SCREEN 8 one byte a dot, SCREEN 5 two dots a byte packed over the whole array, not per row — and BLTVD draws
  such a file whoever wrote it [M]. BLTDM / BLTMD move raw bytes with no header of their own [M]. A quoted name
  works; the same name unquoted gives error 13 (Type mismatch) in all four calls [M: BLTDM, BLTDV, BLTVD, BLTMD
  each]. A missing file gives error 53 (BLTVD, BLTMD) [M]; a disk error (full, write-protected, no disk) was not
  tried [A]. Errors reach H.ERRO with E = the BASIC error number; a caller that abandons the call there can call
  again at once [M]. All four write the two bytes after the block, $F571-$F572: SPTR after BLTDM / BLTMD moved
  data, $8003 after BLTVD / BLTDV [M]; and none uses or writes LOGOPR [M].

### How every BLT case is recorded

This is the **target**: what a case must record before the claims below can be called checked. The probes do
not all record all of it yet; what a probe actually records is stated per probe (for the disk calls, in the next
section), and each page's open list names what is still missing. A claim a probe did not record is not measured,
whatever this list says.

The probes run under openMSX; the emulator's debugger may read the VDP's registers, which the
CPU cannot (registers are readable state; ROM bytes are not, [allowed-sources](../../allowed-sources.md)).
Every case runs on all three references, one record column per machine; the FS-A1WSX's result is
its own reading, never assumed from the MSX2 machines (see
[vdp-and-palette.md](vdp-and-palette.md#sources-and-tags)). The target, for every case of every BLT page:
- presets ALL of VRAM (and the expansion RAM where the machine has it) with address-dependent
  garbage distinct per page, and records it whole after the call by debugger read — so "does not
  touch VRAM" is checked, not assumed;
- presets $F55E-$F572 (the block and its neighbours) with distinct garbage around the case's
  fields, and records it after — so every field the call writes back shows;
- presets LOGOPR ($FB02), ACPAGE / DPPAGE (different from each other) and records them after;
- records R#32-R#46, S#2 and R#14 by debugger snapshot, every register, F, and the interrupt
  state (read twice);
- records the emulated time between a probe point just before the call and one just after (the
  only witness for which command was used when the dots agree);
- runs a **control call** through the same EXTROM path — a sub-ROM entry with no VDP or disk
  effect (GSPSIZ) — so the interrupt state the path leaves is told from the call's own;
- for the disk calls, uses a disk image the probe made, reads the resulting file back byte for
  byte, and hooks H.ERRO to record E and return.

### How the disk cases are recorded

What [xsubbltd.asm](../../../probes/bios/spec/xsubbltd.asm) records for each case of
[BLTVD](../sub/BLTVD.md), [BLTDV](../sub/BLTDV.md), [BLTMD](../sub/BLTMD.md) and [BLTDM](../sub/BLTDM.md),
on all three references and C-BIOS's three MSX2 builds:
- every register and F after the return (or at H.ERRO), the interrupt state (read twice), and whether H.ERRO
  was reached with which E;
- the block $F562-$F570, preset with the case's fields and garbage elsewhere; its neighbours $F55E-$F561 and
  $F571-$F572, preset $A0-$A5; LOGOPR ($FB02), preset $0E (a no-op code);
- S#2 at the first read after the return, before the probe waits for CE = 0; then, after that wait, R#0-R#63,
  S#0-S#15 and the palette by debugger snapshot;
- a 16 x 6 VRAM window (preset for BLTVD, read only over BLTDV's source) or 96 bytes of RAM (preset $EE round
  BLTMD's SPTR; BLTDM's source; BLTDM's block at HL);
- the files on drive A after the run, read back from the image by `probes/bios/xsubbltd.py decode`.

It does **not** record: the whole VRAM, ACPAGE / DPPAGE (never preset), R#46 (it reads $00 once a command has
ended, so the command the call issued is not seen), the emulated time of the call, a control call through the
same path, or any call made with interrupts off. Each of those is an open row on the pages.

### States the measurements must desync (shared)

- **HL ≠ $F562,** with a valid block at $F562 and one at HL that differs in EVERY byte, the
  dummies and CDUMMY included.
- **The block crossing a page or the screen edge** on the source side and on the destination side
  (SY in another page than DY), with ACPAGE ≠ DPPAGE, both ≠ 0 (the coordinates are absolute
  [P 4§6.1], so a call that adds either disagrees); the VRAM end in SCREEN 5 / 6 (Y 1023) and
  7 / 8 (Y 511).
- **Values past the VDP's bits:** DX / SX ≥ 512, DY / SY ≥ 1024, and SCREEN 5's DX ≥ 256: a
  range check (carry, nothing done) vs the VDP's masking (drawn at the value mod 512 / 1024).
- **Overlap of source and destination,** with each DIX / DIY, and data asymmetric in both X and Y
  so a mirrored copy cannot pass as a straight one.
- **LOGOP:** each code 0-15, values with bits 4-7 set ($13, $40), T forms with a source holding
  colour 0 and others.
- **ARG:** bits 4-5 (expansion RAM), and bits 0, 1, 6, 7 set.
- **Mid-byte rows:** odd X on the screen side in SCREEN 5 and 6 (2 and 4 dots a byte).
- **Screen mode:** SCREEN 5, 6, 7, 8; SCREEN 1 and 4; on the FS-A1WSX also SCREEN 10-12.
- **A command already running** (CE = 1) at entry.
- **After a disk error,** a second, valid call (a leaked FCB or open file shows there).
