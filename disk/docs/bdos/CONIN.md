<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# CONIN ($01) — read a key, with echo

Waits for a key, returns it, and echoes it to the screen.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $01.

## In / Out

| | In | Out |
|---|---|---|
| C | $01 | — |
| A | — | the key |

## Behaviour

The [held key](#the-doss-held-key) comes first; otherwise CONIN waits for a key. The echo goes through the
console like [CONOUT](CONOUT.md)'s output, with these cases:

| Key | Echo |
|---|---|
| a printable character | at the cursor |
| Return ($0D) | a carriage return alone: column 1 of the same row, no line feed |
| TAB | spaces to the next multiple of 8 |
| BS, LF, CTRL+B | raw: back one column, down one row, nothing |
| CTRL+A ($01) | raw, no `^A`: the next character printed shows as a graphic |

At the right edge of the screen the echo of the next key goes on at the start of the next row ([measured](https://github.com/andete/zerobas/blob/4cd99c9341b0/probes/basic/answers/conout_edge.bas)).

**Ctrl-C** is a break, not a key: under MSX-DOS the break handler prints `^C` and the program ends; from BASIC (a
`CALL $F37D`) the program ends at `Ok`, with no echo. Both are what [BUFIN](BUFIN.md) does with Ctrl-C.

**Ctrl-P and Ctrl-N** switch the printer echo on and off and are not returned: CONIN waits for the next key.
**Ctrl-S** comes back as the key $13. The echo makes the [console checks](CONOUT.md#console-checks-during-output) for
the key that waits behind the one returned.

## The DOS's held key

Besides the BIOS key buffer, the BDOS keeps **one key of its own**. [CONST](CONST.md) moves a waiting key
there; console output (an echo, [CONOUT](CONOUT.md)) takes a waiting key there too when the hold is empty.
Every input call serves the held key first. So a key can come back from the BDOS after the BIOS buffer has
emptied, and the order of keys can differ from what CHGET would give. The BIOS does not know the held key: CHGET
returns the key behind it, and KILBUF leaves it held.

## Errors

None.

## Our implementation

`conin_body` in [disk/kernel.asm](../../kernel.asm).

**Kernel entry:** $5445, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None in the key order: ours keeps the one-key hold as the CF-3300 does, in its cells ($F336 = $FF while a key
is held, $F337 the key; [HOLDCELL_run.out](https://github.com/andete/zerobas/blob/5a3149b357e6/evidence/HOLDCELL_run.out)). CONST takes a waiting key into
it, any console output takes one into an empty hold, and every input call serves it first.

## Evidence

Measured on the NMS 1200 and the CF-3300. Gated under MSX-DOS: `make bdos-acceptance` (BDOSXK, the echo on
the screen read back; DOSL-D1, keys typed while the program waits).

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- Echo and the hold: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Ctrl-C at $01, $07 and $08: [under MSX-DOS](https://github.com/andete/zerobas/blob/227888223244/evidence/AE_dosctlc_fns.out) · [from BASIC](https://github.com/andete/zerobas/blob/227888223244/evidence/AE_basctlc_fns.out)
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/4190a6cdc801/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/4190a6cdc801/evidence/conkeys_probe.py)
- Control keys: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon3.asm)

## Not yet measured

Nothing.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
