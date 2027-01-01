<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The FAT engine: one body for BDOS and Disk BASIC

Our disk ROM has one FAT12 engine. MSX-DOS's BDOS calls and Disk BASIC's hook handlers are two callers of it,
so the FAT state (the disk's geometry, the running cluster, the file's first cluster and size, the write
cursor) belongs to the disk ROM alone.

```mermaid
flowchart LR
    B[BDOS functions<br/>fat.asm] --> E[FAT engine]
    H[BASIC hook handlers<br/>kernel-*.asm] --> E
    E --> D[DSKIO<br/>driver.asm]
```

## Where its source lives

| File | What it holds |
|---|---|
| `basic/fat-prim-body.inc` | the sector layer, mount, directory find, chain walk, allocation, wildcard match |
| `basic/fat-delete-body.inc` | deleting a file and freeing its chain |
| [disk/kernel-chanout.asm](../../kernel-chanout.asm), [kernel-hooks.asm](../../kernel-hooks.asm), [kernel-basent.asm](../../kernel-basent.asm) | the write cursor (`FWR_*`) and the verbs built on it: `ms_bins`, the `FILO` record writer, `ms_ntfl` |
| [disk/fat.asm](../../fat.asm) | the BDOS half and the MSX-DOS entries at their fixed addresses |

The two `basic/` bodies are assembled into the disk ROM (included by
[kernel-hooks.asm](../../kernel-hooks.asm)); a port of the disk ROM needs them too.

## Two buffers, named neutrally

The bodies name their buffers `FAT_DBUF` (the data sector) and `FAT_MBUF` (the FAT and directory sector), and
the write cursor `FWR_*`. Each ROM that assembles them binds those names with an `equ`:
[disk/equates.inc](../../equates.inc) binds `FAT_DBUF` to `SECTOR_BUF` and `FAT_MBUF` to `WBUF`.

A body never spells another ROM's buffer name in code: it would assemble without error and name a buffer no
fill writes. `make shared-body-check` refuses such a reference, and a `.inc` that nothing includes.

## When the FAT goes to the disk

The whole FAT of a mounted disk is in memory, one image for A: and one for B:, each with a byte of status just
under it ([The work area](work-area.md)). A change to a file's clusters changes the image only. It is written,
to both copies on the disk, when:

- the file is closed, also by NEW, END, CLEAR or RUN
- KILL removes a file on that drive
- a program calls BDOS function 0Dh, which writes the FATs of both drives

Using the other drive does not write it. A FAT that waits for its disk stays in its own image, and the error of
a FAT that cannot be written comes from the CLOSE. The originals do the same, with two drives and with one drive
whose disks are changed ([measured](https://github.com/andete/zerobas/blob/ec4471b0842e/evidence/fatwaits_probe.out)).

With more than two drives, C: and D: share B:'s image. Then the FAT is written when the drive changes.

## Reaching BASIC

The engine reaches BASIC only through the published entries ([How a hook works](basic-hooks.md)). A routine
the disk code calls by absolute address in the main ROM must sit wholly below $4000, because the main ROM's
page 1 is switched out while the disk ROM runs; `make basic-reloc` checks it. The main ROM's cells and routines
the disk code may use are generated into [disk/basic-resident-abi.inc](../../basic-resident-abi.inc).

## Errors

A DSKIO failure is mapped to a BASIC error code and left in `DISKOP_ERR`; the handler then leaves through
ERROR with that code. The engine reaches the drive with a local `call dskio`, so the mapping is the engine's.

**See also:** [How the disk code shares its RAM](ram-sharing.md) · [FAT12](fat12.md) · [The hardware and the driver](hardware-and-driver.md)
