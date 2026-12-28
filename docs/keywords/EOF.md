<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `EOF` — has a file been read to its end?

> **Compared with the real machines:** no difference known.

## Summary

`EOF(n)` is −1 (true) when nothing is left to read on channel `n`, and 0 while there is. It is how a program reads a
file it did not write itself: `IF EOF(1) THEN ... ELSE LINE INPUT #1,A$`. The channel must be open for input (see
[`OPEN`](OPEN.md)). Disk channels follow the National CF-3300; the cassette channel too.

## Syntax

```
EOF(<channel number>)
```

## Details

- **It looks at the next byte without reading it.** `EOF(1)` turns −1 as soon
  as the next byte is the end of the file or the Ctrl-Z end mark that
  [`CLOSE`](CLOSE.md) writes — even if more bytes follow the Ctrl-Z.
- **After the last line, it is already true.** `LINE INPUT #` and `INPUT #`
  take the line feed after the carriage return with them, so once the last
  line is read the Ctrl-Z is next and `EOF` is −1. The loop
  `IF EOF(1) THEN ... : LINE INPUT #1,A$` reads exactly the lines that were
  written. `INPUT$` takes bytes one by one and leaves the line feed.
- **A file read past its end** is `Input past end` (55) on the read, not on
  `EOF`.
- **A channel open for output, append or random access** is
  `Bad file mode` (61) — random included.
- **A cassette channel open for input works the same way**: 0, 0, then −1
  after the last line.
- **A screen or printer channel** (`"CRT:"`) is `Illegal function call` (5).

### Errors

| situation | error |
|---|---|
| the channel is not open (`EOF(1)`), or channel 0 | 59 `File not OPEN` |
| a channel past `MAXFILES` (`EOF(16)`) | 52 `Bad file number` |
| a channel below 0 or above 255 | 5 `Illegal function call` |
| a channel open for output, append or random access | 61 `Bad file mode` |
| a `CRT:` channel | 5 `Illegal function call` |
| a string as the channel (`EOF("A")`) | 13 `Type mismatch` |

## Example

```
10 OPEN "E.TXT" FOR OUTPUT AS #1
20 PRINT #1,"L1":PRINT #1,"L2"
30 CLOSE #1
40 OPEN "E.TXT" FOR INPUT AS #1
50 IF EOF(1) THEN 80
60 LINE INPUT #1,A$:PRINT A$;EOF(1)
70 GOTO 50
80 CLOSE #1:ON ERROR GOTO 120
90 PRINT EOF(1)
100 OPEN "F" FOR OUTPUT AS #1
110 PRINT EOF(1):CLOSE:END
120 PRINT "Error";ERR:RESUME NEXT
RUN
L1 0
L2-1
Error 59
Error 61
```

The loop reads two lines, and `EOF` is already −1 after the second. Line 90
asks a closed channel, line 110 one open for output.

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_eof.out)).

## Differences from the reference

None known.

Not measured: `EOF` on a cassette channel open for output — the CF-3300 never came back from opening one with an input
tape in the recorder.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

`fn_eof` in [basic/expr.asm](../../basic/expr.asm) checks the file and its mode. For a disk file the disk ROM looks ahead (hook H.EOF, `ms_eof` in
[disk/kernel-append.asm](../../disk/kernel-append.asm)), for the cassette `eof_dev` in [basic/expr.asm](../../basic/expr.asm).

The tests are `make kwsweep eofcas-acceptance badfnum-acceptance kwram`.
