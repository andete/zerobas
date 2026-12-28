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

A statement that ends before the next one starts needs no cells of its own: LSET, FILES, BSAVE and BLOAD keep what
they need on the stack, or in the cell BASIC publishes for it:

| Cell | Address | What |
|---|---|---|
| `PRTFLG` | $F416 | not 0: FILES prints on the printer; BASIC sets it for LFILES |
| `SAVEND` | $F87D | BSAVE's end address; with `,S` the buffer in free RAM |
| `SAVENT` | $FCBF | the execution address of BSAVE and BLOAD; with `,S` the number of bytes |
| `FLBMEM` | $FCAE | 0 at a BLOAD, and at a BSAVE from RAM |
| `RUNBNF` | $FCBE | `R` at a BLOAD with `,R`, else 0 |

Six MSX machines, from MSX1 to turbo R, leave the same in these cells ([the measurement](https://github.com/andete/zerobas/blob/4c9e5ec1bd15/evidence/diskbasic_bin_ref.out)).

## File names in BASIC's line buffer

A statement such as COPY needs names and file blocks only while it runs, and BASIC's line buffer (`BUF`, $F55E) is
free then. Six MSX machines, from MSX1 to turbo R, keep them there, all at the same addresses, and ours does too:

| Address | What |
|---|---|
| $F568 | the name as typed: the drive, then the 8.3 name |
| $F568-$F56B | FIELD's four bytes: where the next field starts, and where the record ends |
| $F576 | OPEN's `LEN`, until the file has its own block (ours; not known for the original machines) |
| $F578 | NAME's new name, which makes $F568 the FCB that [FREN](../bdos/FREN.md) takes |
| $F58D | COPY's destination as typed |
| $F5B2 | the entry a search found; COPY reads the source file with it; the way back from BSAVE's and BLOAD's name (ours) |
| $F5D7 | COPY's destination file |

The kernel's own drive byte is not in the buffer. Every disk call sets it, also in the middle of an `INPUT#`, whose
text is in the buffer at that moment.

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
