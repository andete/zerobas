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

Under MSX-DOS, TERM ends the program and MSX-DOS warm-boots back to COMMAND.COM's `A>` prompt (the
documented behaviour; the same warm boot an Abort from the disk-error handler makes, which is measured).

From BASIC through $F37D, TERM ends the **BASIC program** silently: no error message, `Ok`, and the variables
kept. The statements after the call on the same line still run on the references.

## Errors

None.

## Our implementation

`bb_term` in [disk/fat.asm](../../fat.asm).

## Differences from the reference

From BASIC, ours ends the program but does not run the rest of the calling line. Tracked as D-F37DTERMLINE.

## Evidence

Measured from BASIC on the CF-3300 (a USR routine calling $F37D with C = 0). Gated: `make f37dterm-acceptance`.

## Not yet measured

- TERM under MSX-DOS itself.
- TERM through $F37D with no BASIC at all (a ROM program on a machine without BASIC).

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
