<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# STROUT ($09) — write a string

Writes the string at DE, up to its first `$`, as if each character went through [CONOUT](CONOUT.md).

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $09.

## In / Out

| | In | Out |
|---|---|---|
| C | $09 | — |
| DE | the string, ended by `$` ($24) | — |

## Behaviour

Each character is written and counted exactly as [CONOUT](CONOUT.md) does, TAB expansion included. The `$`
itself is not written. A string cannot contain a `$`; use CONOUT for that one.

The [console checks](CONOUT.md#console-checks-during-output) run **before every character**, not once per
string: a Ctrl-C typed while a long string prints stops it in the middle of a line
([Ctrl-C during 09h output](https://github.com/andete/zerobas/blob/1cca62ed9f3c/evidence/AE_outctlc_fix.out)).

## Errors

None.

## Our implementation

`RES_PRINT`, a routine the disk ROM copies into RAM at boot ($F1C9).

## Evidence

Measured on the CF-3300 under MSX-DOS; ours matches every case. Gated: `make bdos-acceptance` (BDOSXM, mode 2).

- [The output matrix](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XM_table.out): every byte 0..255 through CONOUT, DIRIO and STROUT on both machines, one row per case: the column count, the cursor (CSRX, CSRY) and A after the call.
- [The column table](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XL_table.out): the column count and cursor after each kind of output.
- [Ctrl-C, Ctrl-S, a letter and CTRL+STOP during one long string](https://github.com/andete/zerobas/blob/1dc94ecf1a8a/scratchpad/AE_strout_ctl.out): on both machines the
  `^C` lands mid-line.

## Not yet measured

Nothing beyond [CONOUT](CONOUT.md)'s list.

**See also:** [CONOUT](CONOUT.md) · [STROUT](STROUT.md) · [DIRIO](DIRIO.md) · [The console checks](CONOUT.md#console-checks-during-output)
