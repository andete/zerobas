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

## Not measured

- With an extension that takes the hook: `make cartentry-acceptance` has that.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- RULES END -->

### The runs

[`kwrd.py`](../../probes/basic/spec/kwrd.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key, and a line that starts with `~` is keys typed while the program runs. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KWD_run1.out) are compared with what the model in [`kwrd_model.py`](../../probes/basic/spec/kwrd_model.py) says must come out.
The cases, `[KWD IPL 0]` and on:

- 0: `['IPL']`, 1: `['IPL 1']`, 2: `['IPL"A"']`, 3: `['IPL ZZZ QQQ']`, 4: `['IPL=1']`, 5: `['IPL,1']`, 6: `['IPL)']`, 7: `['IPLON']`, 8: `['IPL1/0']`, 9: `['PRINT 1:IPL:PRINT 2']`, 10: `['IF 1 THEN IPL']`, 11: `['ipl 1']`, 12: `['PRINT 1:IPLX:PRINT 2']`, 13: `['10 ON ERROR GOTO 30', '20 IPL 1:PRINT 2', '25 END', '30 PRINT ERR;ERL:RESUME NEXT', 'RUN']`
- 14: `['PRINT IPL']`, 15: `['A=IPL']`, 16: `['PRINT 1+IPL(1)']`, 17: `['XIPL=1']`, 18: `['AIPL=1:PRINT 2']`, 19: `['10 ipl zz 1', 'LIST']`, 20: `['10 PRINTIPL', 'LIST']`
