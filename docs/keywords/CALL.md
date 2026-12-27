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

One, which nobody is likely to meet: a graphic character inside the name leaves its letter behind
([D-CALLGRAPH](../../todo/done/D-CALLGRAPH.md)). In 13 other lines the VG-8020, the FS-A1WSX and zerobas's MSX1 and MSX2+ machines
answer the same ([`callattr_probe.out`](../../evidence/callattr_probe.out)).

## Where it lives

The search through the ROMs is in [basic/format.asm](../../basic/format.asm). A cartridge gives the address of its handler in the header at
the start of its ROM.
