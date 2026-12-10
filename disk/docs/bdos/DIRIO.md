<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DIRIO ($06) — direct console output and input

With E ≠ $FF, writes E to the screen raw. With E = $FF, returns a key if one is there, without waiting.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $06.

## In / Out

| | In | Out |
|---|---|---|
| C | $06 | — |
| E | a character to write, or $FF to read | kept |
| A | — | output: E · input: the key, or 0 if none |

## Behaviour

**Output (E ≠ $FF)** goes straight to CHPUT. Unlike [CONOUT](CONOUT.md): the column count is left alone, a TAB
is not expanded by the BDOS (it moves to the screen's own next tab stop), and A is E even for a TAB.

**Input (E = $FF)** never waits. It returns the [held key](#the-doss-held-key) first, then a key from the BIOS
buffer, with no echo; A = 0 when there is neither.

## The DOS's held key

Besides the BIOS key buffer, the BDOS keeps **one key of its own**. [CONST](CONST.md) moves a waiting key
there; console output (an echo, [CONOUT](CONOUT.md)) takes a waiting key there too when the hold is empty.
Every input call serves the held key first. So a key can come back from the BDOS after the BIOS buffer has
emptied, and the order of keys can differ from what CHGET would give.

## Errors

None.

## Our implementation

`bb_dirio` in [disk/fat.asm](../../fat.asm); its output side is `conout_dirio_out` in
[disk/kernel-dskfmt.asm](../../kernel-dskfmt.asm).

## Differences from the reference

Ours keeps no held key: CONST leaves the key in the BIOS buffer and output takes none. A program that calls
CONST and then reads gets the same key; one that types ahead while output runs can see keys in another
order. Tracked as D-F37DCONHOLD.

## Evidence

Output measured on the CF-3300 for every byte; ours matches. Input measured on the NMS 1200 and the CF-3300.
Gated: `make bdos-acceptance` (BDOSXM mode 1, BDOSXL).

- [The output matrix](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XM_table.out): every byte 0..255 through CONOUT, DIRIO and STROUT on both machines, one row per case: the column count, the cursor (CSRX, CSRY) and A after the call.
- [The column table](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XL_table.out): the column count and cursor after each kind of output.
Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- Input with a key: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Input with nothing held or waiting: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon2.asm)
- The held key served first: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon3.asm)

## Not yet measured

- Whether DIRIO output makes the console checks (Ctrl-C, Ctrl-S). Ours does not.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
