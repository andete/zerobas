<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.PHYD ($FFA7) — PHYDIO

Passes the BIOS's PHYDIO ($0144) on to the disk ROM's [DSKIO](../bios/DSKIO.md).

**Called by:** MS-BASIC; the main BIOS, for every PHYDIO call.

## Behaviour

With no disk interface the cell is a bare `ret` and PHYDIO changes nothing. A disk ROM claims it at INIT, so a program can read and write sectors without knowing the interface's slot.

## Errors

DSKIO's.

## Our implementation

The cell points straight at the $4010 entry (`DSKIO_ENTRY`).

## Evidence

See [DSKIO](../bios/DSKIO.md): every rule there was measured against PHYDIO.

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
