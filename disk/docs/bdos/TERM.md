<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# TERM ($00) — end the program

Ends the running program.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $00.

## In / Out

| | In | Out |
|---|---|---|
| C | $00 | — |
| — | — | does not return |

## Behaviour

Under MSX-DOS, TERM ends the program and MSX-DOS warm-boots back to COMMAND.COM's `A>` prompt (measured with
[zerobas-dos](https://github.com/andete/zerobas-dos) on six original machines; the same warm boot an Abort from the disk-error handler makes).

From BASIC through $F37D, TERM ends the **BASIC program** silently: no error message, `Ok`, and the variables
kept. The statements after the call on the same line do not run either.

## Errors

None.

## Our implementation

`bb_term` in [disk/kernel-errtext.asm](../../kernel-errtext.asm): it goes to BASIC's prompt through `READYR` ($409B), a published entry.

## Differences from the reference

None known.

## Evidence

Measured from BASIC on the CF-3300 (a USR routine calling $F37D with C = 0). Gated: `make f37dterm-acceptance`.

## Not yet measured

Nothing.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
