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
| B, C, HL | — | working values: L = A on the originals, HL kept on ours; don't use them |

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
At the right edge of the screen the spaces go on in the next row ([measured](https://github.com/andete/zerobas/blob/4cd99c9341b0/probes/basic/answers/conout_edge.bas)).

## Console checks during output

Before each character, CONOUT looks at the keyboard, as CP/M's console output does. When a key is
[held already](CONIN.md#the-doss-held-key) it looks at nothing. Otherwise, the key that waits:

| Key | What happens |
|---|---|
| Ctrl-C, or CTRL+STOP | as at [BUFIN](BUFIN.md): under MSX-DOS the break handler prints `^C` and ends the program; from BASIC the program ends at `Ok` |
| Ctrl-S | output pauses until the next key; that key is gone too, and the look is made again. Ctrl-C as that key stops the program, Ctrl-P and Ctrl-N work as below |
| Ctrl-P | from here on the output also goes to the printer, a TAB as its spaces; the key is gone |
| Ctrl-N | output to the screen only; the key is gone |
| STOP alone | nothing: output does not pause |
| any other key | is held for the program's next input call |

One Ctrl-P or Ctrl-N is taken per character. The same look is made by [CONST](CONST.md), [STROUT](STROUT.md) (per
character), [LSTOUT](LSTOUT.md), [AUXIN](AUXIN.md), [AUXOUT](AUXOUT.md) and by the echo of [CONIN](CONIN.md) and [BUFIN](BUFIN.md), under
MSX-DOS and for BASIC's calls through $F37D alike. [DIRIO](DIRIO.md) and [DIRIN](DIRIN.md) do not make it.

## Errors

None.

## Our implementation

`conout_body` in [disk/kernel-console.asm](../../kernel-console.asm); the console checks in `con_chk`, [disk/kernel.asm](../../kernel.asm).

**Kernel entry:** $53A7, the page-1 address the MSX-DOS kernel calls for this function ($5454 is [DIRIO](DIRIO.md)'s: raw output); it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the CF-3300 under MSX-DOS; ours matches every case. Gated: `make bdos-acceptance` (BDOSXM, BDOSXL),
`make ctlout-acceptance` (the console keys).

- [The output matrix](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XM_table.out): every byte 0..255 through CONOUT, DIRIO and STROUT on both machines, one row per case: the column count, the cursor (CSRX, CSRY) and A after the call.
- [The column table](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XL_table.out): the column count and cursor after each kind of output.
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/02db6c303428/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/f41fda9d99c2/evidence/conkeys_probe.py)
- [The keys during output](https://github.com/andete/zerobas/blob/6d41e1e72fd7/scratchpad/AE_ctlout_fix2.out), [the STOP key](https://github.com/andete/zerobas/blob/259849cd7c43/scratchpad/AE_stopkey.out).

## Not yet measured

Nothing.

**See also:** [CONOUT](CONOUT.md) · [STROUT](STROUT.md) · [DIRIO](DIRIO.md) · [The console checks](CONOUT.md#console-checks-during-output)
