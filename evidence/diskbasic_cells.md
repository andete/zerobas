<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Disk BASIC's own RAM cells, against the references (D-FILECELLS)

Disk BASIC's statements keep their state in `$EF9B`-`$F09D`. The references have a sector buffer there. This page says per cell where they keep the
same thing.

**Measured on six machines** with [diskbasic_cells_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/diskbasic_cells_probe.py), answers in [diskbasic_cells_ref.out](diskbasic_cells_ref.out): the National CF-3300, the
Philips VG-8020 with a Sony HBD-F1, the Philips NMS 8250 (BASIC 2.1), the Sony HB-F700P (BASIC 2.0), the Panasonic FS-A1WSX (MSX2+) and the FS-A1GT (turbo R), all emulated in
openMSX. The script runs one statement at a time and logs which addresses the disk ROM writes. **In BASIC's work area (`$F39A` up) all six are the same, statement by statement.**

## What the references do

The line buffer `BUF` (`$F55E`) holds the names and file blocks while a statement runs:

| Address | What | Used by |
|---|---|---|
| `$F568` | the typed name or pattern: the drive, then the 8.3 name | OPEN, FILES, BSAVE, BLOAD, COPY, NAME, KILL |
| `$F578` | NAME's new name, drive first: the same block, 16 bytes on, as the kernel's rename wants it | NAME |
| `$F58D` | COPY's destination pattern | COPY |
| `$F5B2` | the entry the search found; COPY reads the source file with it | OPEN of an old file, FILES, BLOAD, COPY, NAME |
| `$F5D7` | COPY's destination file | COPY |
| `$F568`-`$F56B` | four bytes of FIELD's own | FIELD |

- **The record length** is in the file's own block (+14) as soon as OPEN is done. GET and PUT put the record number there too (+33).
- **LSET and RSET** write no cell. **GET and PUT** write only the kernel's cells, below `$F380`.
- **FILES** makes the name it prints in `FILNAM` (`$F866`).
- **BSAVE and BLOAD** fill BASIC's own four cells, the same on all six ([diskbasic_bin_ref.out](diskbasic_bin_ref.out)): `SAVEND` (`$F87D`) the end, `SAVENT` (`$FCBF`) the execution
  address, `FLBMEM` (`$FCAE`) 0, `RUNBNF` (`$FCBE`) BLOAD's `R` or 0. With `,S`, `SAVEND` is the buffer in free RAM and `SAVENT` the number of bytes. A plain BLOAD leaves `SAVEND` alone.
- **LFILES**: BASIC sets `PRTFLG` (`$F416`) before the statement, as LPRINT does.
- Not explained: one byte at `$F576`, written with every name.

## Ours, cell by cell

**Done:** the names, COPY and FILES. `DISK_FCB` is at `$F568`; `COPY_SRC`, `COPY_SRCDRV`, `COPY_DSTDRV` and the stack frames of COPY, NAME and FILES are gone. The first byte of the
old block was also the kernel's drive for the running call; that byte stays at `$EF9B`, since every disk call writes it and `INPUT#` has its text in `BUF`. The disk ROM is 35 bytes smaller.
Also done: the record length and number are in the file's own block, GET or PUT is on the stack, and FIELD's four bytes are at `$F568`. `LEN` waits in `$F576`-`$F577`, the record size of
the name's block, between OPEN's two hooks; where the references have it in that moment is not measured. The disk ROM has 119 bytes free in runs of 16 and more (0 before the first step).
Also done: LSET, RSET, FILES, BSAVE and BLOAD have no cells of their own. BSAVE and BLOAD leave the same values in the four cells above as the references do. `H.PARD` still needs six
bytes for the way back into the disk ROM, until the name is read: they are in `BUF`, at `$F5B2`. Only the kernel's drive byte `$EF9B` is left of the old area.
Every statement's name is in `FILNAM` afterwards, and `$F574` and `$F576` are cleared, as there (`make statesweep-acceptance` compares `FILNAM`). Left: with no drive typed the references write 1 (A:) in COPY, FILES, NAME and KILL where ours writes 0; `DK_FCB_DRV` (`$EF9B`) and the disk's media byte (`$F2F0`) stay the kernel's own.

| Ours | Bytes | What | On the references | Move |
|---|--:|---|---|---|
| ✅ `DISK_FCB` `$EF9B` | 12 | drive and name | `$F568` | to `$F568` |
| ✅ `COPY_SRCDRV`, `COPY_SRC` `$EFD5` | 12 | COPY's source | `$F568` | gone: the source stays at `$F568` |
| ✅ `COPY_DSTDRV` `$EFE5` | 1 | COPY's destination drive | `$F58D` | gone: in the destination's pattern |
| ✅ 75 bytes of stack | 75 | COPY's two file blocks | `$F5B2`, `$F5D7` | to those |
| ✅ `FCH_RECLENS` `$EFA7` | 32 | the record length per file | the file block, +14 | to the file block |
| ✅ `GP_RECLEN` `$F09A` | 2 | the same, of the file in use | the file block, +14 | gone |
| ✅ `GP_RECNO` `$EFCB` | 4 | GET's and PUT's record number | the file block, +33 | to the file block |
| ✅ `GP_FLAGS` `$F088` | 1 | GET or PUT | no cell | stack or register |
| ✅ `FLD_CUROFF` `$EFCF`, `FLD_END` `$F019` | 4 | FIELD's place and limit | four bytes at `$F568` | to `$F568` |
| ✅ `LRSET_JUST` `$EFD1` | 1 | LSET or RSET | no cell | stack or register |
| ✅ `FILES_OP` `$EFEB`, `FILES_HIT` `$F09D` | 2 | FILES or LFILES; found one | `PRTFLG` `$F416`, set by BASIC; no cell | `PRTFLG`; stack |
| ✅ `BSV_DRV`, `BSV_FL`, `BSV_STUB` / `BSV_ARG` `$EFF2` | 14 at most | BSAVE's and BLOAD's drive, options, addresses | `SAVEND`, `SAVENT` for the addresses; no cell for the rest | those cells, stack |

What FIELD keeps in its four bytes is not measured, only that it writes them.

## Cost

No free RAM comes back: this area lies inside the disk ROM's own claim, as on the CF-3300. The disk ROM has no room to spare, so every step has to pay for itself; COPY comes
first, because two copies of a name and a frame on the stack go. Our BASIC has to be checked too: an expression after the name must leave `BUF` alone.
