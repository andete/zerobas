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
buffer, waiting if both are empty. The cursor and the screen stay as they were.

Ctrl-C comes back as the key $03, under MSX-DOS and from BASIC alike. This is where DIRIN differs from
[INNOE](INNOE.md) ($08), which breaks on it. Ctrl-S, Ctrl-P and Ctrl-N are plain keys here too.

## Errors

None.

## Our implementation

`innoe_hold` in [disk/runtime.asm](../../runtime.asm), the key reader INNOE and CONIN use too.

**Kernel entry:** $5462, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None in the key order: ours keeps the one-key hold as the CF-3300 does, in its cells ($F336 = $FF while a key
is held, $F337 the key; [HOLDCELL_run.out](https://github.com/andete/zerobas/blob/5a3149b357e6/evidence/HOLDCELL_run.out)). CONST takes a waiting key into
it, any console output takes one into an empty hold, and every input call serves it first.

## Evidence

Measured on the NMS 1200 and the CF-3300.

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- A waiting key: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Ctrl-C at $01, $07 and $08: [under MSX-DOS](https://github.com/andete/zerobas/blob/227888223244/evidence/AE_dosctlc_fns.out) · [from BASIC](https://github.com/andete/zerobas/blob/227888223244/evidence/AE_basctlc_fns.out)
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/4190a6cdc801/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/4190a6cdc801/evidence/conkeys_probe.py)
- The held key first: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon2.asm)

## Not yet measured

Nothing.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
