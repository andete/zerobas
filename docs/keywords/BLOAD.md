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
  addresses (on an MSX1 `&HC800` wraps to 2048, as there are 16 KB), and `VPEEK` reads the
  bytes back. On an MSX2 the addresses go on to 65535, in the page of `SET PAGE` that is drawn in ([measured](../../probes/basic/answers/bload5.msx2.bas)).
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
  a word. A `BLOAD` that is typed prints `Skip :` for each binary file passed over and `Found:` for the one taken; in a program it prints neither. A `.` ends the name: `"CAS:AB.C"` looks for `AB`. Without a name the next binary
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
| the file is open on a channel | 54 `File already open` |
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

The tests are `make kwsweep bloadofs-acceptance casbin-acceptance castype-acceptance casbrk-acceptance dskmsg-acceptance nodiskverbs-acceptance casrbrk-acceptance basicint-acceptance pin-check bloadrtail-acceptance statesweep-acceptance`.

## Not measured

- The rules for a file on a tape: [the cassette](../concepts/cassette.md) says what is known.
- What a file that ends before its end address leaves in video memory with `,S`.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/bload_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/bload_rules.py --write` -->

**10 rules; 10 hold on the reference. Of the 417 recorded outputs (the errors' numbers one after the other, V, V$, the bytes at &HD000-&HD00F and &HD100-&HD107, and the case's own files on the disk): 417 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. What it does

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BLOAD-PLACE** BLOAD puts the bytes of the file at the start address that the file names, and the program goes on. Files that are open stay open; one that is open itself is error 54. | 11 | ✓ | ✓ |
| **R-BLOAD-LENGTH** It loads up to the end address in the file. What the file has behind that is left out, a file that ends sooner is no error, and an end below the start loads nothing. | 4 | ✓ | ✓ |
| **R-BLOAD-OFFSET** The number behind the comma is added to the start, the end and the run address, and the sum goes round at 65536. | 16 | ✓ | ✓ |
| **R-BLOAD-RUN** With ,R the code at the run address is called when the file is in. The program goes on after it. An offset may follow the R behind another comma. | 7 | ✓ | ✓ |
| **R-BLOAD-VIDEO** With ,S the bytes go to video memory. The addresses go round at 16384. An offset may follow here too. | 7 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BLOAD-HEAD** A file whose first byte is not &HFE, and an empty one, is error 61, with ,R and ,S too. | 5 | ✓ | ✓ |
| **R-BLOAD-NAME** The name follows the rules of OPEN. An empty one, one with * or ?, and CRT:, LPT: or GRP: are error 56, a drive that is not there is error 62, a number is error 13. A file that is not on the disk is error 53. | 13 | ✓ | ✓ |
| **R-BLOAD-NUMBER** An address is -32768 to 65535, past that it is error 6; a string is error 13. A negative one stands for that number + 65536. It is rounded to six digits, and a fraction that is left is cut off, above 32767 it goes up: 53248.1 is 53249. | 9 | ✓ | ✓ |
| **R-BLOAD-FORM** Nothing behind BLOAD or behind a comma is error 24, other wrong forms are error 2. An R or S right behind the first comma is always the option, so a variable R needs brackets there. Behind an offset there is no option. | 23 | ✓ | ✓ |
| **R-BLOAD-ORDER** First the name is checked, then the rest of the statement, and last whether the file is there. | 9 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kbin.py`](../../probes/basic/spec/kbin.py) runs the cases in BASIC programs with `ON ERROR` on a disk with our own small files, on a National CF-3300 and on zerobas. Each case starts with `&HD000`-`&HD1FF` full of dots and `Q` = 256. An `@` in a name stands for two letters of the case's own; the other files are listed in `FILES` in the program.
What is kept: the errors, `V`, `V$`, the bytes at `&HD000` and `&HD100`, and the case's own files as the disk then holds them.
[Its results](../../evidence/KBI_run1.out) are compared with what the model in [`kbin_model.py`](../../probes/basic/spec/kbin_model.py) says must come out.
The cases, `[KBI BLOAD 0]` and on:

