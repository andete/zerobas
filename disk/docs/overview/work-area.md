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
| $DF94–$E593 | 1536 B | drive B's FAT image | not used: B's FAT goes into A's image |
| $E594 | 1 B | the image's state | the same |
| $E595–$EB94 | 1536 B | drive A's FAT image | the same |
| $EB95–$ED94 | 512 B | the directory / FAT sector buffer | the same |
| $ED95–$EF94 | 512 B | the data buffer | the same |
| $EF95–$F194 | 512 B | the media check's buffer | Disk BASIC's own cells, and the page-1 copy routine |
| $F195–$F1A7 | 19 B | drive A's DPB | the same |
| $F1C9–$F37F | | the fixed work area: the drive table, the vectors below, the kernel's cells | shared |

## Cells programs read

| Cell | Content |
|---|---|
| $F33B | the date, as days since 1980-01-01 (1461 = 1984-01-01 at power-on) |
| $F33F | the current drive: 0 A:, 1 B: (one mechanism, the swap prompt between) |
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

- [The CTRL-held layout](https://github.com/andete/zerobas/blob/8b9849372dcf/scratchpad/AE_s4_ctrllayout.out) · [$F346 after the boot](https://github.com/andete/zerobas/blob/e9a472a91345/scratchpad/f346_run.out)

## Not yet measured

- Where the CF-3300 puts the drive-A DPB under a cartridge that claims RAM before it (it moves it down; ours
  does not: D-DPBMOVE).

**See also:** [Boot and INIT](boot-and-init.md) · [FAT12](fat12.md) · [The FCB](fcb.md)
