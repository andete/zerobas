<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# AUXIN ($03) — read from the auxiliary device

Reads a character from the auxiliary (serial) device.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $03.

## In / Out

| | In | Out |
|---|---|---|
| C | $03 | — |
| A | — | $1A |

## Behaviour

An MSX1 with a disk interface has no auxiliary device attached to this call: AUXIN answers $1A, CP/M's end-of-file character.

First it makes [CONOUT](CONOUT.md#console-checks-during-output)'s console checks: a waiting Ctrl-C ends the program, Ctrl-S waits.

## Errors

None.

## Our implementation

`auxin_body` in [disk/kernel-console.asm](../../kernel-console.asm), pinned at the CF-3300's $546E.

**Kernel entry:** $546E, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the CF-3300 and on ours; gated: `make bdos-acceptance` (AUXINX).

[The keys that wait, at each console call](https://github.com/andete/zerobas/blob/4190a6cdc801/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/4190a6cdc801/evidence/conkeys_probe.py)

## Not yet measured

- A machine with an RS-232 interface installed.

**See also:** [CONOUT](CONOUT.md) · [AUXIN](AUXIN.md) · [AUXOUT](AUXOUT.md) · [LSTOUT](LSTOUT.md)
