<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The work area: the disk ROM's RAM

A disk ROM claims RAM from the top of BASIC's memory, by lowering HIMEM. Ours lays it out where the CF-3300
keeps the same things, so programs that peek at the CF-3300's cells find them here too.

## The claim

| Moment | HIMEM |
|---|---|
| INIT | $F195 |
| MSX-DOS runs with | $DF93 |
| Disk BASIC | $DE77 |
| CTRL held at power-on (one drive) | $E48D |

## The layout (plain boot)

| CF-3300 address | Size | What | Ours |
|---|---|---|---|
| $DE90–$DEB4 | 37 B | FCB #0: the file LOAD and SAVE use | the same |
| $DEB5–$DF92 | 6 × 37 B | FCBs #1–#6, one per file number | the same |
| $DF93 | 1 B | the state of drive B's image | the same |
| $DF94–$E593 | 1536 B | drive B's FAT image | the same |
| $E594 | 1 B | the state of drive A's image | the same |
| $E595–$EB94 | 1536 B | drive A's FAT image | the same |
| $EB95–$ED94 | 512 B | the directory / FAT sector buffer | the same |
| $ED95–$EF94 | 512 B | the data buffer | the same |
| $EF95–$F194 | 512 B | the media check's buffer | Disk BASIC's own cells, and the page-1 copy routine |
| $F195–$F1A7 | 19 B | drive A's DPB | the same |
| $F1AA–$F1BC | 19 B | drive B's DPB | the same |
| $F1BF–$F1C8 | 10 B | the FDC driver's own work area, named in SLTWRK | the same (below) |
| $F1C9–$F37F | | the fixed work area: the drive table, the vectors below, the kernel's cells | shared |

## Why the CF-3300's numbers

Every disk ROM claims the same parts: the fixed area $F1C9–$F37F, under it the FDC driver's own work area (its
size is the driver's, and depends on the hardware), then the two DPBs and the buffers. Only the driver's part
differs between interfaces:

| | First DPB ($F355) | Driver work area (SLTWRK) | HIMEM in Disk BASIC | Bytes free at boot |
|---|---|---|---|---|
| National CF-3300 | $F195 | $F1BF, 10 B | $DE77 | 23430 |
| Philips NMS 1200 | $F197 | $F1C1, 8 B | $DE79 | 23432 |
| ours | $F195 | $F1BF, 10 B | $DE77 | 23430 |

(The NMS 1200 on the Philips VG-8020, the CF-3300 with its own BASIC, ours on the VG-8020.) So BASIC gets 2 B less with ours
than with the NMS 1200, as with the CF-3300.

A real MSX-DOS 1 driver keeps its state in that area because the kernel and the driver are separate: with two
disk interfaces only one runs the kernel, and a driver cannot know a fixed address. In ours what belongs to the drives is where
National's driver has it, measured on the FS-5500F2 (two drives) and the FS-5500F1 (one):

| Cell | Content |
|---|---|
| $F1BF | interrupts left until the motor goes off |
| $F1C0 | interrupts left in which [DSKCHG](../bios/DSKCHG.md) answers "unchanged" without reading: 60 at each sector command |
| $F1C2 | the drive the controller has selected: 0 or 1; always 0 with one drive |
| $F1C3, $F1C4 | the track of A: and of B:, kept while the other drive is selected |
| $F1C5 | the letter that a single drive stands for: 0 A:, 1 B: (ours: only as the second disk ROM; else it is $F33F) |
| $F1C8 | how many drives there are: 1 or 2, counted at INIT |

The rest of our driver's state sits at fixed cells in the kernel's area, places the CF-3300 clears at INIT and never writes in any measured case.
What belongs to one transfer (the sectors left, the sector, the buffer, the media ID, the interrupt state) has no cells: it is on the stack, as on the references.

| Cells | Our driver's state |
|---|---|
| $F30E | the order of a date in MSX-DOS: 0 year first, 1 month first, 2 day first. The disk ROM sets it from the BIOS's $002B as it starts MSX-DOS; COMMAND.COM's DATE and DIR use it ([three orders](https://github.com/andete/zerobas/blob/067ecfd861c1/evidence/dosdateorder_probe.out)) |
| $F30F–$F312 | which bytes are the first half of a kanji in a [file name](fcb.md#kanji-in-a-name): from the first byte up to before the second, and from the third up to before the fourth. `CALL KANJI` writes $80, $A0, $E0, $FD; `CALL ANK` and the start-up write zeros: none |
| $F33F | the drive last used; with one drive, the letter it stands for |
| $F1D9–$F208 | the routine that copies between that buffer and page 1, and the two page-1 switches it, $F368 and $F36B use |

## Cells programs read

| Cell | Content |
|---|---|
| $F336, $F337 | the console's held key: $F336 = $FF while one is held (CONST, or output, took it from the BIOS buffer), $F337 the key |
| $F338 | $FF: a clock chip was found at start-up; 0: none. COMMAND.COM asks the date only on 0 ([evidence](https://github.com/andete/zerobas/blob/9b31684f8bce/evidence/AE_xclkflag_ref.out)) |
| $F33B | the date, as days since 1980-01-01 (1461 = 1984-01-01 at power-on) |
| $F33F | the drive last used: 0 A:, 1 B:, 2 and up a later interface's (with one drive, the letter it stands for, with the swap prompt between) |
| $F341–$F344 | RAMAD0–3: the RAM's slot in each page |
| $F346 | 0 after a data-disk boot, 255 once MSX-DOS ran: CALL SYSTEM reads it |
| $F348 | the disk ROM's own slot |
| $F351 | the address of the sector buffer DSKI$ and DSKO$ use |
| $F37D | a jump to the BDOS |
| $FB20 bit 0 | HOKVLD: the extended-BIOS hook may be called |
| $FB21 | DRVINF: the drive count and the interface's slot |

## Code in RAM

| Address | What |
|---|---|
| $F37D | `JP $F331`; $F331 is a 5-byte inter-slot call to the BDOS |
| $F368, $F36B | under MSX-DOS: switch the disk ROM or RAM into page 1; inert under BASIC |

Only the addresses and the values of the vector cells were measured on the CF-3300, never its code there.

## Evidence

- [Each interface's claim, by PEEK](https://github.com/andete/zerobas/blob/f18728e94467/scratchpad/AE_himem_parts.out) · [FRE(0) on three machines](https://github.com/andete/zerobas/blob/923e79063acc/scratchpad/AE_fre2.out) · [Bytes free at boot](https://github.com/andete/zerobas/blob/a9f0cee330a9/scratchpad/AE_autoexec_ref.out)
- [The CTRL-held layout](https://github.com/andete/zerobas/blob/8b9849372dcf/scratchpad/AE_s4_ctrllayout.out) · [$F346 after the boot](https://github.com/andete/zerobas/blob/e9a472a91345/scratchpad/f346_run.out)

## Not yet measured

- Where the CF-3300 puts the drive-A DPB under a cartridge that claims RAM before it (it moves it down; ours
  does not: D-DPBMOVE).

**See also:** [Boot and INIT](boot-and-init.md) · [FAT12](fat12.md) · [The FCB](fcb.md)
