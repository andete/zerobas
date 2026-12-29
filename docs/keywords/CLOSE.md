<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `CLOSE` — close one channel, several, or all

> **Compared with the real machines:** no difference known.

## Summary

`CLOSE #n` finishes the work on a channel opened with [`OPEN`](OPEN.md): what is still waiting in its buffer is written
to the disk, the file gets its end-of-file mark, and the channel number is free again. A bare `CLOSE` closes every open
channel. 

## Syntax

```
CLOSE [[#]<n>[,[#]<m>...]]
```

The `#` is optional, and a list closes several channels in one statement.

## Details

- **The data reaches the disk at the close.** A file written with
  `PRINT #1,"ABC"` and closed measures 6 bytes: the three letters, a carriage
  return and line feed, and the Ctrl-Z end mark.
- **Bare `CLOSE` closes everything**, from the highest number down to 1. A short file gets its place on the disk
  when it is closed, so the last one opened often comes first there.
- **Closing a channel that is not open does nothing**, and neither does
  `CLOSE #0`. A channel past `MAXFILES` is `Bad file number` (52) — in a list,
  after the channels before it have been closed and written.
- **A full disk is reported at the close**, because that is when a short
  file's first cluster is allocated: `CLOSE` is `Disk full` (66) and the
  channel stays open; a second `CLOSE` frees it.
- **Other statements close files too**: `MAXFILES=` and an accepted
  [`CLEAR`](CLEAR.md) close every open channel, after which a `PRINT #1` is
  `File not OPEN` (59). [`LOAD`](LOAD.md) and [`RUN`](RUN.md) with a name do too, but with `,R` they leave the files
  open for the next program.

### Errors

| situation | error |
|---|---|
| a channel past `MAXFILES` (`CLOSE #16`) | 52 `Bad file number` |
| a channel below 0 or above 255 (`CLOSE #-1`) | 5 `Illegal function call` |
| a string as a channel (`CLOSE "A"`, `CLOSE #"A"`) | 13 `Type mismatch` |
| a list ending in a comma (`CLOSE 1,`) | 24 `Missing operand` |
| the disk fills up | 66 `Disk full` |

## Example

```
10 OPEN "C.TXT" FOR OUTPUT AS #1
20 PRINT #1,"ABC"
30 CLOSE #1
40 OPEN "C.TXT" FOR INPUT AS #1
50 PRINT LOF(1):CLOSE
60 ON ERROR GOTO 90
70 CLOSE #1:CLOSE #0:CLOSE #2
80 CLOSE #-1:END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 6
Error 52
Error 5
```

`CLOSE #1` and `CLOSE #0` on line 70 are silent; `#2` is past the default
`MAXFILES` of 1.

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_close.out)).

## Differences from the reference

None known.

While a long disk write runs, the CF-3300 loses some of the keys you type; zerobas nearly none.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

- `ex_close` in [basic/filestmt.asm](../../basic/filestmt.asm) reads the list. `fch_do_close_ch` in [basic/files.asm](../../basic/files.asm) closes one file, `fch_close_all` all of them.
- What is left of a disk file's output, its Ctrl-Z and the directory entry are the disk ROM's (hook H.NTFL, [disk/kernel-chanout.asm](../../disk/kernel-chanout.asm)).
- `SAVE` and `LOAD` use file 0. When an error stops them the prompt closes it: `file_close0` in [basic/filestmt.asm](../../basic/filestmt.asm).

The tests are `make kwsweep badfnum-acceptance diskfull-acceptance clearclose-acceptance dout-acceptance putdir-acceptance kwram`.
