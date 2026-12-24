<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `OPEN` — open a file or device on a numbered channel

> **Status (2026-11-01):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. `OPEN "GRP:"`, text on
> the graphics screen, works since 2026-10-12. Recorded differences, all in
> the channel table: `VARPTR(#0)`, where the blocks sit, and the position
> byte of an input channel (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`OPEN "file" FOR mode AS #n` connects channel `n` to a disk file or a device,
so that `PRINT #n`, `INPUT #n`, `LINE INPUT #n` and the other channel
statements can write or read it; [`CLOSE`](CLOSE.md) ends it. `MAXFILES` sets
how many channels exist. Disk files follow the National CF-3300; the
cassette and the screen and printer devices follow the Philips VG-8020 too.
zerobas writes the same bytes, reads them back the same way and raises the
same errors in every case we have measured, with the exceptions listed under
*Differences*.

## Syntax

```
OPEN <file name> [FOR INPUT|OUTPUT|APPEND] AS [#]<n> [LEN=<record length>]
MAXFILES=<count>
```

The file name is a string expression; `OPEN A$ AS #1` works. The `#` before
the channel number may be left out.

## Details

### Modes

- **`FOR OUTPUT`** creates the file, or empties an existing one.
- **`FOR INPUT`** reads an existing file from its start.
- **`FOR APPEND`** writes after what is already there; the file must exist.
  One exception, on the CF-3300 and so here: when the file does **not** end
  in an end-of-file mark (Ctrl-Z) and its size is an exact multiple of 256,
  the new text goes **over the last 256 bytes, from their start**, instead
  of after them, and the file keeps its size. A 256-byte file of that kind
  with `"X"` appended starts with `X`, CR, LF and the end-of-file mark. Files
  that Disk BASIC wrote always end in Ctrl-Z, so they append correctly;
  the loss only reaches files written by other programs.
- **No `FOR` at all is random access**, for [`FIELD`](FIELD.md), `GET` and
  `PUT`; `LEN=` (1 to 256) is the record length.

### Channels and `MAXFILES`

- **Channel numbers run from 1 to `MAXFILES`**, which is 1 after start-up.
  `MAXFILES=n` takes 0 to 15.
- **`MAXFILES` reserves the room at once**: each channel costs 267 bytes of
  `FRE(0)` on both machines, whether it is opened or not.
- **Assigning `MAXFILES` closes every file and clears the variables**, even
  when the value does not change. So does an accepted [`CLEAR`](CLEAR.md).
- **A channel already in use** is `File already open` (54); so is the same
  file opened on a second channel, in any mode.

### Devices

- **`"CRT:"`** (the screen) and **`"LPT:"`** (the printer) take output.
- **`"CAS:name"`** is the cassette. `FOR INPUT` searches the tape for that
  name, exactly matching upper and lower case, printing `Skip :` and `Found:`
  rows; a bare `"CAS:"` takes the next ASCII file. `FOR OUTPUT` writes the
  name into the tape header. `FOR APPEND` and random access are
  `Bad file name` (56) on both machines.
- **`"NAME:"`** can also be a cartridge's own device
  ([details](../concepts/files-and-devices.md#devices)).
- **What a disk file name may hold.** At most 8 characters, a dot and 3 more; what does not fit in the name goes
  into the extension (`"TOOLONGNAME.TXT"` is `TOOLONGN.AME`) and the rest is dropped. A blank may only end a part:
  `"A .TXT"` is A.TXT, `"A B"` is `Bad file name`. So are control characters, `+ , / : ; = [ ] \`, and a second
  dot, except right after the first (`"A..B"` is A.B). The same rules hold for `SAVE`, `LOAD`, `KILL`, `NAME`,
  `COPY` and `FILES`. Rows: [`basic_probe_idioms.py`](../../probes/basic/basic_probe_idioms.py).
- **On a diskless machine** a name with no device is the cassette, and a
  drive name (`"A:X"`) is 56.
- **`"GRP:"`** is the graphics screen, for output (D-OPENGRP, 2026-10-12).
  `PRINT #` draws each character's font glyph at the graphic cursor -- where
  the last `PSET`, `LINE`, `DRAW` or `PRINT #` left it -- in the foreground
  colour, setting each lit dot exactly as `PSET` would and leaving the
  others alone, then moves the cursor 8 dots right. In `SCREEN 3` each dot
  is a 4x4 block and the cursor moves 32. Reaching x 256 starts a new line
  8 dots down (32 in `SCREEN 3`); reaching y 192 goes back to the top. A
  carriage return starts a new line; every other code below 32, line feed
  included, is ignored; `CHR$(1)` followed by a code from 64 to 95 draws
  graphic character 0 to 31 (`CHR$(1);"A"` is the smiley). A comma in
  `PRINT #` always pads 14 spaces, and `TAB(n)` always pads n. More than one `GRP:` channel may be open.

### Writing and reading

- **`PRINT #n`** writes the characters [`PRINT`](PRINT.md) would put on the
  screen, each line ended by a carriage return and a line feed; `PRINT #n
  USING` works too. [`CLOSE`](CLOSE.md) adds an end-of-file byte, Ctrl-Z
  (`CHR$(26)`), which `LOF` counts: `PRINT #1,"AB"` makes a 5-byte file.
- **`LINE INPUT #n,A$`** reads a whole line. **`INPUT #n,A,B$`** reads items:
  a number ends at a blank or a comma; a string item loses its leading
  blanks and ends at a comma or the end of the line; a quoted string keeps
  everything between the quotes, commas included. Both statements swallow
  the line feed after the carriage return.
- **Ctrl-Z ends the file** even when more bytes follow it: [`EOF`](EOF.md) is
  true as soon as the Ctrl-Z is next, and the textbook
  `IF EOF(1) ... LINE INPUT #1` loop reads exactly the lines that were
  written. A read at the end is
  `Input past end` (55), and the variable keeps its old value.
- **Wrong direction**: `PRINT #` to a channel open for input, or `INPUT #` from
  one open for output or append, is `Bad file number` (52); either on a
  random channel is `Bad file mode` (61). A channel that is not open is
  `File not OPEN` (59).

### The channel header, through `VARPTR(#n)`

[`VARPTR(#n)`](VARPTR.md) gives the address of channel `n`'s file control
block: a 9-byte header, then the 256-byte record buffer. After `OPEN`,
`PEEK` reads the mode at +0 (1 input, 2 output or append, 4 random) and the
device at +4 (0 for a disk file named without a drive, 1 for `A:`, &HFC
`GRP:`, &HFD `CRT:`, &HFE `LPT:`, &HFF `CAS:`); +6 is the write position of a disk output
or append channel.

### Errors

| situation | error |
|---|---|
| the file does not exist (`FOR INPUT`, `FOR APPEND`) | 53 `File not found` |
| no `AS` part (`OPEN "A" FOR INPUT`), or `LEN` without `=` | 2 `Syntax error` |
| anything after the statement (`... AS 1,2`) | 2 `Syntax error`, before the disk is touched |
| channel 0, or past `MAXFILES` | 52 `Bad file number` |
| a channel number below 0 or above 255, `LEN=0`, `LEN=257` | 5 `Illegal function call` |
| a number as the name, a string as the channel or length | 13 `Type mismatch` |
| the channel is in use, or the file is open on another channel | 54 `File already open` |
| an empty name, a wildcard (`"A*.TXT"`), `CAS:` with APPEND or random | 56 `Bad file name` |
| `CRT:`, `LPT:` or `GRP:` with INPUT or APPEND, found after the whole statement is read | 56 `Bad file name` |
| `PRINT #` to `GRP:` in `SCREEN 0` or `1` (the `OPEN` itself is accepted) | 5 `Illegal function call` |
| a drive that does not exist (`"Q:X.TXT"`) | 62 `Bad drive name` |
| `MAXFILES=16`, `MAXFILES=-1` | 5 `Illegal function call` |
| `MAXFILES=65536` | 6 `Overflow` |
| `MAXFILES=15` with too little memory left | 7 `Out of memory` |

## Example

```
10 ON ERROR GOTO 110
20 OPEN "T.TXT" FOR OUTPUT AS #1
30 PRINT #1,"ONE":PRINT #1,2;3
40 CLOSE #1
50 OPEN "T.TXT" FOR INPUT AS #1
60 LINE INPUT #1,A$:INPUT #1,B,C
70 PRINT A$;B+C;EOF(1);PEEK(VARPTR(#1))
80 OPEN "HI.TXT" FOR INPUT AS #2
90 CLOSE:OPEN "NO.TXT" FOR INPUT AS #1
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
ONE 5 -1  1
Error 52
Error 53
```

Line 80 fails because `MAXFILES` is still 1.

Run on the CF-3300 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_open.out`](../../evidence/kwdoc_open.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

- **`OPEN ":"` without a disk** is the cassette on the VG-8020 and error 56 here.
- **`VARPTR(#0)`** — channel 0, the one `LOAD` and `SAVE` use — is an address
  on both references and `File not OPEN` (59) here, because zerobas reserves
  no block for it. Joost ruled on 2026-10-09: *"build it"*; it will cost
  every program 267 bytes of `FRE(0)`, as it does on the references.
- **Where the blocks sit.** On the references `VARPTR(#1)` moves by 265 for
  each step of `MAXFILES`; here by 267, because the two pointer bytes a
  channel costs sit above the blocks instead of below them.
- **The position byte of an input channel.** On the CF-3300, header +6 of a
  disk input channel counts the bytes read (modulo 256), and an `EOF` call
  moves it on by one; here it stays 0.
- **Related, `INPUT #`** (fixed 2026-11-05, D-INPQUOTE2): text after a closing
  quote, and a quote that is never closed, are now read as on the CF-3300 from
  a disk file -- after `"AB"CD`, `CD` goes to the next read (see
  [`INPUT`](INPUT.md)).

- **`GRP:` draws zerobas's font, not the VG-8020's** -- the same
  difference as on the text screen, since both use the font of the
  machine's BIOS (C-BIOS here). Where each dot goes and how it is coloured
  match. `TAB(` and `SPC(` in a `PRINT #` to `GRP:` agree too (measured
  2026-11-05, [`grptab_run.out`](../../evidence/grptab_run.out)).

**RAM usage** is not yet proven.

## What we found, and how

- **A name that is no name was accepted** (fixed 2026-12-24). BASIC looks at
  the file name before the disk ROM or the device does: a second point inside
  the eleven places (`"CAS:A.B.C"`), a control character, or a point in front
  is `Bad file name` (56), and so is an empty name or one that starts with a
  blank or `*` when no device is named. zerobas left that to the disk ROM, so
  without a disk, and for `CAS:`, `CRT:`, `LPT:` and `GRP:`, any name passed.
  The same check now serves `SAVE`, `LOAD`, `RUN`, `MERGE`, `BLOAD` and `BSAVE`
  ([measured](../../evidence/before_error_files.out)).
- **A failing `CLOSE`, a full record that cannot be written, and `APPEND`
  onto a whole number of records** (2026-11-28, D-COPYSLOW). On the CF-3300
  a `CLOSE` that fails leaves the channel open in random mode, so the next
  `CLOSE` only writes the directory entry: on a full disk it then succeeds,
  on a write-protected one it fails again. A `PRINT #` that fills a record on
  a full disk drops that record, and the next `PRINT #` goes on. `APPEND`
  onto a file whose size is a multiple of 256 overwrites the last 256 bytes
  from their start. Measured by watching which RAM addresses each machine
  writes and reading the channel's header, then the files left on disk;
  zerobas now does all three the same way.

- **`TAB` on a `GRP:` channel padded from the text cursor's column** (fixed
  2026-11-01, D-LPRTAB). With the text cursor at column 11, `PRINT #1,"A";TAB(5);"B"`
  padded nothing on zerobas and 5 spaces on the VG-8020, which counts `TAB`
  from column 0 here exactly as it counts the `,` zones. Found while fixing
  `TAB` in [`LPRINT`](LPRINT.md); `TAB` and `,` now share one routine.
- **A cartridge's own device was never asked** (fixed 2026-12-24, D-CARTSCAN):
  `OPEN "NAME:"` was `Bad file name` whatever cartridge was in the machine.
- **Without a disk, `OPEN "NUL:"` went to the cassette** (fixed 2026-10-29,
  D-NODEV). The VG-8020 with no disk answers `Bad file name` for any name with a
  `:` in it that is not a device it knows (`"NUL:"`, `"AB:"`, `":X"`,
  `"FOO:BAR"`); zerobas only caught a drive letter (`"A:X"`), so the others were
  taken as tape file names — `FOR OUTPUT` opened the cassette, and `FOR INPUT`
  waited about 4.5 seconds for a tape before reporting a device error. Found by
  an error-handling program written for the project's program ladder
  ([`nodev_measure.out`](../../evidence/nodev_measure.out)).
- **An open file was matched in any case** (fixed 2026-10-28; Joost ruled on
  2026-10-27 for an exact match that costs no more memory than the reference).
  The CF-3300 checks whether a file is open by the name as it was typed, upper
  and lower case distinct, while its disk treats both spellings as one file:
  with `TS.DAT` open, `OPEN "ts.dat"` on a second channel opens there and was
  `File already open` here. zerobas now keeps the typed name in each
  channel's block and compares it the same way, so one file can be opened
  twice under two spellings, as on the reference. The disk itself is upper case on both machines
  ([`fcbcase2_run.out`](../../evidence/fcbcase2_run.out),
  [`fcbcase_run.out`](../../evidence/fcbcase_run.out)).
- **A dot in a tape name** (fixed 2026-10-17, D-CASDOT): `OPEN "CAS:X.T"`
  looks for `X`, as on the VG-8020, and `"CAS:.T"` is `Bad file name` on
  both (`casbin-acceptance` row `odot`). What `FOR OUTPUT` writes for a
  dotted name is not measured yet.
- **`OPEN "CRT:" FOR INPUT` was `Syntax error`, and a second `GRP:` channel was refused** (fixed 2026-12-23). The
  VG-8020 answers `Bad file name` to the first and allows the second.
- **`OPEN "GRP:"` did not exist** (fixed 2026-10-12, D-OPENGRP, Joost's
  report): the name was taken for a disk file. Six rounds of measurement on
  the VG-8020 pinned the rule above; the one that decided how to build it
  drew a character both ways -- `PRINT #` and `PSET` dot by dot -- over
  clashing colour cells and read every dot back: identical. So zerobas
  draws each lit dot with its own `PSET`, and the colour rule is `PSET`'s
  by construction ([`opengrp4_probe.out`](../../evidence/opengrp4_probe.out)).
  The code lives in a second sub-ROM, made for it ([ROM layout](../concepts/rom-layout.md)).
  Building the gate turned up an unrelated fault: `INSTR` finds nothing in a
  string of 128 characters or more (D-INSTR128, [`INSTR`](INSTR.md)).
- **A tape `OPEN` broken while it read the file's first block said `load error`**
  (fixed 2026-10-11, D-CASPRIME) and the program ran on; the VG-8020 raises
  `Device I/O error` (19) in the line
  ([`casprime_after.out`](../../evidence/casprime_after.out)).
- **`PRINT #` to a tape channel could not be broken with Ctrl-STOP** (fixed
  2026-10-11, D-CASWBRK). The VG-8020 raises `Device I/O error` (19) in the
  line when the key lands in a block's data; zerobas wrote every block. See
  [`CSAVE`](CSAVE.md) for the measurement.
- **`INPUT #` / `LINE INPUT #` from a disk that had gone said `Input past end`**
  (fixed 2026-10-11, D-LINEJECT). With the disk taken out partway through a
  file, the CF-3300 raises `Disk offline` (70) in the reading line; zerobas took
  the failed read for the end of the file and raised 55. A `GET` did worse and
  answered a blank record (D-GETEJECT, [`GET`](GET.md)). Both now raise 70;
  `make geteject-acceptance` takes every disk command through a missing disk
  ([readings](../../evidence/ejectsweep_run.out)).

- **A program could not use two disk files at once.** A second disk `OPEN`
  raised a spurious `Syntax error` (fixed 2026-09-02, D-OPEN2FIX), and
  switching between two channels inside a `FOR` loop or a `GOSUB` wrote a
  channel's buffer over the loop's own record (fixed 2026-09-29,
  D-CHANSWITCH).
- **Reading a text file to its end read one line too many** (fixed
  2026-09-28, D-SEQEOF): the Ctrl-Z end marker came back as data, so the
  textbook `EOF` loop got an extra `CHR$(26)` line and no read ever said
  `Input past end` ([`ipe_after_run.out`](../../evidence/ipe_after_run.out)).
- **`INPUT #` could not read a number at all** (fixed 2026-09-29, D-INPNUM):
  every numeric target was `Type mismatch`. A string field kept its leading
  blanks (D-INPSTR, the same day).
- **The same file could be opened on two channels** (fixed 2026-09-29,
  D-OPENSAME; the case-spelling row was fixed 2026-10-28, above).
- **`MAXFILES` charged 306 bytes a channel against the references' 267**
  (fixed 2026-09-30, D-FCBSHAPE): a channel is now the reference's 9-byte
  header plus 256-byte record, and `VARPTR(#n)`, a `Syntax error` until then,
  answers its address (D-VARPTRCH, the same day). Since
  2026-10-08 (D-FCBHDR) `OPEN` also fills the header's mode, device and
  position bytes, which read 255 here before
  ([`fcbhdr_after.out`](../../evidence/fcbhdr_after.out)).
- **Reading or writing in the wrong direction raised nothing a handler could
  see** (fixed 2026-10-06, D-CHDIR); the CF-3300 raises 52, or 61 on a random
  channel. On cassette, `PRINT #` to an input channel followed on 2026-10-08
  (D-CASPRDIR).
- **`OPEN "CAS:name" FOR INPUT` ignored the name** and opened whatever file
  came next on the tape (fixed 2026-08-07, D-CASOPEN):
  [casopen-msx1-characterization.md](../casopen-msx1-characterization.md).

## Where it lives

- `fs_open` in [sub/filestmt.asm](../../sub/filestmt.asm), in the
  sub-ROM's page 0 since 2026-11-04 (the second sub-ROM's from 2026-10-21; main's `ex_open` hands it over): the name,
  the device, the mode, the `AS` clause (`fo_parse_as_chan`) and the header
  (`fo_hdr_tail`, which calls `t_fch_hdr` in
  [sub/fatprim.asm](../../sub/fatprim.asm)). `MAXFILES` (`fs_maxfiles`) is in
  the same file. It calls back into main for what other verbs share:
  `fname_expr`, `dev_cmp`, `oo_parse_reclen` (`LEN=`), the channel checks
  (`fch_check`, `fch_check_nz`) in [basic/files.asm](../../basic/files.asm),
  where `INPUT #` (`inp_readvar`) also is.
- `PRINT #` is `ex_print` in [basic/print.asm](../../basic/print.asm).
- `GRP:`: the `OPEN` arm is `fo_dev_grp` in
  [sub/filestmt.asm](../../sub/filestmt.asm), `pchar`'s sink is in
  [basic/grpdev.asm](../../basic/grpdev.asm); the drawing is `grpprt_tenant` in
  [sub/grpprt.asm](../../sub/grpprt.asm), in the sub-ROM's page 1 (the second
  sub-ROM's until 2026-11-03).
- A disk file open for input (`hk_finp`) and reading it — the Ctrl-Z end, the
  line feed, a numeric item (`hk_chin`) — are the disk ROM's, in
  [disk/fat.asm](../../disk/fat.asm), since S10.C (2026-10-15).
- A disk file open for output, and the "is this file already open" check
  (`hkk_open_check`), are the disk ROM's: [disk/kernel.asm](../../disk/kernel.asm).
- The block layout: [spec-fcbshape.md](../spec-fcbshape.md); the channel
  number rule: [spec-basic-badfnum-channel-class.md](../spec-basic-badfnum-channel-class.md).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM

## Tests that cover it

- `make nodev-acceptance` — a device-like name is `Bad file name` with no disk
  (D-NODEV).
- `make kwsweep` — each of the four modes, a second channel with
  `MAXFILES=2`, `MAXFILES` clearing the variables, numeric and string
  `INPUT #`, the end-of-file rules, and every error row of `OPEN`.
- `make opengrp-acceptance` — `GRP:` against the VG-8020 on both machines:
  the cursor walk, the edges, every code from 0 to 255, the `CHR$(1)`
  header, `SCREEN 3`, the comma zone, the channel's errors and header, and
  the dot-by-dot `PSET` comparison.
- `make closefail-acceptance` — a `CLOSE` that fails on a write-protected
  and on a full disk, then a second `CLOSE`; a full record on a full disk;
  `APPEND` onto a file of exactly 256 bytes -- each against the CF-3300.
- `make dout-acceptance` — output files: lengths across records, two output
  channels in turn, output beside append and input, directions.
- `make badfnum-acceptance` and `make nohash-acceptance` — channel numbers,
  with and without `#`.
- `make chancost-characterize` — what `MAXFILES` costs and clears.
- `make fcbhdr-acceptance` — the header bytes, on both references.
- `make clearclose-acceptance` — `CLEAR` closing open files.
- `make castail-acceptance`, `make casprdir-acceptance`,
  `make nodiskopen-acceptance` — the cassette and the diskless machine.
- `make caswbrk-acceptance` — `PRINT #` to tape broken with Ctrl-STOP.
- `make kwram` — the RAM-usage comparison.
