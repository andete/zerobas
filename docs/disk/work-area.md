<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The disk work area — where the disk system keeps its RAM, on the CF-3300 and in zerobas

> **Status (2026-12-01):** D-COPYSLOW's staged redesign done (steps 1-4, closed). A living page for it (Joost 2026-11-28: *"Full redesign, staged"*, and
> *"we want to try and match reference as much as possible concerning RAM Locations"*). Every row was **measured on
> the National CF-3300** as addresses written and, where noted, work-area values read — never a byte of its ROM or
> of its RAM-resident code. The measurements and every step's commit are in
> [todo/done/D-COPYSLOW.md](../../todo/done/D-COPYSLOW.md); the probes are `evidence/fatdest_probe.py@75c35e018`,
> `cfcells_probe.py@75c35e018`, `bfiles_probe.py@75c35e018` (its `MF*` variants) and `probes/disk/disk_probe_closefail.py` (the gate,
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
| **$DE90-$DEB4** | 37 B | FCB #0: the file `LOAD` / `SAVE` use | ✅ **the same** (2.4b-5): every `LOAD` / `SAVE`-family statement fills it; `SAVE ,A`, ASCII `LOAD` and `MERGE` run as channel #0 (FCB #0 + block #0) |
| **$DEB5-$DF92** | 6 × 37 B | **FCB slots #1-#6**, slot = file number | ✅ **the same** (step 1b) |
| $DF93 | 1 B | `DOS_RESV_TOP`, the top MSX-DOS runs with | the same |
| $DF94-$E593 | 1536 B | drive B's FAT image | ✅ `FAT_IMG_B`, B's image (D-DRVBIMAGE step 2) |
| $E594 | 1 B | written by every operation, just under A's image | ✅ `IMG_ST`, the image's state (step 3 S2 / S3: loaded, dirty) |
| **$E595-$EB94** | 1536 B | drive A's FAT image (sized for the largest FAT) | ✅ **the same** (step 3), see below; main BASIC's text ceiling `TXTMAX` is `$E595` (S5) |
| $EB95-$ED94 | 512 B | directory / FAT-sector buffer | ✅ `WBUF` (step 2 B4) |
| $ED95-$EF94 | 512 B | file-data buffer | ✅ `SECTOR_BUF` (step 2 B6) |
| $EF95-$F194 | 512 B | the media check's read of the first FAT sector | no buffer here (Joost); Disk BASIC's / the boot scan's cells `$EF95-$EFEB` (B5), `RND_HSEC` `$EFEC`, `P1_BLIT` `$EFFE`, `GET` / `PUT` / `FIELD` / `FILES` cells; with CTRL held, disk file #6's FCB at `$F0A0` (S4) |
| **$F195-$F1A7** | 19 B | drive A's **DPB** — *the mount geometry lives here* | the same DPB; a mount within 2 s refills the per-call geometry cells from it (step 3 S2) |
| $F1A8-$F1C8 | 33 B | per-operation cells (written $F1BF-$F1C0, $F1C6-$F1C7) | `W50A9_RET_DE` etc. |
| $F1C9-$F37F | | the fixed work area | shared, with zerobas's resident code in it |
| **$F2B8-$F2C4, $F2DC-$F2FF, $F302-$F30C** | ~60 B | the CF's **kernel working cells**, used by every statement kind | ✅ zerobas's per-call cells (2.4b-4, S5, S6e, B1): the geometry, the RDBLK / WRBLK / writer cursors, the file's size and clusters, the record index, the search cursor |

With CTRL held the slots are at **$E4CB**, **$E4F0**, … (the claim + 62 again); drive B's image is not there (one
drive). The CF-3300 then shifts its whole area ~20 B up (FAT image $E5A9, directory buffer $EBA9, …: measured,
`evidence/AE_s4_ctrllayout.out`). zerobas keeps its image and buffers where they are and puts only **disk file #6's
FCB at `$F0A0`** on a CTRL boot (Joost 2026-12-01, D-CTRLSLOT6) -- the one address that differs there.

## The FAT (step 3)

| What | CF-3300 (measured) | zerobas |
|---|---|---|
| where | a 1536 B image per drive under its DPB (A `$E595`) | ✅ A's at `$E595`, B's at `$DF94`; only the current drive's is valid (each swap writes it back and drops it), kept within DSKCHG's window since D-DRVBIMAGE step 1 |
| loaded | at a mount: the media check, then all FAT sectors | ✅ the same (S1); a FAT over 3 sectors is refused -- the CF never reads one (M4) |
| a mount within DSKCHG's window | no read (DSKCHG's rule: 57 .. 64 interrupts on the CF-3300) | ✅ the same (S2; 60 since D-DSKCHGTIME, it was 2 s) |
| written back | once per WRBLK call, at CLOSE / FCLOSE / KILL / SAVE's end: the directory sector, then each FAT copy, each **read back** | ✅ the same order and read-back (S3; Joost: read only) |
| a dirty image at a later mount | kept (only the media sector read) | ✅ the same (S3) |
| data writes | each sector read back | not read back (Joost: leave it out) |
| a file's next cluster | the one after its **own last** cluster, wrapping (B's freed cluster left behind) | ✅ the same (S5 / Q4; `make allocorder-acceptance`) |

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
| `DRVTBL` +5 / +7 / +9 | the addresses of the three 512 B buffers ($EF95 / $ED95 / $EB95) | ✅ +7 / +9 the same buffers on every host (step 2.5); +5 is 0 -- no media buffer (Joost) |
| the current drive (one physical drive as A: and B:) | `$F33F`: 00 / 01, following its A: / B: prompts | ✅ the same cell (`DSK_CURDRV`, step 2.3; was `$F022`) |
| the FDC driver's per-operation state | not measured as cells (it writes `$F1BF`-`$F1C0` and `$F1C7` during a sector read) | `DSK_MEDIA` at `$F2F0`, a working cell of both references' kernels, and the `FDC_*` cells at `$F314`-`$F31A`, in 16 B the CF clears at INIT and never writes (step 2.3) |
| a sector read into page-1 RAM | the `$EF95` buffer as the bounce, then the bytes stored through the slot one at a time (~558 slot-register writes for 512 B) | its sector buffer (`$ED95`) as the bounce, then `P1_BLIT` (27 B of RAM code at `$EFFE`) copies all 512 B under one slot switch (Joost: keep the fast blit) -- page 3's expander, or port `$A8` when the ROM's primary slot is not the RAM's (D-P1NONEXP) |

## What is still zerobas's own

After steps 1-3 (2026-12-01) every zerobas disk cell sits where the CF-3300 keeps the same kind of state, or in a
span the CF leaves free in Disk BASIC: the per-call cells in the CF's kernel working cells, the channel and
`LOAD` / `SAVE` state in the FCBs, the buffers and the FAT image at the CF's addresses. What differs: no media-check
buffer at `$EF95` (its span holds Disk BASIC's cells and `P1_BLIT`), drive B's image (not cached yet), the CTRL-boot
layout (slot 6 only), the `$F371` / `$F374` stubs (unwritten: no caller measured), and the DPB's place under a
foreign claim (D-DPBMOVE). A COPY under MSX-DOS now takes about the CF-3300's time (it was 4-6x when D-COPYSLOW
was filed): the FAT image with the CF's write-back, and a WRBLK that writes a whole sector no longer reads it first.
