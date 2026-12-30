<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# CONST ($0B) — is a key waiting?

Answers whether a key is waiting, without taking it away from the program.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $0B.

## In / Out

| | In | Out |
|---|---|---|
| C | $0B | — |
| A | — | $FF a key is there · 0 none |

## Behaviour

CONST answers $FF when a key is held or waiting in the BIOS buffer. When the hold is empty it moves **one**
waiting key into it; the next input call returns that key. The key stays held until an input call takes it: `NEW`, `RUN` and CTRL+STOP leave it
([measured](https://github.com/andete/zerobas/blob/c147dff6c24f/evidence/diskphys_probe.py)). With two keys waiting it takes one; with a key
already held it takes none. Nothing is echoed.

The key it takes goes through the [console checks](CONOUT.md#console-checks-during-output), so CONST can end the program (Ctrl-C) or
wait (Ctrl-S). After a Ctrl-P or Ctrl-N it answers 0, also when more keys wait behind it.

## The DOS's held key

Besides the BIOS key buffer, the BDOS keeps **one key of its own**. [CONST](CONST.md) moves a waiting key
there; console output (an echo, [CONOUT](CONOUT.md)) takes a waiting key there too when the hold is empty.
Every input call serves the held key first. So a key can come back from the BDOS after the BIOS buffer has
emptied, and the order of keys can differ from what CHGET would give. The BIOS does not know the held key: CHGET
returns the key behind it, and KILBUF leaves it held.

## Errors

None.

## Our implementation

`con_chk` in [disk/kernel.asm](../../kernel.asm).

**Kernel entry:** $543C, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None in the key order: ours keeps the one-key hold as the CF-3300 does, in its cells ($F336 = $FF while a key
is held, $F337 the key; [HOLDCELL_run.out](https://github.com/andete/zerobas/blob/5a3149b357e6/evidence/HOLDCELL_run.out)). CONST takes a waiting key into
it, any console output takes one into an empty hold, and every input call serves it first.

## Evidence

Measured on the NMS 1200 and the CF-3300.

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- No key, one key: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- One key held, two waiting: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon2.asm)
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/4aae91da6f53/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/4aae91da6f53/evidence/conkeys_probe.py)
- A held key and none waiting: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon3.asm)

## Not yet measured

Nothing.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
