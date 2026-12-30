<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CALL` — a statement that lives outside BASIC's own ROM

← [Keyword pages](README.md)

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`CALL` runs a statement that another ROM in the machine adds: the disk ROM, the music ROM, a cartridge. BASIC only reads the name and asks
the ROMs, slot by slot, which of them knows it. If none does, it is `Syntax error`. `_` is a short way to write it: `_FORMAT` is
`CALL FORMAT`.

## Syntax

```
CALL name[(arguments)]
_name[(arguments)]
```

## The statements zerobas has

| Statements | For | Where |
|---|---|---|
| [`CALL FORMAT`](../concepts/disk.md) | formatting a disk | machines with a disk drive |
| [`CALL SYSTEM`](../concepts/msx-dos.md) | going to MSX-DOS | machines with a disk drive |
| [`CALL MEMINI`, `MFILES`, `MKILL`, `MNAME`](../concepts/ram-disk.md) | the RAM disk | MSX2, MSX2+, turbo R |
| [`CALL MUSIC`, `VOICE`, `VOICE COPY`, `PITCH`, `TRANSPOSE`, `TEMPER`, `BGM`, `PLAY`, `STOPM`, `AUDREG`](../concepts/fm-music.md) | FM music | MSX2+, turbo R; MSX1 and MSX2 with the music cartridge |
| [`CALL KANJI`](../concepts/kanji.md) and its companions | the kanji text screen | MSX2+, turbo R |
| [`CALL KLEN`, `KMID`, `KINSTR`, `KTYPE`, `KEXT`, `AKCNV`, `KACNV`, `JIS`, `SJIS`, `KNJ`](../concepts/kanji.md) | strings with Japanese characters | MSX2+, turbo R |
| [`CALL PAUSE`, `PCMPLAY`, `PCMREC`](../concepts/turbor-statements.md) | waiting, and sampled sound | turbo R |

Not there: `CALL RAMDISK`, `CHDRV`, `CHDIR`, `MKDIR` and `RMDIR`, which belong to Disk BASIC 2
([Known differences](../known-differences.md)).

## Details

- Small letters in the name become capitals when the line is stored: `10 _zzq(1)` lists as `10 _ZZQ(1)`.
- The blank after `CALL` may be left out.
- What stands behind the name is read by the ROM that knows it, so each statement has its own rules and its own errors.

## Errors

| When | Error |
|---|---|
| no ROM knows the name, or there is none (`CALL`, `CALL 5`, `CALL "A"`) | 2 `Syntax error` |
| anything else | the statement's own; see its page |

## Example

```
10 ON ERROR GOTO 30
20 CALL ZZQ:END
30 PRINT "Error";ERR:RESUME NEXT
RUN
Error 2
```

## Differences from the reference

One, which nobody is likely to meet: a graphic character inside the name leaves its letter behind.

## In zerobas

The search through the ROMs is in [basic/format.asm](../../basic/format.asm). A cartridge gives the address of its handler in the header at
the start of its ROM.

## Not measured

- A name with graphic characters in it: see [the differences](#differences-from-the-reference).
- Statements that a ROM in the machine knows: each has a page of its own.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- RULES END -->

### The runs

[`kwrd.py`](../../probes/basic/spec/kwrd.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key, and a line that starts with `~` is keys typed while the program runs. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KWD_run1.out) are compared with what the model in [`kwrd_model.py`](../../probes/basic/spec/kwrd_model.py) says must come out.
The cases, `[KWD CALL 0]` and on:

- 0: `['CALL ZZQ']`, 1: `['CALLZZQ']`, 2: `['_ZZQ']`, 3: `['_ ZZQ']`, 4: `['CALL ZZQ(1)']`, 5: `['CALL ZZQ,1']`, 6: `['CALL ZZQ:PRINT 1']`, 7: `['PRINT 1:CALL ZZQ']`, 8: `['CALL ZZQ 1/0']`, 9: `['CALL ZZQ("A")']`, 10: `['IF 1 THEN _ZZQ']`, 11: `['CALL ABCDEFGHIJKLMNO']`, 12: `['CALL ABCDEFGHIJKLMNOP']`, 13: `['CALL ABCDEFGHIJKLMNOPQRSTUVWXYZABCDE']`, 14: `['CALL Z']`, 15: `['CALL Z1']`, 16: `['10 ON ERROR GOTO 30', '20 CALL ZZQ:PRINT 2', '25 END', '30 PRINT ERR;ERL:RESUME NEXT', 'RUN']`, 17: `['10 ON ERROR GOTO 30', '20 _ZZQ', '25 END', '30 PRINT ERR;ERL:RESUME NEXT', 'RUN']`
- 18: `['CALL']`, 19: `['_']`, 20: `['CALL 5']`, 21: `['CALL "A"']`, 22: `['CALL:']`, 23: `['CALL,']`, 24: `['CALL (1)']`, 25: `['CALL:PRINT 1']`, 26: `['CALL=1']`, 27: `['_=1']`, 28: `['_5']`
- 29: `['10 _zzq(1)', 'LIST']`, 30: `['10 call zzq', 'LIST']`, 31: `['10 callzzq', 'LIST']`, 32: `['10 CALL ZZQ PRINT', 'LIST']`, 33: `['10 call print', 'LIST']`, 34: `['10 call zzq:print 1', 'LIST']`, 35: `['10 call zzq("a",b$)', 'LIST']`, 36: `['10 a_b=1', 'LIST']`, 37: `['10 _ zz q', 'LIST']`, 38: `['PRINT CALL']`, 39: `['A=_']`