- 0: `BLOAD"A"`, 1: `BLOAD"O"`, 2: `BLOAD"S"`, 3: `BLOAD"A":BLOAD"O"`, 4: `BLOAD"A:A"`, 5: `X$="A":BLOADX$`, 6: `BLOAD"A":V=1`, 7: `BLOAD"a"`, 8: `BLOAD"R":V=PEEK(&HD100)`, 9: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"one":BLOAD"A":PRINT#1,"two"`, 10: `OPEN"A"FORINPUTAS#1:BLOAD"A":V=LOF(1)`
- 11: `BLOAD"K"`, 12: `BLOAD"L"`, 13: `BLOAD"J"`, 14: `BLOAD"B"`
- 15: `BLOAD"A",256`, 16: `BLOAD"A",&H100`, 17: `BLOAD"A",Q`, 18: `BLOAD"A",-256+512`, 19: `BLOAD"A",3.9`, 20: `BLOAD"A",0`, 21: `BLOAD"A",65535`, 22: `BLOAD"A",-1`, 23: `BLOAD"A",65280+512`, 24: `BLOAD"A",(Q)`, 25: `BLOAD"A",Q+1`, 26: `BLOAD"A",-65280`, 27: `BLOAD"A",E`, 28: `BLOAD"A",F`, 29: `BLOAD"X",R,256:V=PEEK(&HD100)`, 30: `BLOAD"R",R,16:V=PEEK(&HD100)`
- 31: `BLOAD"R",R:V=PEEK(&HD100)`, 32: `BLOAD"R",R:BLOAD"R",R:V=PEEK(&HD100)`, 33: `BLOAD"X",R:V=PEEK(&HD100)`, 34: `BLOAD"R", R :V=PEEK(&HD100)`, 35: `FORI=1TO3:BLOAD"R",R:NEXT:V=PEEK(&HD100)`, 36: `BLOAD"R",r:V=PEEK(&HD100)`, 37: `BLOAD"R",R,0:V=PEEK(&HD100)`
- 38: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"V",S:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`, 39: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"V",S,2:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`, 40: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"W",S:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`, 41: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"V",S,&H4000:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`, 42: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"A",S:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`, 43: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"V",S,-2:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`, 44: `V=1:FORI=0TO7:VPOKE&H1000+I,46:NEXT:BLOAD"L",S,&H4000:FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT`
- 45: `BLOAD"T"`, 46: `BLOAD"Z"`, 47: `BLOAD"P"`, 48: `BLOAD"T",R`, 49: `BLOAD"T",S`
- 50: `BLOAD"NO"`, 51: `BLOAD""`, 52: `BLOAD"A*"`, 53: `BLOAD"Q:A"`, 54: `BLOAD"XY:A"`, 55: `BLOAD"CRT:"`, 56: `BLOAD"LPT:"`, 57: `BLOAD"GRP:"`, 58: `BLOAD5`, 59: `BLOADQ`, 60: `BLOAD"A"+""`, 61: `BLOAD("A")`, 62: `BLOAD1/0`
- 63: `BLOAD"NO",65535`, 64: `BLOAD"NO",65536`, 65: `BLOAD"NO",-32768`, 66: `BLOAD"NO",-32769`, 67: `BLOAD"NO",70000`, 68: `BLOAD"NO","A"`, 69: `BLOAD"NO",V$`, 70: `BLOAD"NO",1/0`, 71: `BLOAD"NO",1E9`
- 72: `BLOAD`, 73: `BLOAD"A",`, 74: `BLOAD"A",,`, 75: `BLOAD"A",,R`, 76: `BLOAD"R",R,`, 77: `BLOAD"R",R,S`, 78: `BLOAD"A",256,R`, 79: `BLOAD"A",256,S`, 80: `BLOAD"A",256,1`, 81: `BLOAD"A";R`, 82: `BLOAD"A"R`, 83: `BLOAD"A"256`, 84: `BLOAD"R",RR`, 85: `BLOAD"A",R+1`, 86: `BLOAD"A",S+1`, 87: `BLOAD"R",RX`, 88: `BLOAD"A",256X`, 89: `BLOAD"A"X`, 90: `BLOAD"A",R%`, 91: `BLOAD"A",(R)`, 92: `BLOAD"A",S1`, 93: `BLOAD#1,"A"`, 94: `BLOAD"R",R:V=PEEK(&HD100)X`
- 95: `BLOAD"NO","A"`, 96: `BLOAD"NO",R,1/0`, 97: `BLOAD"NO",X Y`, 98: `BLOAD"",1/0`, 99: `BLOAD"Q:A",1/0`, 100: `BLOAD"T",1/0`, 101: `BLOAD"A",1/0`, 102: `BLOAD"A",256,1/0`, 103: `BLOAD"R",R,1/0`
