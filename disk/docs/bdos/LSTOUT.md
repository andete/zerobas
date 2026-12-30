<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# LSTOUT ($05) — write to the printer

Writes a character to the printer.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $05.

## In / Out

| | In | Out |
|---|---|---|
| C | $05 | — |
| E | the character | kept |
| A | — | E |

## Behaviour

LSTOUT hands the character to the main BIOS's LPTOUT ($00A5), which waits until the printer is ready.

First it makes [CONOUT](CONOUT.md#console-checks-during-output)'s console checks: a waiting Ctrl-C ends the program, Ctrl-S waits.

**With no printer ready, LSTOUT does not return:** the CF-3300 polls the printer's status port for as long
as it takes. A program that prints should check first (the BIOS's LPTSTT).

## Errors

None: it waits instead.

## Our implementation

`lstout_body` in [disk/kernel-console.asm](../../kernel-console.asm): it calls LPTOUT through an inter-slot call.

## Evidence

Measured on the CF-3300 by watching the printer ports, with and without a printer ([the characterisation](https://github.com/andete/zerobas/blob/69c592c82461/docs/archive/disk/tier2-lstout-characterisation.md)). The output itself: gated by `make dosctl-acceptance`, the printer log of a DIR with Ctrl-P, byte-identical.

[The keys that wait, at each console call](https://github.com/andete/zerobas/blob/4aae91da6f53/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/4aae91da6f53/evidence/conkeys_probe.py)

Without a printer, and with one again: [diskphys_probe.py](https://github.com/andete/zerobas/blob/7b7b9cd1badd/evidence/diskphys_probe.py), six original machines alike.

## Not yet measured

Nothing.

**See also:** [CONOUT](CONOUT.md) · [AUXIN](AUXIN.md) · [AUXOUT](AUXOUT.md) · [LSTOUT](LSTOUT.md)
