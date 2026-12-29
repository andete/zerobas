<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.PHYD ($FFA7) — PHYDIO

Passes the BIOS's PHYDIO ($0144) on to the disk ROM's [DSKIO](../bios/DSKIO.md).

**Called by:** the main BIOS, for every PHYDIO call; a disk ROM, for the sector of [DSKI$](H.DSKI.md) and [DSKO$](H.DSKO.md).

## Behaviour

With no disk interface the cell is a bare `ret` and PHYDIO changes nothing. A disk ROM claims it at INIT, so a program can read and write sectors without knowing the interface's slot.

## Errors

DSKIO's.

## Our implementation

The cell leads to the $4010 entry (`DSKIO_ENTRY`). DSKI$ and DSKO$ call the hook in `dsk_phyd`
([disk/kernel-chanrand.asm](../../kernel-chanrand.asm)): A = the drive from 0, B = 1, C = the media ID, DE = the sector, HL = the buffer, carry set for a write.

## Evidence

See [DSKIO](../bios/DSKIO.md): every rule there was measured against PHYDIO.

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
