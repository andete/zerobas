<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# How the disk code shares its RAM

Our disk ROM shares RAM cells and buffers with the BASIC it serves. This page says which, and why each overlay
is safe. Where the cells are is [The work area](work-area.md).

## Cells shared with BASIC

`DISKOP_ERR` (the code a failure is raised with) and `DISK_FCB_NAME` (the 8.3 name) belong to zerobas's main
ROM; the disk ROM imports them. Every other main-ROM cell the disk code touches is generated into
[disk/basic-resident-abi.inc](../../basic-resident-abi.inc), so none is declared twice by hand.

Two cells whose users can never run at once may share an address, and say so where they are declared:
`FILES_ENTIDX` sits on `IN_RDLEN`, because a directory listing and a file read cannot overlap.

## The read cursor

`fat_io_getbyte` keeps its state in RAM, because every DSKIO is an inter-slot call that clobbers the registers:

| Cell | Holds |
|---|---|
| `FREAD_LEFT` (4 bytes) | the file bytes not yet delivered |
| `FREAD_OFF` (2 bytes) | the index in the data buffer |

They sit on the scratch cells of BDOS RDBLK ($27). That is safe: a tokenised LOAD or a BLOAD reaches the disk
through one hook call, so it cannot run inside an RDBLK, and every other user seeds the cells before reading
them. The BDOS write cells (`BDOS_WRCLUS` and its neighbours) overlay the same block by the same rule.
[disk/disk.asm](../../disk.asm) asserts both overlays at build time.

## The two sector buffers

| Buffer | Holds |
|---|---|
| `SECTOR_BUF` | a data sector |
| `WBUF` | a FAT or directory sector, directly below it |

The 3-sector FAT image lies directly below `WBUF`, at the CF-3300's addresses. Sharing the buffers with BASIC is
safe because:

- no open file keeps data in either buffer between two hook calls; each handler fills what it needs;
- the one exception, a sequential write (WRSEQ), may leave its last sector unwritten in `SECTOR_BUF`, tagged by
  `DBUF_DIRTY`, as the CF-3300 does; every sector read checks the tag first and writes the held sector out before
  it reuses the buffer;
- the cassette buffers lie inside the disk buffers, and a cassette load does no disk I/O.

Not covered: BDOS ($F37D) or PHYDIO called from machine code while a BASIC file is open.

DSKI$ and DSKO$ use a third buffer, the one `DSKBUF_PTR` ($F351) points at, which is `WBUF`'s address in BASIC,
never the data buffer, so a raw sector cannot overwrite an open file's data.

**See also:** [The FAT engine](fat-engine.md) · [The work area](work-area.md)
