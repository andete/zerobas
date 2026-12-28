<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CHSNS` ($009C) — is a character waiting?

`CHSNS` tells whether a key has been typed that [CHGET](CHGET.md) would return at once.

```
WAIT:   CALL $009C
        JR   Z,WAIT     ; nothing yet
        CALL $009F      ; A = the character
```

| | |
|---|---|
| **In** | nothing |
| **Out** | Z: set when no character is waiting. A: how many are waiting, as the difference between the low bytes of `PUTPNT` and `GETPNT`. Interrupts are on |
| **Kept** | the characters themselves |

With the function-key line shown, `CHSNS` also draws keys 6 to 10 while SHIFT is held
([measured](../../evidence/chsnskey_probe.out)).

## Differences from the reference

None: every rule holds on zerobas.

## How it was measured

> **Spec:** FINAL (2026-11-18)

Together with CHGET: the rules and the runs are on [its page](CHGET.md#how-it-was-measured).
