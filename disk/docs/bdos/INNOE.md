<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# INNOE ($08) — read a key, no echo

Waits for a key and returns it, without echo.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $08.

## In / Out

| | In | Out |
|---|---|---|
| C | $08 | — |
| A | — | the key |

## Behaviour

As [DIRIN](DIRIN.md): the held key first, then the BIOS buffer, no echo. When a key is held, INNOE serves it and
leaves the waiting one in the BIOS buffer.

**Ctrl-C** is the exception: a break, not a key. Under MSX-DOS the break handler prints `^C` and the program ends. From BASIC (a `CALL $F37D`)
the program ends at `Ok`, with no echo. Both are what [BUFIN](BUFIN.md) does with Ctrl-C.

**Ctrl-P and Ctrl-N** switch the printer echo on and off and are not returned: INNOE waits for the next key.
**Ctrl-S** comes back as the key $13.

## Errors

None.

## Our implementation

`innoe_body` in [disk/kernel-console.asm](../../kernel-console.asm): the key from `innoe_hold`, then `cc_chk` in [disk/runtime.asm](../../runtime.asm) for Ctrl-C, Ctrl-P and Ctrl-N.

**Kernel entry:** $544E, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None in the key order: ours keeps the one-key hold as the CF-3300 does, in its cells ($F336 = $FF while a key
is held, $F337 the key; [HOLDCELL_run.out](https://github.com/andete/zerobas/blob/5a3149b357e6/evidence/HOLDCELL_run.out)). CONST takes a waiting key into
it, any console output takes one into an empty hold, and every input call serves it first.

## Evidence

Measured on the NMS 1200 and the CF-3300.

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- A waiting key: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Ctrl-C at $01, $07 and $08: [under MSX-DOS](https://github.com/andete/zerobas/blob/227888223244/evidence/AE_dosctlc_fns.out) · [from BASIC](https://github.com/andete/zerobas/blob/227888223244/evidence/AE_basctlc_fns.out)
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/4aae91da6f53/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/4aae91da6f53/evidence/conkeys_probe.py)
- Held and waiting keys: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon3.asm)

## Not yet measured

Nothing.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
