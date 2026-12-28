<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `INKEY$` — the key waiting in the keyboard buffer, if any

> **Compared with the real machines:** no difference known.

## Summary

`INKEY$` returns the next key waiting in the keyboard buffer, as a
one-character string, or the empty string `""` if no key is waiting. It never
waits: that is the difference from [`INPUT`](INPUT.md) and `INPUT$`. The usual
way to wait for a key is a loop:

```
10 A$=INKEY$:IF A$="" THEN 10
```

## Syntax

```
INKEY$
```

No arguments and no parentheses.

## Details

- **It does not wait.** With nothing typed, `INKEY$` is `""` (length 0) at
  once, and the program carries on.
- **A waiting key comes back as a one-character string**: a program polling
  with the loop above and a `Z` typed while it runs gets `"Z"`.
- **The result is a string**, so `A=INKEY$` is `Type mismatch` (error 13).
  
- **Ctrl-STOP puts `CHR$(3)` in the buffer** as well as stopping the program.
- **It works inside a string expression**, `PRINT INKEY$` included — that is
  how the empty case is tested. Each `INKEY$` in a line reads at most one key:
  `PRINT INKEY$=""` takes one key and compares it.

## Example

```
10 A$=INKEY$
20 PRINT "[";A$;"]";LEN(A$)
30 ON ERROR GOTO 60
40 A=INKEY$
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
[] 0
Error 13
```

Nothing is typed while it runs, so `INKEY$` returns the empty string.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_inkey_s.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## In zerobas

`str_fn_inkey` in [basic/str-engine.asm](../../basic/str-engine.asm). It asks
the BIOS whether a key is waiting (`CHSNS`) and, only if one is, takes it
(`CHGET`). 

The tests are `make string-acceptance kwsweep prstr2x-acceptance kwram`.
