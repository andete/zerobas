<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The disk work area — where the disk system keeps its RAM, on the CF-3300 and in zerobas

> **Status:** a living page for D-COPYSLOW's staged redesign (Joost 2026-11-28: *"Full redesign, staged"*, and
> *"we want to try and match reference as much as possible concerning RAM Locations"*). Every row was **measured on
> the National CF-3300** as addresses written and, where noted, work-area values read — never a byte of its ROM or
> of its RAM-resident code. The measurements and every step's commit are in
> [todo/open/D-COPYSLOW.md](../../todo/open/D-COPYSLOW.md); the probes are `scratchpad/fatdest_probe.py`,
> `cfcells_probe.py`, `bfiles_probe.py` (its `MF*` variants) and `probes/disk/disk_probe_closefail.py` (the gate,
> `make closefail-acceptance`). This page is updated with each step.

## How the area is laid out

The disk ROM claims RAM from the top, as the CF-3300 does: `HIMEM` comes down to **$DF93** at start-up (the
value MSX-DOS runs with) and to **$DE77** when Disk BASIC starts; holding **CTRL** at power-on gives the one-drive
start, `HIMEM` **$E48D**. A cartridge initialised before the disk ROM that claims N bytes moves everything below
the fixed DPB down by N on the CF-3300 (zerobas: [D-DPBMOVE](../../todo/open/D-DPBMOVE.md)). The CF-3300's area is
laid out **relative to that claim**:

| CF-3300 place (plain boot) | Size | What | zerobas today |
|---|---|---|---|
| $DE77-$DE8F | 25 B | not seen written | — |
| **$DE90-$DEB4** | 37 B | FCB #0: the file `LOAD` / `SAVE` use | its own cells (step 4) |
| **$DEB5-$DF92** | 6 × 37 B | **FCB slots #1-#6**, slot = file number | ✅ **the same** (step 1b) |
| $DF93 | 1 B | `DOS_RESV_TOP`, the top MSX-DOS runs with | the same |
| $DF94-$E593 | 1536 B | drive B's FAT image | — (step 3) |
| $E594 | 1 B | written by every operation, just under A's image | — |
| **$E595-$EB94** | 1536 B | drive A's FAT image (sized for the largest FAT) | SECTOR_BUF / WBUF / cells (steps 2, 3) |
| $EB95-$ED94 | 512 B | directory / FAT-sector buffer | WBUF and cells (step 2) |
| $ED95-$EF94 | 512 B | file-data buffer | cells (step 2) |
| $EF95-$F194 | 512 B | the media check's read of the first FAT sector | `P1_BLIT` (Joost: here until step 3); the `$F37D` stub and the FDC cells left in steps 2.1 / 2.3; main BASIC's `FIELD` / `GET` / `PUT` / `FILES` cells |
| **$F195-$F1A7** | 19 B | drive A's **DPB** — *the mount geometry lives here* | the same DPB; geometry also copied to `FAT_*` cells (step 4) |
| $F1A8-$F1C8 | 33 B | per-operation cells (written $F1BF-$F1C0, $F1C6-$F1C7) | `W50A9_RET_DE` etc. |
| $F1C9-$F37F | | the fixed work area | shared, with zerobas's resident code in it |
| **$F2B8-$F2C4, $F2DC-$F2FF, $F302-$F30C** | ~60 B | the CF's **kernel working cells**, used by every statement kind | idle in these statements — a home for zerobas's scratch (step 4) |

With CTRL held the slots are at **$E4CB**, **$E4F0**, … (the claim + 62 again), and the first FAT image follows
them; drive B's image is not there (one drive).

## A Disk BASIC channel

