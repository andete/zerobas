<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DIRIO ($06) — direct console output and input

With E ≠ $FF, writes E to the screen raw. With E = $FF, returns a key if one is there, without waiting.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $06.
The MSX-DOS kernel reaches it at the disk ROM's entry **$5454**; a DOS or a program may call that entry
directly too.

## In / Out

| | In | Out |
|---|---|---|
| C | $06 | — |
| E | a character to write, or $FF to read | kept |
| A | — | output: E · input: the key, or 0 if none |

## Behaviour

**Output (E ≠ $FF)** goes straight to CHPUT. Unlike [CONOUT](CONOUT.md): the column count is left alone, a TAB
is not expanded by the BDOS (it moves to the screen's own next tab stop), and A is E even for a TAB.
It makes no [console checks](CONOUT.md#console-checks-during-output): a waiting key stays where it is.

**Input (E = $FF)** never waits. It returns the [held key](#the-doss-held-key) first, then a key from the BIOS
buffer, with no echo; A = 0 when there is neither.

## The $5454 entry

$5454 is DIRIO for every caller, whatever C holds: E = $FF reads a key (or 0) without waiting, echo or a
Ctrl-C check, so a ^C typed comes back as 3 with no BREAK; any other E is written raw, the column count left
alone whatever C and $F306 hold (a program calling $5454 itself through CALSLT, and MSX-DOS's own sign-on, get the
same; [C54_run.out](https://github.com/andete/zerobas/blob/3f67bf183eb7/evidence/C54_run.out)). [CONOUT](CONOUT.md) has its own entry, $53A7, and prints $FF
like any character.

## The DOS's held key

Besides the BIOS key buffer, the BDOS keeps **one key of its own**. [CONST](CONST.md) moves a waiting key
there; console output (an echo, [CONOUT](CONOUT.md)) takes a waiting key there too when the hold is empty.
Every input call serves the held key first. So a key can come back from the BDOS after the BIOS buffer has
emptied, and the order of keys can differ from what CHGET would give. The BIOS does not know the held key: CHGET
returns the key behind it, and KILBUF leaves it held.

## Errors

None.

## Our implementation

`dirio54` in [disk/kernel-console.asm](../../kernel-console.asm), behind $F37D and $5454; the output side is `conout_dirio_out` in
[disk/kernel-dskfmt.asm](../../kernel-dskfmt.asm).

## Differences from the reference

None in the key order: ours keeps the one-key hold as the CF-3300 does, in its cells ($F336 = $FF while a key
is held, $F337 the key; [HOLDCELL_run.out](https://github.com/andete/zerobas/blob/5a3149b357e6/evidence/HOLDCELL_run.out)). CONST takes a waiting key into
it, any console output takes one into an empty hold, and every input call serves it first.

## Evidence

Output measured on the CF-3300 for every byte; ours matches. Input measured on the NMS 1200 and the CF-3300.
Gated: `make bdos-acceptance` (BDOSXM mode 1, BDOSXL).

- [The output matrix](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XM_table.out): every byte 0..255 through CONOUT, DIRIO and STROUT on both machines, one row per case: the column count, the cursor (CSRX, CSRY) and A after the call.
- [The column table](https://github.com/andete/zerobas/blob/9152f845d31e/scratchpad/XL_table.out): the column count and cursor after each kind of output.
Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- [The $5454 entry called directly](https://github.com/andete/zerobas/blob/c51fbd5e6a52/evidence/DIRIO54_run.out): E = $FF with C = 0, 2 and 6, a ^C, a character, and BDOS $02 with E = $FF, on both references and ours · [probe](https://github.com/andete/zerobas/blob/c51fbd5e6a52/probes/disk/dirio54.asm)
- Input with a key: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Input with nothing held or waiting: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon2.asm)
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/fe7d05fd064a/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/f41fda9d99c2/evidence/conkeys_probe.py)
- The held key served first: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon3.asm)

## Not yet measured

Nothing.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
