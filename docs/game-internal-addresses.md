<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example" -->

# Game programs that call undocumented ROM addresses

> **Status (2026-11-01):** a catalogue, not a plan. Joost, 2026-11-01:
> *"record these expected internal addresses (game + which address, no
> further investigation needed now) but we can't already be compatible with
> all of them yet. We still have completeness and correctness and size
> constraints already as big challenges."*

Some games on tape call into the MSX BIOS or the BASIC ROM at addresses
that are not published entry points. The addresses are interpreter or BIOS
internals that only disassemblies describe, which this project does not use
(see [allowed-sources.md](allowed-sources.md)). zerobas's code is laid out
differently, so a call to such an address lands in unrelated code. The
game typically resets or stops with an error.

Each address below was found black-box: we ran the game on the Philips
VG-8020 and on zerobas and logged where the program counter went from RAM
into ROM (PC values only, never a ROM or game byte).

## Supported: an entry at the same address

Each was characterised black-box on the VG-8020 (registers and published
work-area cells in, the same out) and given its own entry at that address
(D-BASICINT, D-BASICINT2, D-BIOSINT, D-AVTAK, D-CARTCOLL).

| Title | Address | Where | Note |
|---|---|---|---|
| Punch & Judy | $73AC, $3297 | BASIC ROM | runs a stored BASIC program after a BLOAD,R |
| Loopy Laundry | $73AC | BASIC ROM | as Punch & Judy (the rest of its calls: below) |
| Harry Fox | $6CF3, $3297 | BASIC ROM | |
| Demonia | $72E9, $72D4 | BASIC ROM | reads its tape through them, per block and per byte |
| A View to a Kill | $73E5 | BASIC ROM | the PLAY statement's body |
| Buck Rogers, Congo Bongo (tapes), a cartridge from a private collection | $73E8 | BASIC ROM | the same body, three bytes further, past the hook's call |
| Head over Heels | $4EF8 | BASIC ROM | reached by a `ret` from the game's own code |
| Animal Land | $3193 | BASIC ROM | IMULT, published in the MSX2 Technical Handbook: HL = DE times HL |
| A ray-tracing demo on disk (MSX2) | $31E6 | BASIC ROM | IDIV, published in the MSX2 Technical Handbook: HL = DE divided by HL |
| A cartridge from a private collection (it fails on a turbo R) | $323A | BASIC ROM | IMOD, published in the MSX2 Technical Handbook: HL = the remainder of DE divided by HL. DE = twice the remainder, on six originals ([imod_probe.out](../evidence/imod_probe.out)) |
| A cartridge from a private collection (it needs it on a turbo R) | $401C | BASIC ROM | the `WAIT` statement, HL = its text. The cartridge calls it with HL at bytes that are no `WAIT`, and goes on from the error hook H.ERRO ([cartentry_probe.out](../evidence/cartentry_probe.out)) |
| A cartridge adapted to the turbo R | the target of $0038 | BIOS | looks for `CALL $FD9A` (H.KEYI) in the first 256 bytes of the interrupt routine, takes the address in the instruction behind it, and copies three bytes from there over that instruction. So there has to be a `CALL` to a routine that starts with `IN A,($99)`: zerobas has that on the turbo R only |
| MSX-FAN Fandom Library 1, 2, 3 | $6B9C, $6C1C, $4253, $6AFA, $4AFF | BASIC ROM | a CALL statement and a device of the cartridge's own, which load programs in tokens |
| Buzz Off, Shark Hunter | $0D12 | BIOS | the reference's keyboard scan |
| Nextor 2.1 and 3.0 (the kernel's start) | $0D89 | BIOS | handles the keys of one row as if they were just pressed, the lowest bit first: A = the keys, B = 11 minus the row; BC, DE and HL are kept. Nextor looks which character a key gives: [keysdown_probe.out](../evidence/keysdown_probe.out) |
| Color Tochika, Color Midway, Gokiburi Daisakusen (cartridges, one maker) | $39AE | BASIC ROM | the word for `PLAY` in the reference's table of statement addresses ($392E and up). The game fetches it and jumps there with HL at its string. zerobas has its own table at the same place, a word for each token $81 to $D8 |
| Double Rainbow (cartridge) | $39AE | BASIC ROM | the same word, called through `CALBAS`. That puts the BASIC ROM in $4000-$7FFF only for an address in that range, so the words for `PLAY` and `CALL` are always addresses there |
| A disk game of 2017, on MSX2 | $39C0 | BASIC ROM | the word for `CALL` in the same table. The game calls that address through `CALBAS`, with HL at the text of a statement of its own |
| The same game | $268C, $2F5C, $2F8A | BASIC ROM | the math pack's `DECSUB` (`DAC` minus `ARG`), `XDCOMP` (`DAC` against `ARG`: A = $FF, 0 or 1) and `FRCINT` (`DAC` to an integer): [dblentry_probe.out](../evidence/dblentry_probe.out), [frcint_probe.out](../evidence/frcint_probe.out) |
| The same game | $6EC6 | BASIC ROM | the `BLOAD` statement, HL at its text in the line buffer. It comes back to its caller, and so does `BSAVE` ($6E92): [bloadcall_probe.out](../evidence/bloadcall_probe.out) |
| The same game | $013D | BIOS | `SETPAG`'s address in the sub-ROM, called in the main ROM. There it is the last byte of the jump at $013B: on the originals and in zerobas an instruction that does no harm, and then `RDVDP` |
| A disk game of 1992, on MSX2 | $4666 | BASIC ROM | CHRGTR. Its music driver, on `CMD`, calls it to the end of the statement, past the numbers in it: [chrgtrnum_probe.out](../evidence/chrgtrnum_probe.out) |
| The disk ROMs of five makers, for the record's number of `GET` and `PUT` | $289F, $30D1, $5432 | BASIC ROM | the math pack's `DECDIV` (`DAC` divided by `ARG`), its `INT` behind the test of the type, and FRMQNT ($542F) behind its evaluation: DE = the value in `DAC` as an address. The first two are called with the disk ROM in page 1: [dbldiv_probe.out](../evidence/dbldiv_probe.out) |
| 43 cartridges made from BASIC programs with one compiler | $629A | BASIC ROM | clears as `RUN` does: the caller sets `TXTTAB`, `VARTAB`, `MEMSIZ` and `STKTOP` first. The five oldest also use $7E6B, the layout `MAXFILES` makes, and $5F5D; a calibration cartridge calls $7E6B with what `ENASLT` left in `A`, and a count above 128 makes one file block. What goes in and comes out: [cartentry_probe.out](../evidence/cartentry_probe.out) |
| The same cartridges | $0BF2 (MSX1), $0B98 (MSX2 and later) | BASIC ROM | HL = the place in video memory of the character in column H, row L |
| The same cartridges | $26FA, $3425, $3426, $4D86, $7810 | BASIC ROM | $26FA makes the number in `DAC` normal and rounds it; $3426 gives its text in the format A, B, C of `PRINT USING`, $3425 without a format; $4D86 goes on at HL; $7810 tells which event the word behind `ON` names: [cartentry2_probe.out](../evidence/cartentry2_probe.out) |
| The same cartridges | $57F5, $58FC, $5912, $58C1, $59E3, $5B19 | BASIC ROM | `PSET`, a line, a box, a filled box, `PAINT` and `CIRCLE` behind the reading of their text: the coordinates in BC and DE or in the graphics cells. On an MSX2 original $58C1 does not draw a box in `SCREEN 5` and up; zerobas does |
| X-BASIC (BASIC-kun), the compiler behind `CALL TURBO ON` | $266E | MSX2 sub-ROM | `PAINT` in `SCREEN 5` and up: BC = X, DE = Y, the colour in `ATRBYT`, the border's in `BRDATR`, 0 to 255 in every mode; HL is kept. X-BASIC also uses $57F5, $58C1, $58FC, $5912, $59E3, $5B19, $5F5D and $7810 above, the last one for `ON SPRITE GOSUB` and its like, and the published $406F and $5EA4; no other address of BASIC: [msx2calls_probe.out](../evidence/msx2calls_probe.out) |
| 35 cartridges of one Arabic publisher | $593C | BASIC ROM | a line once more: from BC and DE to `GXPOS` and `GYPOS` in the colour of `ATRBYT`, whatever A and HL hold ([cartentry2_probe.out](../evidence/cartentry2_probe.out)). The originals leave other values in the registers and in `GXPOS` and `GYPOS`; the cartridges set them anew |
| A homemade disk ROM (Tablacus DISK ROM Lite), used for disks in a cartridge | $7D17 | BASIC ROM | BASIC's start-up from `H.RUNC` on: the program area made empty from `BOTTOM` on, `H.RUNC`, the title, `Ok`; `HIMEM`, `MEMSIZ` and `STKTOP` stay as they are ([startentry_probe.out](../evidence/startentry_probe.out)). At this address since 2026-12-29. |
| Programs compiled with a BASIC compiler in a cartridge (`CALL TURBO ON`) | $5F5D, $401B | BASIC ROM | $5F5D finds a variable by its name without making it; $401B comes back at once, with every register kept |
| Five of the same cartridges | five bytes behind `CHPUT`'s call of `H.CHPU` | BIOS | they go on there from the hook, past the test of the screen mode, to write text in `SCREEN 2` |
| BeeZ | stack | start of a cartridge | takes its entry in `SLTATR` ($FCC9) from the stack when its INIT is called, 10 bytes above the stack pointer, to give itself a `CALL` statement: [initstack_probe.out](../evidence/initstack_probe.out) |
| GraCo | $0040 | BIOS | calls the last byte of the `INIFNK` jump for `DISSCR` ($0041), so that byte must be a harmless instruction; ours is $0D (`dec c`) |
| 1942 (cartridge) | $016B | BIOS, on an MSX1 only | on an MSX2 this is the published [BIGFIL](msx2/main/BIGFIL.md); the game calls it on an MSX1 too, where the VG-8020 comes back with the stack intact. zerobas has a `ret` there |
| A text adventure of 2020 (cartridge) | $0115 | BIOS | one past FETCHC ($0114), so the CPU takes the address in the jump there for instructions. In zerobas that address, $0D85, is two instructions that do no harm: [oddcall_probe.out](../evidence/oddcall_probe.out) |
| Three demos of 2026 (cartridges) | $0171 | BIOS, on an MSX1 only | on an MSX2 this is the published [NSETWR](msx2/main/NSETWR.md). On an MSX1 it comes back: [oddcall_probe.out](../evidence/oddcall_probe.out) |
| Boing Boing (cartridge) | $1504 | BIOS | a music queue's block: A = the queue, and on return HL = its block in the table at `QUEUES`, A and C = its distance, B = 0. From the MSX2 on the originals have this two instructions earlier, so there $1504 gives the distance 2 * A + B: [bioscome_probe.out](../evidence/bioscome_probe.out) |
| A cartridge of 1986 | $0800 | BIOS | it returns there by mistake, with a value left on its stack. The originals come back, and zerobas has a `ret` there: [bioscome_probe.out](../evidence/bioscome_probe.out) |

## Recorded, not supported

| Title | Addresses | Where |
|---|---|---|
| Buzz Off, Shark Hunter | about 90 addresses in $0748–$0820 and $0D12–$126B, plus $0468, $046B, $046E (only the ranges were recorded) | BIOS |
| Loopy Laundry | $4604 $4649 $4669 $4B02 $4C70 $4CA9 $4DDC $593F $5EAC $629D $62A4 $62B2 $62F3 $6686 $67F1 $6AB6 $6AF9 $6B12 $6C48 $6F18 $6F92 $732B $732E $7331 $79CF, and $3002 | BASIC ROM |
| Loopy Laundry | $01C4, $1462, $1B49, $18E8 | BIOS |
| Loopy Laundry | $2010 | the font |
| Dizzy Dice | $0B15, $05D2, $0602 | BIOS |
| Miner Machine | $0849 | BIOS |
| Reflex | $0744, $1253 | BIOS |
| Don Quijote | $7980 (and $73AC, supported) | BASIC ROM |
| Introduzione al Basic | $6678 | BASIC ROM |
| Megachess | $37FD | BASIC ROM |
| Curso de Basic | $15DF, $167E, $16AC | BIOS |
| The Ice King | $2BDF | BASIC ROM |
| PERT | $411D, as the target of the hook at $FF89 | BASIC ROM |
| M-droid | $FFFF: it runs through the unused bytes behind the hooks and returns on the $F0 that an MSX1's start-up leaves in $FFFF | RAM |
| Professional Mahjong (cartridge) | $0F74 | BIOS |
| A music player's start-up program on disk (MSX2) | $0F36, by `USR` with the interrupt hook switched off (supported): it switches CAPS LOCK | BIOS |
| A cartridge with a disk ROM of its own (MSX2) | $42B2 (supported): the tokeniser, to load a program saved as text; and $4601, $4C64, $542F, $67D0 | BASIC ROM |
| A game (MSX2) that plays through the FM BIOS | $4128 in the music ROM, behind the entry table: under $80, it takes the next two bytes for the address of a table (ours has $FF there) | music ROM |
| Ski Command (cartridge) | $0042: it jumps to `LDIRVM` with a left-over word on the stack, so it "returns" into the address part of the jump at $0041 | BIOS |

**$2010 is a special case.** The font is already where the VG-8020 has it
(CGPNT is slot 0, $1BBF, on both), so $2010 is character 138's glyph on both
machines. The game's loader does not read the glyph: it returns into it and
runs its bytes as code. zerobas's font has its own glyphs, so other bytes
run there. Matching it would mean copying the reference's glyph bytes, which
is ROM content and would change how that character looks. Joost parked that
question on 2026-10-17, and it stays parked.

## Other MSX models

Measured 2026-11-01 (the tape run on another machine in the reference's
place, `probes/tape/tapecorpus_run.py --ref`):

| Machine | Buzz Off, Shark Hunter, Harry Fox, Punch & Judy |
|---|---|
| Toshiba HX-10 (MSX1) | run, ending in the same states as on the VG-8020 |
| Canon V-20 (MSX1) | run, ending in the same states as on the VG-8020 |
| Philips NMS 8250 (MSX2) | the first three reset after loading; Punch & Judy stops at `Disk offline`, caused by the machine's disk drive |
| Sony HB-75P (MSX1) | no reading: the machine started its built-in firmware, not BASIC |

So these addresses are the same across the European MSX1 BASIC 1.0 machines
tried, and they changed with MSX2. Loopy Laundry and the other titles were
not run on other models.

## Where the records are

- `TODO.md`: D-TAPELOAD's (A1) / (A2) blocks, D-BIOSINT, D-BASICPUB.
- `docs/archive/TODO-done.md`: D-BASICINT, D-BASICINT2.
- The pins themselves: `ds $XXXX - $` lines in `basic/field.asm`,
  `basic/files.asm`, `basic/expr.asm` and `basic/float-arith.asm`, and the
  repacked BIOS patch for $0D12.
