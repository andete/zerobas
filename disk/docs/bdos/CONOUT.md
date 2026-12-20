<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# CONOUT ($02) — write a character

Writes one character to the screen, expanding a TAB into spaces and keeping count of the column.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $02.

## In / Out

| | In | Out |
|---|---|---|
| C | $02 | — |
| E | the character | kept |
| A | — | E, except after a TAB: 0 |

## Behaviour

Every character goes to the BIOS's CHPUT, which handles cursor movement, escape sequences and the graphic
prefix. The BDOS adds two things:

**A column count of its own,** in the work-area byte $F237. It is not the screen cursor: it is 0-based,
wraps from 255 to 0 and back, ignores the screen's width, and is the RAM cell itself (a program may set it).

| Character | The count after it |
|---|---|
| 32–126, 128–255 | +1 |
| BS (8), cursor left (29), DEL (127) | −1 |
| home (11), clear screen (12), CR (13) | 0 |
| TAB (9) | up to the next multiple of 8 |
| any other control character, ESC included | unchanged |

**TAB expansion:** a TAB is written as spaces up to the next multiple of 8 **of the count**, not of the
cursor. If the program has moved the cursor some other way, the two disagree, and the TAB follows the count.

## Console checks during output

Before each character, CONOUT looks at the keyboard, as CP/M's console output does:

| Key pending | What happens |
|---|---|
| Ctrl-C, or CTRL+STOP | as at [BUFIN](BUFIN.md): MSX-DOS's break handler prints `^C` and ends the program |
| Ctrl-S | output pauses until the next key; that key is eaten (Ctrl-C as that key stops the program) |
| STOP alone | nothing: output does not pause |
| any other key | stays in the buffer for the program |

After a Ctrl-P at the command line, the output also goes to the printer, until Ctrl-N.

## Errors

None.

## Our implementation

`bb_conout` in [disk/fat.asm](../../fat.asm); the console checks in `co_ctl`, [disk/kernel.asm](../../kernel.asm).
The checks run for MSX-DOS programs, not for BASIC's calls through $F37D.

**Kernel entry:** $53A7, the page-1 address the MSX-DOS kernel calls for this function ($5454 is [DIRIO](DIRIO.md)'s: raw output); it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the CF-3300 under MSX-DOS; ours matches every case. Gated: `make bdos-acceptance` (BDOSXM, BDOSXL),
`make ctlout-acceptance` (the console keys).

- [The output matrix](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XM_table.out): every byte 0..255 through CONOUT, DIRIO and STROUT on both machines, one row per case: the column count, the cursor (CSRX, CSRY) and A after the call.
- [The column table](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XL_table.out): the column count and cursor after each kind of output.
- [The keys during output](https://github.com/andete/zerobas/blob/6d41e1e72fd7/scratchpad/AE_ctlout_fix2.out), [the STOP key](https://github.com/andete/zerobas/blob/259849cd7c43/scratchpad/AE_stopkey.out).

## Not yet measured

- Whether a TAB's spaces each step the count or it is set once (only the end value is seen).
- The registers other than A.
- Whether the references make the console checks for BASIC's calls through $F37D (ours does not).

**See also:** [CONOUT](CONOUT.md) · [STROUT](STROUT.md) · [DIRIO](DIRIO.md) · [The console checks](CONOUT.md#console-checks-during-output)
