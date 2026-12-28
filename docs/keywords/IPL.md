<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `IPL` — a word for an extension

> **Compared with the real machines:** no difference known.

## Summary

BASIC has no `IPL` of its own. A cartridge or a program can add one through the hook H.IPL
([how](../concepts/extension-hooks.md)). Without that, every statement that starts with `IPL` is `Illegal function call`
(error 5), whatever follows. The Philips VG-8020 does this, and so does the National CF-3300 with its disk system.
[`SET`](SET.md) and [`CMD`](CMD.md) are the same kind of word.

## Syntax

```
IPL [<anything>]
```

Without an extension there is no form that does something.

## Details

- **Refused on sight**: `IPL`, `IPL 1` and `IPL ZZZ QQQ` are all error 5.
  The rest of the statement is never read, so even text that would be a
  syntax error elsewhere gives error 5, not error 2.
- **The same with and without a disk drive.**
- **Trappable**: `ON ERROR GOTO` catches it like any other error 5.

## Example

```
10 ON ERROR GOTO 60
20 IPL
30 IPL 1
40 IPL ZZZ QQQ
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
Error 5
Error 5
Error 5
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_ipl.out)).

## Differences from the reference

None known.

## In zerobas

- The word is in the keyword table, [basic/kwtable.inc](../../basic/kwtable.inc).
- Its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the
  hook H.IPL itself; the run loop puts `Illegal function call` under it.

The tests are `make cartentry-acceptance kwsweep kwram`.
