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

Under MS-BASIC the system variables belong to the host, so the disk ROM keeps its own state in its own work
area: FILES's selector (`FILES_OP`) and its result (`FILES_HIT`) are there, not in $FCAC / $FCAE, which are
KANAST and FLBMEM under Microsoft's BIOS (a Japanese MSX typed kana after FILES while the selector sat in $FCAC).

Two uses that can never run at once may share an address, and say so where they are declared: `FILES_HIT` sits on
`FILES_HASPAT`, because the listing reads the pattern flag before it records what matched.

## The BDOS write cells

The BDOS write cells (`BDOS_WRCLUS` and its neighbours) sit on the scratch cells of BDOS RDBLK ($27): a write and
a block read never run at once, and every user seeds the cells before reading them.
[disk/disk.asm](../../disk.asm) asserts the overlay at build time.

## The two sector buffers

| Buffer | Holds |
|---|---|
| `SECTOR_BUF` | a data sector |
| `WBUF` | a FAT or directory sector, directly below it |

The 3-sector FAT image lies directly below `WBUF`, at the CF-3300's addresses. Sharing the buffers with BASIC is
safe because:

- no open file keeps data in either buffer between two hook calls; each handler fills what it needs;
- the one exception, a sequential write (WRSEQ), may leave its last sector unwritten in `SECTOR_BUF`, marked in the
  buffer's header as the CF-3300 marks it ($F23F the sector, $F241 the drive, $F242 = 1 while held); every sector
  read checks it first and writes the held sector out before it reuses the buffer;
- the cassette buffers lie inside the disk buffers, and a cassette load does no disk I/O.

Not covered: BDOS ($F37D) or PHYDIO called from machine code while a BASIC file is open.

DSKI$ and DSKO$ use a third buffer, the one `DSKBUF_PTR` ($F351) points at, which is `WBUF`'s address in BASIC,
never the data buffer, so a raw sector cannot overwrite an open file's data.

**See also:** [The FAT engine](fat-engine.md) · [The work area](work-area.md)
