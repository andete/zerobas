<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `CMD` — a word for an extension

> **Compared with the real machines:** no difference known.

## Summary

BASIC has no `CMD` of its own. A cartridge or a program can add one through the hook H.CMD
([how](../concepts/extension-hooks.md)). Without that, every statement that starts with `CMD` is `Illegal function call`
(error 5), whatever follows. [`SET`](SET.md) and [`IPL`](IPL.md) are the same kind of word.

## Syntax

```
CMD [<anything>]
```

Without an extension there is no form that does something.

## Details

- **Refused on sight**: `CMD`, `CMD 1` and `CMD "A"` are all error 5. The
  rest of the statement is never read.
- **The same with and without a disk drive.**
- **Trappable**: `ON ERROR GOTO` catches it like any other error 5.

## Example

```
10 ON ERROR GOTO 60
20 CMD
30 CMD 1
40 CMD "A"
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
Error 5
Error 5
Error 5
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_cmd.out)).

## Differences from the reference

None known.

## In zerobas

- The word is in the keyword table, [basic/kwtable.inc](../../basic/kwtable.inc).
- Its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the
  hook H.CMD itself; the run loop puts `Illegal function call` under it.

The tests are `make cartentry-acceptance kwsweep kwram`.
