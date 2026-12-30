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

## Not measured

- Which key gives which code: [the input calls](../concepts/input-calls.md).

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- RULES END -->

### The runs

[`kwrd.py`](../../probes/basic/spec/kwrd.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key, and a line that starts with `~` is keys typed while the program runs. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KWD_run1.out) are compared with what the model in [`kwrd_model.py`](../../probes/basic/spec/kwrd_model.py) says must come out.
The cases, `[KWD INKEY$ 0]` and on:

- 0: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~Z']`, 1: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~zZ1']`, 2: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\r']`, 3: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x1b']`, 4: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x1c']`, 5: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x0b\x08']`, 6: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\t\x7f']`, 7: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~ ']`, 8: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x12']`, 9: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x01A']`, 10: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x82ÿ']`, 11: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~\x02']`, 12: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~"']`, 13: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', '40 NEXT', 'RUN', '~abcdef']`, 14: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 PRINT INKEY$="":PRINT INKEY$=""', 'RUN', '~Z']`, 15: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 PRINT INKEY$;INKEY$;"."', 'RUN', '~abc']`, 16: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 A$=INKEY$+INKEY$:PRINT A$', 'RUN', '~xyz']`, 17: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 IF INKEY$="Z" THEN PRINT 5', 'RUN', '~Z']`, 18: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 PRINT ASC(INKEY$)', 'RUN', '~Z']`, 19: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 PRINT INPUT$(1);INKEY$', 'RUN', '~pq']`, 20: `['10 TIME=0:PRINT 1', '20 IF TIME<250 THEN 20', '30 A$=INKEY$:IF A$="" THEN 30', '40 PRINT A$', 'RUN', '~k']`
- 21: `['10 TIME=0:A$=INKEY$:PRINT TIME<3;LEN(A$)', 'RUN']`, 22: `['PRINT LEN(INKEY$)']`, 23: `['10 A$=INKEY$:IF A$="" THEN 10', '20 PRINT A$;ASC(A$)', 'RUN', '~Q']`
- 24: `['INKEY$']`, 25: `['INKEY$=1']`, 26: `['INKEY$="A"']`, 27: `['PRINT INKEY$(1)']`, 28: `['PRINT INKEY$()']`, 29: `['A=INKEY$']`, 30: `['PRINT 1+INKEY$']`, 31: `['PRINT INKEY']`, 32: `['INKEY=3:PRINT INKEY']`, 33: `['PRINT INKEY$ 5']`
