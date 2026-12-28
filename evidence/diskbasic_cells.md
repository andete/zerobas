<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Disk BASIC's own RAM cells, against the references (D-FILECELLS)

Disk BASIC's statements keep their state in `$EF9B`-`$F09D`. The references have a sector buffer there. This page says per cell where they keep the
same thing. It uses runs that were already recorded; nothing new was read on a reference for it.

- **Kernel calls:** the file block and the transfer address at every kernel call Disk BASIC makes, on the CF-3300: [AE_basbdos_regs.out](AE_basbdos_regs.out)
  (OPEN, PRINT #, INPUT$, FIELD, PUT, GET), [AE_copyregs.out](AE_copyregs.out) (COPY), [AE_loadregs.out](AE_loadregs.out) (BLOAD, LOAD).
- **Written addresses:** every address from `$F380` up that the HBD-F1's disk ROM writes in a session with OPEN, SAVE, LOAD, BSAVE, BLOAD, FILES, NAME, KILL, FIELD,
  LSET, PUT, GET, COPY, MERGE and RUN: [AE_sysvarwrites.out](AE_sysvarwrites.out).
- **The name after RUN,** on four machines: [dosbasic_name_ref.out](dosbasic_name_ref.out).

## What the references do

The line buffer `BUF` (`$F55E`) holds file blocks of 37 bytes while a statement runs:

| Address | What | Seen |
|---|---|---|
| `$F568` | the typed name or pattern: the drive, then the 8.3 name | OPEN, BLOAD, COPY's source, RUN |
| `$F58D` | COPY's destination pattern | **not measured**: the bytes `$F58E`-`$F59F` are written in a session with a COPY, and it is the free place between the other blocks |
| `$F5B2` | the entry the search found; COPY reads the source file with it | OPEN, BLOAD, COPY |
| `$F5D7` | COPY's destination file | COPY |

A random file's record length is in its own file block, at +14, and the record number minus 1 at +33, when GET and PUT call the kernel.

The run with the written addresses is one long session, so it does not say which statement writes a cell. Not explained yet: `$F59A`-`$F59F` and `$F604`-`$F619`.
Where FIELD, LSET, FILES and BSAVE keep their state is therefore open: in one of those, in registers, on the stack, or below `$F380`, which that run did not log.

## Ours, cell by cell

| Ours | Bytes | What | On the references | Move |
|---|--:|---|---|---|
| `DISK_FCB` `$EF9B` | 12 | drive and name | `$F568` | to `$F568` |
| `COPY_SRCDRV`, `COPY_SRC` `$EFD5` | 12 | COPY's source | `$F568` | gone: the source stays at `$F568` |
| `COPY_DSTDRV` `$EFE5` | 1 | COPY's destination drive | not measured | gone, if the destination's pattern holds it |
| 75 bytes of stack | 75 | COPY's two file blocks | `$F5B2`, `$F5D7` | to those |
| `FCH_RECLENS` `$EFA7` | 32 | the record length per file | the file block, +14 | to the file block |
| `GP_RECLEN` `$F09A` | 2 | the same, of the file in use | the file block, +14 | gone |
| `GP_RECNO` `$EFCB` | 4 | GET's and PUT's record number | the file block, +33 | to the file block |
| `GP_FLAGS` `$F088` | 1 | GET or PUT | not measured | stack or register |
| `FLD_CUROFF` `$EFCF`, `FLD_END` `$F019` | 4 | FIELD's place and limit | not measured | stack |
| `LRSET_JUST` `$EFD1` | 1 | LSET or RSET | not measured | stack |
| `FILES_OP` `$EFEB`, `FILES_HIT` `$F09D` | 2 | FILES or LFILES; found one | not measured | stack |
| `BSV_DRV`, `BSV_FL`, `BSV_STUB` / `BSV_ARG` `$EFF2` | 14 at most | BSAVE's and BLOAD's drive, options, addresses | not measured | stack |

## Not measured yet

1. Where the record length is between OPEN and the first GET or PUT. FIELD needs it then.
2. Whether `$F58D` holds COPY's destination pattern, and where NAME keeps its two names.
3. Which cells FIELD, LSET, GET, PUT, FILES and BSAVE write, each on its own, in `$F1C9`-`$F37F` and in BASIC's area.

## Cost

No free RAM comes back: this area lies inside the disk ROM's own claim, as on the CF-3300. The disk ROM has no room to spare, so every step has to pay for itself; COPY comes
first, because two copies of a name and a frame on the stack go. Our BASIC has to be checked too: an expression after the name must leave `BUF` alone.
