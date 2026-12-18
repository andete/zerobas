<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DIRIN ($07) — read a key, no echo

Waits for a key and returns it, without echo.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $07.

## In / Out

| | In | Out |
|---|---|---|
| C | $07 | — |
| A | — | the key |

## Behaviour

As [CONIN](CONIN.md) without the echo: the [held key](CONIN.md#the-doss-held-key) first, then the BIOS
buffer, waiting if both are empty. The cursor and the screen stay as they were. On every printable key
measured it answers as [INNOE](INNOE.md) ($08).

## Errors

None.

## Our implementation

`innoe_body` in [disk/kernel-console.asm](../../kernel-console.asm), shared with $08.

**Kernel entry:** $5462, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None in the key order: ours keeps the one-key hold as the CF-3300 does, in its cells ($F336 = $FF while a key
is held, $F337 the key; [HOLDCELL_run.out](https://github.com/andete/zerobas/blob/5a3149b357e6/evidence/HOLDCELL_run.out)). CONST takes a waiting key into
it, any console output takes one into an empty hold, and every input call serves it first.

## Evidence

Measured on the NMS 1200 and the CF-3300.

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- A waiting key: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- The held key first: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon2.asm)

## Not yet measured

- A control key (Ctrl-C, Ctrl-S) or a key of $80 and above: whether $07 and $08 then differ.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
