<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `FIELD` — name the parts of a random-file record

> **Compared with the real machines:** no difference known.

## Summary

`FIELD #n, w AS v$, ...` divides the record buffer of random-access channel
`n` into named pieces: the first `w` bytes become `v$`, the next ones the
next variable, and so on. The variables are windows onto the buffer, not
copies: [`LSET`](LSET.md) and [`RSET`](RSET.md) fill them before `PUT`
writes the record, and after `GET` reads a record they show its bytes. It is
a statement of Disk BASIC.

## Syntax

```
FIELD [#]<channel>, <width> AS <string variable> [, <width> AS <string variable> ...]
```

The channel must be open for random access (`OPEN "f" AS #n LEN=r`, with no
`FOR`). The `#` may be left out.

## Details

- **The pieces follow each other** from the start of the record:
  `FIELD #1,4 AS A$,4 AS B$` makes `A$` bytes 1–4 and `B$` bytes 5–8.
- **A width is a number from 0 to 255**, truncated toward zero (`10.7` is
  10); 0 is legal and gives an empty piece. A negative width or one above 255
  is `Illegal function call` (error 5); 70000 is `Overflow` (error 6).
- **Blanks may stand inside `AS`**, as in `OPEN`: `FIELD #1,8 A S A$` works.
- **The widths together may not exceed the record length** set by `LEN=`:
  `FIELD #1,9 AS A$` on a channel opened with `LEN=8` is `FIELD overflow`
  (error 50).
- **Each channel's pieces are its own.** With two random files open and a
  `FIELD` on each, a `GET` on one does not change what the other's variables
  read.
- **Closing the file does not undo the `FIELD`**: the variable still reads
  the last record after `CLOSE` — the common pattern of reading a record,
  closing, then using the value.
- **Opening a file does not blank the record**: a field shows what the buffer last held, until `LSET` or `GET`.
- **On a machine without a disk ROM** `FIELD` is `Illegal
  function call` (error 5).

### Errors

| situation | error |
|---|---|
| the channel is not open | 59 `File not OPEN` |
| a channel above `MAXFILES` (`FIELD #16,...`) | 52 `Bad file number` |
| the channel is open for sequential input or output | 61 `Bad file mode` |
| the widths add up to more than the record length | 50 `FIELD overflow` |
| a negative width, or above 255 | 5 `Illegal function call` |
| a string as the width, or a numeric variable after `AS` | 13 `Type mismatch` |
| no `AS` part (`FIELD #1,4`) | 2 `Syntax error` |

## Example

```
10 OPEN "F.DAT" AS #1 LEN=8
20 FIELD #1,4 AS A$,4 AS B$
30 LSET A$="AB":RSET B$="CD":PUT #1,1
40 LSET A$="WXYZ":PUT #1,2
50 GET #1,1:PRINT "[";A$;"][";B$;"]"
60 ON ERROR GOTO 90
70 FIELD #1,9 AS C$
80 CLOSE:END
90 PRINT "Error";ERR:RESUME NEXT
RUN
[AB  ][  CD]
Error 50
```

Record 2 overwrote the buffer with `WXYZ`; reading record 1 back brings
`AB  ` and `  CD` into view again.

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_field.out)).

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM `ms_fiel` ([disk/kernel-console.asm](../../disk/kernel-console.asm)) checks the file and, for each `w AS v$`, points the variable into the file's record at
`VARPTR(#n)+9`.

The tests are `make diskbasic-acceptance fldwidth-acceptance fldary-acceptance kwsweep nodisk-acceptance kwram`.
