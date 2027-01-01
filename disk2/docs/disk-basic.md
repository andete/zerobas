<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Disk BASIC 2

Files are handles and names are paths: everything goes through the kernel's own calls at `$F37D`. The code is in bank 2 of the ROM ([basic.asm](../basic.asm)) and is entered by
[BASIC's hooks](../hooks.inc), from a few bytes in page 3. All answers below are kernel 2.20's: [dos2k_basic_220.out](../../evidence/dos2k_basic_220.out), made with
[dos2basic.py](../../probes/dos2/dos2basic.py) from [typed sessions](../../probes/dos2/dos2basic.ses).

## The start, and the way to MSX-DOS and back

```mermaid
flowchart TD
    A["the machine starts"] --> B{"a system on A:?"}
    B -- yes --> D["MSX-DOS 2"]
    B -- no --> C{"AUTOEXEC.BAS on A:?"}
    C -- yes --> R["Disk BASIC runs it"]
    C -- no --> O["Disk BASIC, Ok"]
    D -- "BASIC" --> O
    D -- "BASIC name" --> P["Disk BASIC runs that program"]
    O -- "CALL SYSTEM" --> E{"a system on A:?"}
    E -- yes --> D2["MSX-DOS 2, with REBOOT.BAT"]
    E -- no --> O
```

- AUTOEXEC.BAS runs at the machine's start only, not after the `BASIC` command.
- `CALL SYSTEM("command")` runs that command instead of REBOOT.BAT. Of more than 127 characters MSXDOS2.SYS says that the line is too long.
- A text screen stays as it is with `CALL SYSTEM`; a graphic one becomes text.
- Both ways the memory is given up: the program and the variables are gone. The current directories, the environment and VERIFY stay.
- `$F340` is 0 before MSXDOS2.SYS starts for the first time, F3h afterwards.

## Statements

| | |
|---|---|
| `FILES`, `LFILES` `["path"][,L]` | the directory's path first, then the names; with `,L` one name per line, with attributes and size. A directory's name alone shows what is in it |
| `KILL`, `NAME`, `COPY` | paths. COPY of one file without `TO` copies it to the current directory |
| `CALL CHDIR("path")`, `MKDIR`, `RMDIR` | |
| `CALL CHDRV("B:")` | the current drive |
| `CALL RAMDISK(kilobytes[,variable])` | makes drive H:. The size counts in segments of 16 KB: [what happens to other numbers](versions.md#the-size-of-the-ram-disk). `CALL RAMDISK(,A)` only gives the size there is |
| `CALL FORMAT` | asks for the drive and the format. Other keys than those offered do nothing; Ctrl-C ends it with `Aborted` |
| `DSKF(n)`, `DSKI$`, `DSKO$` | n = 0 is the current drive for DSKF, and A: for the other two. The sector is at the address in `$F351` |
| `SAVE`, `LOAD`, `RUN`, `MERGE`, `BSAVE`, `BLOAD`, `OPEN` | paths |

A path in these statements and in `CALL MKDIR`, `CHDIR` and `RMDIR` has at most one colon, behind one letter. Anything else before a colon is refused before the disk is looked at:
`Bad drive name` for a device BASIC knows (`CAS:`, `LPT:`), otherwise `Bad file name` ([diskdevname_probe.out](../../evidence/diskdevname_probe.out)). A colon alone is no name either ([colonname.bas](../../probes/basic/answers/colonname.bas)).

A file name is read as 8 and 3 places ([turbo R](../../evidence/dos2names_probe.out), [kernel 2.20](../../evidence/dos2names_220.out)):

- `HELLO BAS` and `HELLO .BAS` are `HELLO.BAS`: blanks behind a short name end it, as a point does. Without a point, what is longer than 8 goes on in the extension.
- Behind a full extension the kernels differ, and zerobas does as the machine's own one:

  | | turbo R | kernel 2.20 (no turbo R) |
  |---|---|---|
  | `HELLO.BAS FOO` | `HELLO.BAS` | `Bad file name` |
  | `HELLO.BASIC` | `Bad file name` | `HELLO.BAS` |

- A blank inside a short extension is `Bad file name`: `HELLO.B FOO`.
- On a Japanese machine a kanji is one character of two places, as on kernel 2.31. Its second byte can be the one of `\`, as in `表.TXT`: that is no directory. When only one
  place is left, the first byte is left out and the second one counts by itself. With a blank, a point or a `:` as the second
  byte, which no kanji has, zerobas can answer `Bad file name` where the original does not, or the other way round.
- With a directory the name goes to the kernel as it is, and a blank in it is `Bad file name`. The kernel cuts long parts off: `D\HELLO.BASIC` is `HELLO.BAS` in `D`.

### Which error comes first

With more than one thing wrong the order is as below, the same on both kernels ([dos2nameerr_probe.out](../../evidence/dos2nameerr_probe.out)):

1. The name as text: `A..B`, `A.DAT.` and `A+B` are `Bad file name`, also with a drive or a directory in front that is not there.
2. The drive: `H:A` is `Bad drive name` without a RAM disk.
3. A name of only an extension, `.DAT`, is `Bad file name`.
4. The directory: `NOD\A` is `Directory not found`.
5. The file itself.

A name with `*` or `?` in `OPEN`, `SAVE`, `LOAD`, `MERGE`, `BSAVE` and `BLOAD` is `Bad file name`. When the first file it fits is open in BASIC, it is `File already open`.

`CALL RMDIR` with `*` or `?` passes files by. It is `Directory not found` when it fits files only, and `File not found` when it fits nothing.

When something wrong stands behind a statement that is complete, BASIC gives `Syntax error`, and the statement may have done its work by then:

| | |
|---|---|
| `KILL`, `COPY`, `FILES`, `GET #1`, `PUT #1` | nothing was done |
| `NAME`, `GET #1,n`, `PUT #1,n`, `FILES` with `,L` | it was done |

A change to a file that still waits in memory is written out before the disk's own error is reported. When that writing fails, its error comes instead. So with a file open
for output on a write-protected B:, `KILL "A:NONE"` is `Disk write protected` and not `File not found`. Errors that BASIC finds by itself, such as `File not OPEN` or
`Bad drive name`, do not write anything ([dos2k_errflush.out](../../evidence/dos2k_errflush.out)).

COPY reads as much as fits in free memory before it makes the new file. So with two diskettes in one drive there are few prompts.

`R` and `S` are options in one place only. In `BLOAD` they stand straight behind the name, in `BSAVE` an `S` can take the place of the third address. Everywhere else they
are variables, so `BSAVE "A.BIN",R,S` saves from R to S ([bsaveletters.bas](../../probes/basic/answers/bsaveletters.bas), [bloadletters.msx2.bas](../../probes/basic/answers/bloadletters.msx2.bas)).

The record number of `GET` and `PUT` may have a fraction. The part of it below a multiple of 65536 is made a whole number as an address is: 1.9 is 1, 40000.1 is 40001 and 65535.1 is 0
([record_round.bas](../../probes/basic/answers/record_round.bas)). A record behind 4 GB gives `Input past end` in GET and `Disk full` in PUT.

BLOAD of a file that ends inside its 7-byte header gives `Input past end`, and so does one with a header and nothing behind it. When some of the bytes are missing, those that are
there are loaded and there is no error. Into video memory (`,S`) a header with nothing behind it is no error either.

SAVE turns the line addresses that RUN has put behind GOTO back into line numbers, in the program in memory. BSAVE of the program's own memory does not.

## Errors

The numbers 60 to 75 are Disk BASIC's; `H.ERRP` prints their texts ([baserr.asm](../baserr.asm)). 72 to 75 are new: File write protected, Directory already exists, Directory
not found, RAM disk already exists. `CALL FORMAT` prints MSX-DOS's own text instead, and is not an error for BASIC.

## A program's own calls

A machine language routine that BASIC starts with `USR` can call `$F37D`. Some calls don't come back to it, but end the BASIC program:

| The call | What BASIC does |
|---|---|
| any, and the disk gives an error, as with no disk in the drive | the disk's error: `Disk offline`, `Disk write protected`, `Disk I/O error`. `ON ERROR` gets it |
| `00h`, and `62h` with B = 0, `9Eh` or `9Fh` | the prompt. Variables and open files stay |
| `62h` with another code in B | the error that belongs to the code, as `Bad file name` for `DAh`. Codes without one give an error of the same number |

A program that wants to go on has two ways, both described in the MSX-DOS 2 specification:

- its own disk error routine, at `$F323`. When that answers "ignore", the call comes back. When it answers "abort", the program ends all the same.
- its own abort routine, at `$F325`. When that returns, the call comes back with the code in A: `9Dh` for a disk error, with the disk's own code in B.

`$F323` and `$F325` hold the address of a word, and that word holds the address of the routine. In 40 sessions kernels 2.20 and 2.31 do the same
([dos2basend_probe.out](../../evidence/dos2basend_probe.out)).

## Cells

| Address | Content |
|---|---|
| `$F349` | the lowest address the kernel uses in page 3. A program that wants to keep memory lowers it and calls `$4022`: BASIC then stays below it |
| `$F34F` | 512, the bytes of a sector |
| `$F351` | the address of the sector buffer. File names go there too |
| `$F353` | the end of the first transfer address's 512 bytes |

Below `$F351`'s buffer Disk BASIC keeps 13 bytes of its own ([equates.inc](../equates.inc), `CV_`). MSX-DOS overwrites them, and Disk BASIC's start writes them again.

## BASIC 1 and the later ones

One hook gets other registers from MS-BASIC 1 than from 2.0 and later. Ours handles both:

| Hook | MS-BASIC 1, zerobas | MS-BASIC 2.0 to 4.0 |
|---|---|---|
| `H.DGET` ($FE80) | C: `91h` GET, `06h` PUT | C tells nothing. The high byte of the third word on the stack does: `00h` GET, `80h` PUT |

## What differs from 2.20

- On a machine with a driver of another make, FORMAT's menu and some error numbers are the driver's.
- `CALL KANJI` is not in this ROM. zerobas has a ROM of its own for it.
- On a disk whose boot sector cannot be read, 2.20 answers `DSKI$` and `DSKO$` with `Disk I/O error` for every sector. Ours reads and writes the other sectors, which helps to save such a disk. On the turbo R ours gives the error too, as 2.31 does.
- With records of 63 bytes or more and a record number above 16777216, 2.20 gives error 60 or 5. Ours gives `Input past end` or `Disk full`, as both do for shorter records.
- 2.20 takes the first bytes of two-byte characters in a name from the table at `$F30F`, also when a program fills it on a machine that is not Japanese. Ours looks at the
  machine's country only.
- In a file's block (`VARPTR(#n)`) the last character read (+3) and the place in the buffer (+6) can differ after OPEN for INPUT and APPEND: 2.20 puts the end of a file against
  the end of the buffer. `SAVE` uses the buffer of file 0 on ours and leaves it alone on 2.20, and so do `BLOAD` and `BSAVE` with `,S` when there are fewer than 768 bytes free.
- When `BSAVE` cannot write the file's first sector, what stays behind differs: the length of the old file in the directory, or whether a file of 8 bytes has a cluster.
