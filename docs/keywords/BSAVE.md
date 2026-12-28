<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `BSAVE` — save a block of memory to a file

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`BSAVE "file",start,end` writes the bytes from `start` to `end` (both
included) to a file, with a header that lets [`BLOAD`](BLOAD.md) put them back
in the same place. An optional fourth address says where `BLOAD ...,R` should
start running them. It works on disk and on cassette.

## Syntax

```
BSAVE <file name>,<start>,<end>[,<exec>]
BSAVE <file name>,<start>,<end>,S          (disk only: save video memory)
```

The file name is a string expression and may carry a device (`"A:X.BIN"`,
`"CAS:X"`). The addresses are numeric expressions; a hexadecimal literal such
as `&HC800` is the usual way to write them.

## Details

- **The file is a 7-byte header plus the bytes.** The header is `&HFE`, then
  the start, end and exec addresses, low byte first.
- **The exec address defaults to the start.** With a fourth argument of
  `&HC900` on a block saved from `&HC800`, the header's seventh byte (the
  exec's high byte) reads 201; without it, 200.
- **The exec address can be a variable**: `BSAVE "F",&HC000,&HC00F,Q` saves
  with exec = Q.
- **The letter `S` is the flag in the third place only.** `BSAVE "F",S,E` saves from the variable `S` to the variable `E`.
  An exec address and `,S` together are `Syntax error`, and no file is made ([32 forms on five machines](../../evidence/binform_probe.out)).
- **`,S` saves video memory — on disk only.** On a disk `,S` is the VRAM flag,
  and `,SX` is `Syntax error`. On cassette there is no flag: in
  `BSAVE "CAS:X",&HC000,&HC010,S` the `S` is a variable used as the exec
  address.
- **The exec is checked like an address**: `70000` is `Overflow` (6) and
  `"A"` is `Type mismatch` (13), and on disk the file is then not created.
- **The rest of the line runs**: `BSAVE "X.BIN",A,B:PRINT "saved"` prints.
- **Junk after the arguments is `Syntax error`, and no file is written**
  (`BSAVE "X.BIN",&HD000,&HD0FF 5`): the whole statement is read before the
  file is opened.
- **No wildcards** in the name (56 `Bad file name`), and on cassette a `.` ends it: `"CAS:PF.X"` writes `PF`.
- **An open output file is left alone**: a `BSAVE` between two `PRINT #1`s
  does not disturb the file being written on channel 1.
- **On a machine without a disk ROM** a name with no device goes to the cassette, and
  a drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the end address left out (`BSAVE "X.BIN",&HC000`) | 2 `Syntax error` |
| a fifth argument, `,S` after an exec address too | 2 `Syntax error` |
| the end address below the start; a start below `&H8000` without `,S` | 5 `Illegal function call` |
| a string as an address (`BSAVE "X.BIN","A",1`) | 13 `Type mismatch` |
| a number instead of a name (`BSAVE 5,1,2`) | 13 `Type mismatch` |
| an exec past 65535 | 6 `Overflow` |
| a drive name on a machine without a disk ROM | 56 `Bad file name` |

## Example

```
10 ON ERROR GOTO 110
20 A=&HC800
30 FOR I=0 TO 4:POKE A+I,65+I:NEXT
40 BSAVE "ABC.BIN",A,A+4
50 FOR I=0 TO 4:POKE A+I,0:NEXT
60 BLOAD "ABC.BIN"
70 FOR I=0 TO 4:B$=B$+CHR$(PEEK(A+I))
80 NEXT:PRINT B$
90 BSAVE "X.BIN",A
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
ABCDE
Error 2
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_bsave.out)).

## Differences from the reference

None known.

While a long disk write runs, the CF-3300 loses some of the keys you type; zerobas nearly none.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them

## In zerobas

- `bsv_name` in [basic/files.asm](../../basic/files.asm) reads the name. For a disk file the disk ROM takes the statement over at the hook H.PARD
  ([disk/kernel-binio.asm](../../disk/kernel-binio.asm)).
- Tape: `tap_bsave` in [basic/tapefile.asm](../../basic/tapefile.asm).

The tests are `make kwsweep bsavevar-acceptance caswbrk-acceptance tapetail-acceptance asavechan-acceptance nodiskverbs-acceptance kwram`.