| What | CF-3300 | zerobas |
|---|---|---|
| the channel's 265-byte block | BASIC's file area; MS-BASIC's **file table** at `FILTAB` + 2n holds block n's address, refilled at every `CLEAR` / `MAXFILES` | ✅ the same (commit 6: `filtab_fill`; it was reserved but left stale) |
| block +0 | the mode (2 output, 4 random, 1 input; 0 after a successful CLOSE) | ✅ the same — including a **failing** CLOSE turning it to 4 (commit 1) |
| block +1..+2 | the address of the channel's FCB | ✅ the same (commit 6) |
| block +3 | an input channel's byte **read ahead** ($00 = none, so a read-ahead NUL is lost) | ✅ the same (commit 4) |
| block +6 | the position: output, the bytes in the record; input, the index of the **last byte fetched** | ✅ the same (commit 4) |
| block +9.. | the 256-byte record | the same |
| FCB +25 | the directory entry's index in the root | ✅ the same (commit 5a) |
| FCB +26 / +28 / +30 | the first cluster / the one being written / its index in the chain | ✅ the same (commit 5b) |
| FCB +33..+35 | the random record (the byte offset) | the same |
| a full record whose write fails | dropped; the next `PRINT #` starts a fresh one | ✅ the same (commit 2) |
| `APPEND` onto a file of a 256 multiple without a final Ctrl-Z | the last record is **overwritten** from its start (Joost: copy the CF) | ✅ the same (commit 2) |
| a disk file as `#7` or higher | `Bad file number` (six slots) | ✅ the same (step 1b) |

## RAM code and the published vectors

Both machines keep a little executable code in RAM. Only the *addresses* below were measured — the vector cells'
values and which addresses get written — never the CF-3300's code bytes.

| What | CF-3300 | zerobas |
|---|---|---|
| `$F37D` (the BDOS door) | `JP $F331`: a 5-byte CALLF (`RST 30h`) through whatever page 0 holds at `$0030` | ✅ the same (step 2.1): `F37D_DOOR` at `$F331`, `RST 30h` / slot / `bdos_entry` / `RET` |
| `$F371` / `$F374` | `JP $F327` / `JP $F32C`: two more 5-byte stubs ($F327-$F335, written once at boot) | left unwritten (`$C9`) |
| `$F368` / `$F36B` / `$F36E` (MSX-DOS only) | `JP $DF57` / `$DF59` / `$DF70`: code under `$DF93`; `RET` under BASIC | `$F368` / `$F36B` → `WA_SEG` (`$DEB2`), the same kind of DOS-only code; `$F36E` unwritten |
| `DRVTBL` +5 / +7 / +9 | the addresses of the three 512 B buffers ($EF95 / $ED95 / $EB95) | meant as driver trampolines (`DRV_TRAMP`) — a wrong reading; step 2 publishes the buffers |
| the current drive (one physical drive as A: and B:) | `$F33F`: 00 / 01, following its A: / B: prompts | ✅ the same cell (`DSK_CURDRV`, step 2.3; was `$F022`) |
| the FDC driver's per-operation state | not measured as cells (it writes `$F1BF`-`$F1C0` and `$F1C7` during a sector read) | `DSK_MEDIA` and the `FDC_*` cells at `$F313`-`$F31A`, 16 B the CF clears at INIT and never writes (step 2.3) |
| a sector read into page-1 RAM | the `$EF95` buffer as the bounce, then the bytes stored through the slot one at a time (~558 slot-register writes for 512 B) | its sector buffer as the bounce, then `P1_BLIT` (27 B of RAM code, still at `$EFFE`) copies all 512 B under one slot switch (Joost: keep the fast blit) |

## What is still zerobas's own

About 70 disk-ROM cells (~350 B: the FAT engine's mount geometry copies and scratch, the BDOS / RDBLK / WRBLK
cursors, `P1_BLIT`) and about 66 cells of zerobas BASIC's Disk BASIC (~700 B:
`GET` / `PUT`, `FIELD`, `COPY`, `FILES`, `SAVE`) sit inside the CF-3300's buffer spans. Joost 2026-11-28: *"Measure
per kind first"* — each follows its CF-3300 counterpart kind by kind (the table above names the homes measured so
far: the DPB for geometry, the kernel working cells for scratch, FCB #0 for `LOAD` / `SAVE`); what has no
counterpart goes back to him as a short list.
