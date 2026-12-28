<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `BLOAD` — load a binary file into memory

> **Compared with the real machines:** no difference known.

## Summary

`BLOAD "file"` reads a file written by [`BSAVE`](BSAVE.md) back into memory, at the address stored in the file. With
`,R` it then runs the loaded machine code; with `,S` (Disk BASIC) it loads into video memory instead. It works on disk and on cassette.

## Syntax

```
BLOAD <file name>[,R][,<offset>]
BLOAD <file name>,S[,<offset>]             (disk only: load video memory)
```

The file name is a string expression (`BLOAD A$` works) and may carry a device:
`"A:X.BIN"` for a drive, `"CAS:X"` for the cassette.

## Details

- **The file says where it goes.** A BSAVE file starts with a 7-byte header:
  the byte `&HFE`, then the start, end and run (exec) addresses. `BLOAD` puts
  the bytes from the start address up to the end address.
- **`,R` runs the code** at the exec address once it is loaded. It starts with A, B and C 0, F $40, DE 7 and HL
  the exec address ([measured](../../evidence/tapestart_probe.out)). The code is CALLED: when it
  returns, the rest of the line runs, so `BLOAD "CAS:",R:BLOAD "CAS:",R` loads
  and runs two parts in turn, as tape loaders often do.
- **`,S` loads into video memory**: the header's addresses are taken as VRAM
  addresses (`&HC800` wraps to 2048 in the 16 KB VRAM), and `VPEEK` reads the
  bytes back.
- **One letter at most.** What follows `,R` or `,S` is the offset, so in `BLOAD "F",R,S` the `S` is a variable, and a letter after the
  offset is `Syntax error` ([32 forms on five machines](../../evidence/binform_probe.out)).
- **The offset** is added to the start, end and exec address alike:
  `BLOAD "X.BIN",&H1000` loads 4096 bytes higher, and with `,R` runs the code
  at its moved exec address. The offset is an address (−32768 to 65535), and
  the sum wraps round 64 KB: a file saved at `&HC000` loads at `&HB000` with an
  offset of `&HF000` or of `61440`. A variable works too: in
  `BLOAD "X.BIN",Q` the `Q` is the offset. From tape the offset moves the bytes only: `BLOAD "CAS:X",R,&H100` starts the address in the file.
- **The tail is checked before the file is looked up**: `BLOAD "NOSUCH.BIN","A"`
  is `Type mismatch` (13), not `File not found`.
- **The rest of the line runs**: `BLOAD "X.BIN":DEFUSR=&HC000` works.
- **On cassette** (`BLOAD "CAS:name"`), the tape is searched by name and only
  binary files count: a BASIC program of the same name is stepped over without
  a word. The search prints `Skip :` for each binary file passed over and
  `Found:` for the one taken. A `.` ends the name: `"CAS:AB.C"` looks for `AB`. Without a name the next binary
  file is taken. A tape search that is broken with Ctrl-STOP is
  `Device I/O error` (19); a file that is not on the tape is not an error —
  the machine keeps searching.
- **On a machine without a disk ROM** a name with no device reads the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the file does not exist on the disk | 53 `File not found` |
| the file exists but is not a BSAVE file (no `&HFE` first byte), even if it is called `.BIN` | 61 `Bad file mode` |
| a number instead of a name (`BLOAD 5`) | 13 `Type mismatch` |
| a string as the offset | 13 `Type mismatch` |
| an offset past 65535 (`70000`) | 6 `Overflow` |
| no name at all (`BLOAD`) | 24 `Missing operand` |
| a tape search broken with Ctrl-STOP | 19 `Device I/O error` |
| a drive name on a machine without a disk ROM | 56 `Bad file name` |

A `*` or `?` in the name is `Bad file name` (56).

## Example

On a disk holding `PROG.BIN`, a BSAVE file of 50 bytes at `&HC000` whose
first byte is 62 and last byte 31, and `HI.TXT`, a text file:

```
10 ON ERROR GOTO 90
20 POKE &HC000,7
30 BLOAD "PROG.BIN"
40 PRINT PEEK(&HC000);PEEK(&HC031)
50 BLOAD "PROG.BIN",&H100
60 PRINT PEEK(&HC100)
70 BLOAD "HI.TXT"
80 BLOAD "NONE.BIN":END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 62  31
 62
Error 61
Error 53
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_bload.out)).

## Differences from the reference

None known.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM

## In zerobas

- `ex_bload` in [basic/files.asm](../../basic/files.asm) reads the name. For a disk file the disk ROM takes the statement over at the hook H.PARD
  ([disk/kernel-binio.asm](../../disk/kernel-binio.asm)).
- Tape: `tap_bload` in [basic/tapefile.asm](../../basic/tapefile.asm); the search is `cas_find` in [basic/tape.asm](../../basic/tape.asm).
- `load_handoff` in [basic/tapefile.asm](../../basic/tapefile.asm) calls the loaded code for `,R`, for a disk file too, and runs the rest of the line.

The tests are `make kwsweep bloadofs-acceptance casbin-acceptance castype-acceptance casbrk-acceptance dskmsg-acceptance nodiskverbs-acceptance casrbrk-acceptance basicint-acceptance pin-check bloadrtail-acceptance kwram`.
