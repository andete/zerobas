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
The cases, `[KWD CMD 0]` and on:

- 0: `['CMD']`, 1: `['CMD 1']`, 2: `['CMD"A"']`, 3: `['CMD ZZZ QQQ']`, 4: `['CMD=1']`, 5: `['CMD,1']`, 6: `['CMD)']`, 7: `['CMDON']`, 8: `['CMD1/0']`, 9: `['PRINT 1:CMD:PRINT 2']`, 10: `['IF 1 THEN CMD']`, 11: `['cmd 1']`, 12: `['PRINT 1:CMDX:PRINT 2']`, 13: `['10 ON ERROR GOTO 30', '20 CMD 1:PRINT 2', '25 END', '30 PRINT ERR;ERL:RESUME NEXT', 'RUN']`
- 14: `['PRINT CMD']`, 15: `['A=CMD']`, 16: `['PRINT 1+CMD(1)']`, 17: `['XCMD=1']`, 18: `['ACMD=1:PRINT 2']`, 19: `['10 cmd zz 1', 'LIST']`, 20: `['10 PRINTCMD', 'LIST']`
