<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# AUXOUT ($04) — write to the auxiliary device

Writes a character to the auxiliary (serial) device.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $04.

## In / Out

| | In | Out |
|---|---|---|
| C | $04 | — |
| E | the character | kept |
| A | — | E |

## Behaviour

With no auxiliary device, AUXOUT does nothing and answers the character back in A.

First it makes [CONOUT](CONOUT.md#console-checks-during-output)'s console checks: a waiting Ctrl-C ends the program, Ctrl-S waits.

## Errors

None.

## Our implementation

`auxout_body` in [disk/kernel-console.asm](../../kernel-console.asm), pinned at the CF-3300's $5474.

**Kernel entry:** $5474, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the CF-3300 and on ours; gated: `make bdos-acceptance` (BDOSX9).

[The keys that wait, at each console call](https://github.com/andete/zerobas/blob/02db6c303428/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/f41fda9d99c2/evidence/conkeys_probe.py)

## Not yet measured

- A machine with an RS-232 interface installed.

**See also:** [CONOUT](CONOUT.md) · [AUXIN](AUXIN.md) · [AUXOUT](AUXOUT.md) · [LSTOUT](LSTOUT.md)
