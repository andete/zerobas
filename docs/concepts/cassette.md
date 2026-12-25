<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="needs a cassette" -->

# The cassette — files on tape, and how BASIC finds them

> **Status (2026-12-25):** every measured tape behaviour agrees with the
> VG-8020, and with the CF-3300 where a row was run there too: the recorded
> bytes, the search and its messages, the type filter, Ctrl-STOP while
> reading and while writing, and since 2026-10-14 a machine-code loader that
> calls `TAPION` again before the previous file's data has ended. Open: a
> damaged ASCII program still prints `load error` instead of raising a code
> (part of D-LOADERRRET, TIER 3; the references' answer there is not
> measured), and a `TAPION` started deep inside a long data block. Speed is deliberately left out of these docs
> until on-par speed is established for every keyword.

## Summary

Every MSX has a cassette port, and on a diskless machine such as the Philips
VG-8020 it is the only storage. A tape holds files one after another; each
has a **type** (a tokenised BASIC program, an ASCII text file, or a binary
block of memory) and a **name** of up to six characters. Each verb writes
one type and reads one type: `CSAVE` and `CLOAD` the tokenised program,
`SAVE "CAS:"`, `LOAD "CAS:"` and `OPEN "CAS:"` the ASCII one, `BSAVE` and
`BLOAD` the binary one.

Reading is a search. The machine plays the tape, prints `Skip :` for each
file of the right type with another name and `Found:` for the one it takes,
and passes files of another type without a word. A file that is not on the
tape is not an error: the reference searches on, past the end of the tape,
until the user presses Ctrl-STOP, which is `Device I/O error` (19).

The reference is the Philips VG-8020; the National CF-3300 has the same
cassette port, and every row run on both agreed.

## How it works

### The signal

The tape carries a two-tone signal: a `0` bit is one cycle of the low tone,
a `1` bit two cycles of the high tone, and each byte is a start bit, eight
data bits low bit first, and stop bits. A file starts with a long leader of
the high tone before its header block, and each later block has a short
leader. Two rates exist, 1200 and 2400 baud; `CSAVE "X",2` records at 2400,
and the reader works out the rate from the leader by itself, so loading
needs no setting. The MSX BIOS entries are `TAPION`
(`&H00E1`, start reading and lock onto a leader), `TAPIN` (`&H00E4`, one
byte), `TAPIOF` (`&H00E7`), `TAPOON` (`&H00EA`, start writing with a leader),
`TAPOUT` (`&H00ED`), `TAPOOF` (`&H00F0`) and `STMOTR` (`&H00F3`)
([spec-cassette.md](../archive/tape/docs/spec-cassette.md)).

### The motor

The recorder's motor hangs on a relay, bit 4 of port `&HAA` (0 = running).
The tape verbs switch it on while they read or write and off afterwards;
`MOTOR ON`, `MOTOR OFF` and a bare `MOTOR` (toggle) switch it by hand, through
`STMOTR`. `INP(&HAA) AND 16` reads it back: 16 stopped, 0 running.

### The BIOS calls

Measured one by one on the VG-8020 (the pages in [docs/bios](../bios/index.md) carry the rules and
the evidence):

- [`STMOTR`](../bios/STMOTR.md): A = 0 stops the motor, an A with bit 7 set toggles it, A $01-$7F
  starts it; the rest of port C, BC, DE and HL are kept.
- [`TAPOON`](../bios/TAPOON.md) / [`TAPION`](../bios/TAPION.md): start the motor, write / find the
  leader, return with the carry clear and interrupts **off**, and select keyboard row 7 in port C.
- [`TAPOUT`](../bios/TAPOUT.md) / [`TAPIN`](../bios/TAPIN.md): one byte, the carry clear on success.
  The reader needs the calls back to back: with a few dozen instructions between two `TAPIN` calls the
  VG-8020 read each byte shifted one bit.
- [`TAPOOF`](../bios/TAPOOF.md) / [`TAPIOF`](../bios/TAPIOF.md): stop the motor, turn interrupts **on**,
  and keep every register.

zerobas's round trip gives the same bytes back; its calls differ in the registers and port C bits
they leave (D-STMOTRAF, D-STMOTRTOGGLE, D-TAPOFFREGS, D-TAPOOFBIT5, D-TAPOONDE, D-TAPOONPORT in
[TODO.md](../../TODO.md)).

### A file on tape

A **header block** is ten identical type bytes and the six-byte name, padded
with blanks; then come the **data** blocks.

| type | id byte | written by | read by | the data |
|---|---|---|---|---|
| tokenised BASIC | `&HD3` | `CSAVE` | `CLOAD`, `CLOAD?` | one block: the program as stored in memory, its end marker, then seven zero bytes |
| ASCII | `&HEA` | `SAVE "CAS:"` (with or without `,A`), `OPEN "CAS:" FOR OUTPUT` | `LOAD`, `RUN`, `MERGE "CAS:"`, `OPEN "CAS:" FOR INPUT` | 256-byte blocks, each with its own short leader: text lines ending CR LF; the first Ctrl-Z (`CHR$(26)`) ends the file |
| binary | `&HD0` | `BSAVE "CAS:"` | `BLOAD "CAS:"` | one block: start, end and run addresses (low byte first), then the bytes |

The `CSAVE` recording of `10 PRINT"[Z9]":CSAVE"ZQ"`, decoded off the tape, is
byte for byte the same on the VG-8020 and zerobas, and the CF-3300 records
the same type, name and text. A `SAVE "CAS:"` is always ASCII on an MSX1,
with or without `,A`. The 8-byte sync
pattern `1F A6 DE BA CC 13 7D 74` seen in `.cas` files belongs to that file
container; it is not on the audio tape.

### The name

- **Six characters, padded with blanks**, in the header. A bare
  `SAVE "CAS:"` or `OPEN "CAS:" FOR OUTPUT` records six blanks.
- **The compare is exact, upper and lower case distinct**: `OPEN "CAS:rt"`
  does not find `RT`, on either reference.
- **A bare name takes the next file of the right type**: `CLOAD`,
  `LOAD "CAS:"`, `BLOAD "CAS:"`, `OPEN "CAS:" FOR INPUT`.
- **A name longer than six** is cut to six, on both machines.
- **A `.` ends the name** of a `CAS:` file spec, and of a bare name on a
  diskless machine: `BLOAD "CAS:AB.C"`, `LOAD`, `RUN`, `MERGE` and `OPEN` look
  for `AB`, and `SAVE "CAS:PD.X"` / `BSAVE` write `PD`; what follows the dot is
  dropped. `CLOAD` and `CSAVE` take the name as typed: `CSAVE "PE.XY"` writes
  `PE.XY`. A name with nothing before the dot (`"CAS:.AB"`) is
  `Bad file name` (56), before the tape moves.

### The search

For each file it meets, the reader takes the header and decides:

1. **Wrong type** for this verb: skip its data silently, no row printed.
2. **Right type, wanted name** (or no name given): print `Found:name` and
   load it.
3. **Right type, other name**: print `Skip :name` and skip its data.

So on a tape holding a tokenised `X` and then an ASCII `X`, `LOAD "CAS:X"`
prints only `Found:X` and loads the second one, while `CLOAD "X"` loads the
first. Whether the name on screen carries its padding blanks cannot be told
from the screen and is not claimed. Every verb that reads prints these rows,
`OPEN "CAS:" FOR INPUT` and `MERGE` included; nothing prints while writing.

**Ctrl-STOP during the search** is `Device I/O error` (19), which an
`ON ERROR` handler can trap, for `LOAD`, `CLOAD`, `RUN`, `MERGE`, `BLOAD` and
`OPEN` alike. **Once the file is found** it is still 19: `BLOAD` and
`LINE INPUT #` raise it in their line, under `ON ERROR` too; `LOAD`, `CLOAD`
and `MERGE` have already let go of the running program at `Found:`, so the
message is printed with no line and no handler sees it.

**Ctrl-STOP during a write** is 19 too, for `CSAVE`, `BSAVE`, `SAVE` and
`PRINT #`, when it lands in the data. In the long leader that opens a file
nothing happens and the save completes, and STOP without CTRL never breaks a
write. A tape `SAVE` in a program reports the error in line 65535, because it
leaves the run before writing; the handler is still taken.

### The verbs

| verb | does | notes |
|---|---|---|
| `CSAVE "n"[,1\|2]` | writes `&HD3` | the name is required (`CSAVE` is 24); speed 3 is 5 |
| `CLOAD ["n"]`, `CLOAD?` | reads `&HD3` | replaces the program and returns to `Ok`; `CLOAD?` compares instead |
| `SAVE "CAS:n"[,A]` | writes `&HEA` | ends a running program, as a text save does |
| `LOAD "CAS:n"[,R]`, `RUN "CAS:n"` | read `&HEA` | `,R` and `RUN` run it; nothing is printed after the run |
| `MERGE "CAS:n"` | reads `&HEA` | adds the lines to the program |
| `BSAVE "CAS:n",s,e[,x]` | writes `&HD0` | no `,S` on tape: there `S` is a variable used as the run address |
| `BLOAD "CAS:n"[,R][,offset]` | reads `&HD0` | the offset moves the bytes, not the address `,R` starts |
| `OPEN "CAS:n" FOR OUTPUT` / `INPUT` | writes / reads `&HEA` | `PRINT #`, `INPUT #`, `LINE INPUT #`, `INPUT$`, `EOF` work; `APPEND` and random are 56 |

**On a diskless machine** a file name with no device is the cassette:
`LOAD "X"` reads the tape. The channel side of the cassette — directions,
`EOF`, the errors — is on [files-and-devices.md](files-and-devices.md).

## Example

On a tape holding two ASCII programs, `SK` (`10 PRINT"ZQ8"`) and then `RT`
(`10 PRINT"ZQ9"`), rewound:

```
LOAD "CAS:RT"
Skip :SK
Found:RT
LIST
10 PRINT"ZQ9"
```

`CLOAD "RT"` on the same tape would pass both files silently, because
neither is tokenised. This example needs a
cassette, so the example checker does not run it. The same rows — `Skip :SK`
then `Found:RT`, and the listing — are read on the VG-8020, the CF-3300 and
zerobas by `make castail-acceptance`
([cassearch-msx1-characterization.md](../cassearch-msx1-characterization.md)).

## Differences from the reference

Measured differences that are open:

- **`VARTAB` after `CLOAD`.** The VG-8020 leaves it one byte too high, and inside the program when that ends in a number with zero bytes
  (`10 A=0#`). The NMS 8250 has it right behind the program; zerobas does as the NMS 8250
  ([tapecells2_probe.out](../../evidence/tapecells2_probe.out)).
- **`TAPION` called deep inside a file's data.** A machine-code loader that
  reads 8 bytes of a 206-byte block and then calls `TAPION` again gets the
  next file's first header byte on the VG-8020; zerobas's `TAPION` measures
  a run of the data's long half-periods as if they were the leader and locks
  onto the data (`tapionlead-acceptance`, row `mid`, pinned). Calling it
  near the end of a block, as the reported loaders do, works on both.
- **`LOWLIM` and `WINWID` after `TAPION`** (`&HFCA4`, `&HFCA5`). On one
  measured tape the VG-8020 left 13 and 10 there; zerobas keeps its own 0/1
  threshold in `LOWLIM` (21 on the same tape) and never writes `WINWID`. A
  loader that reads them to time bits itself would see different values; none
  of the reported tapes was found doing that. No row pins it.
- **Reading on past the end of a block through `&H72D4`.** The VG-8020 goes
  on into the next block (a `&HFF`, then that block's bytes); zerobas raises
  `Device I/O error`. With no tape in the deck, the VG-8020's `&H72E9` waits
  and zerobas's raises the error at once
  ([`basicint_tape_probe.out`](../../evidence/basicint_tape_probe.out), rows
  `stop` and `notape`). Demonia reads each block after its own `&H72E9`, so it
  is not affected. Filed as D-TAPINBLK.

Not compared, or not measured:

- **An ASCII program with a line that has no number** prints `load error`
  here and does not raise a code (part of D-LOADERRRET, TIER 3).
- **Ctrl-STOP still held after it broke a write.** The VG-8020 runs the
  `ON ERROR` handler at once and breaks it if the key is still down about
  0.7 s later; zerobas waits for the key to come up, then runs the handler,
  which that key no longer breaks. A short press reads the same on both.
- **`SCREEN ,,,2`.** On the reference it copies the 2400-baud timing table
  into the work area's active cassette slots
  ([spec-cassette.md](../archive/tape/docs/spec-cassette.md), Phase 3); zerobas's
  `SCREEN` checks the argument and otherwise ignores it. No row compares the
  rate of a save that follows.
- **`LOAD "CAS:"` and a tokenised program.** Joost ruled on 2026-09-27 to keep
  zerobas loading a tokenised program this way; D-CASTYPE (2026-10-08) then
  made the search skip it as the VG-8020 does. He ruled on 2026-10-09: *"if
  we're more compliant with reference now that is fine"* (D-CASTYPERULE,
  closed).

## What we found, and how

- **The search read every byte of a file it did not want** (changed 2026-12-25), following a program's links and a binary file's addresses to
  know where the data ended. A log of the tape calls on the VG-8020 and the NMS 8250 showed one `TAPIN` behind each `TAPION` there:
  neither looks at the data. Ours does the same now, in about a tenth of the code
  ([tapeskip_probe.out](../../evidence/tapeskip_probe.out)).
- **Two half-periods of our recordings were too long** (fixed 2026-11-21,
  D-TAPELEADEREND / D-TAPESTARTBIT; found by the C-BIOS 0.32 port, which
  carries our tape routines). The work between the leader's last cycle and
  the first byte's start bit (leaving `TAPOON`, the caller, entering
  `TAPOUT`) landed in the leader's last low half: 1067 T on a `CSAVE`,
  against the VG-8020's 740-756, and on the port's recordings the VG-8020
  read the first byte after the leader wrong. The start bit's low half was
  1597 T against the data `0` bits' 1498. Both now take that work out of the
  half they lengthen, as the data bits already did: 795 T (861 after the
  second block's leader, which carries more of `CSAVE`'s own work) and
  1493-1498 T. Measured with a watchpoint on the cassette-out bit
  ([`CASTRACE_LEAD_run1.out`](../../evidence/CASTRACE_LEAD_run1.out),
  [`run3`](../../evidence/CASTRACE_LEAD_run3.out), both machines in
  [`run4`](../../evidence/CASTRACE_LEAD_run4.out)). The same trace shows
  our cycles start high where the VG-8020's start low (D-TAPEPHASE, open);
  the VG-8020 reads ours regardless.

- **A search with no file ahead gave up by itself** (fixed 2026-11-06,
  D-TAPENEXT; found by a typed session). On a tape whose only file has another
  name, the VG-8020 prints `Skip :OTHER` and then keeps searching until
  Ctrl-STOP; zerobas stopped after about five seconds of silence with
  `Device I/O error`. Its `TAPION` now waits for as long as the tape is
  silent and checks Ctrl-STOP all the while
  ([session](../../probes/sessions/S6_tapesearch.ses)).

- **Harry Fox asked for a tape name with a dot** (fixed 2026-10-17,
  D-CASDOT). Its loader loaded its first files and then skipped every later
  one to the tape's end. Line by line the two machines ran the same program,
  with the same text and no variables, and the line that failed was a single
  `BLOAD`; a witness that says only WHICH of the six name bytes agree (never
  the bytes) showed the last two differing. Our own tapes then gave the rule
  above: the VG-8020 cuts the name at the dot, zerobas kept the dot as a
  character ([`casname_run5b.out`](../../evidence/casname_run5b.out)).
  With that, and the variable chain following a moved program end
  ([BLOAD](../keywords/BLOAD.md), D-HFOXOOM), Harry Fox reaches its title
  screen as on the VG-8020.
- **A tape save wrote a corrupted name** (fixed 2026-10-17, D-TSVOVL, broken
  the day before). `SAVE "CAS:PDXY"` wrote the name `PDXYPD`: the six bytes
  the name was built in overlapped the copy of the statement's text it was
  read from, so the copy read its own output back. Names under four
  characters were not affected, which is why the save tests (two-letter
  names) missed it.
- **Demonia read its tape through two internal entries of the BASIC ROM**
  (supported 2026-10-16, D-BASICINT2). It stopped with `Syntax error in 50`:
  its loader calls `&H72E9` once per block and `&H72D4` once per byte, and on
  zerobas both addresses were in the middle of `FIELD`'s code. Measured with
  our own code and tape on the VG-8020: `&H72E9` starts a read as `TAPION`
  does, `&H72D4` returns the next byte in `A`, both keep `BC`, `DE` and `HL`,
  and Ctrl-STOP or a failed read raises 19
  ([`basicint_tape_probe.out`](../../evidence/basicint_tape_probe.out)).
  Demonia now reads the same seven blocks through them as on the VG-8020,
  then its last file through `BLOAD`; what it did next was a BIOS matter
  ([rom-layout.md](rom-layout.md), D-BIOSREGS).
- **zerobas kept its own tape buffers** (changed 2026-10-13, D-CASFCB). A
  write watch on the VG-8020 showed every tape transfer going through the
  channel's own buffer — channel 0's for `SAVE` and `LOAD`, the opened
  channel's for `OPEN`
  ([`casbuf_probe.out`](../../evidence/casbuf_probe.out)). zerobas used a
  separate 512-byte double buffer; the second half was a read-ahead that
  stopping the motor between blocks had already made unnecessary (both
  machines stop it: [`casmotor_probe.out`](../../evidence/casmotor_probe.out)).
  It now uses the channel's buffer, which frees memory for a machine
  without a disk.
- **zerobas printed no `Found:` / `Skip :` rows, and `OPEN "CAS:name"`
  ignored the name** (both fixed 2026-08-07, D-CASSEARCH and D-CASOPEN). Both
  were found by building a cassette instrument for another question
  ([castail-msx1-characterization.md](../castail-msx1-characterization.md),
  [casopen-msx1-characterization.md](../casopen-msx1-characterization.md)).
- **`SAVE "CAS:name"` wrote a tokenised tape** (fixed 2026-08-07, D-CASSAVE):
  decoding both references' recordings showed `$EA` with or without `,A`
  ([cassave-msx1-characterization.md](../cassave-msx1-characterization.md)).
- **A tape zerobas wrote hung the VG-8020** (fixed 2026-09-13, D-CASTAIL2):
  the program block lacked the seven zero bytes a real `CSAVE` writes.
  Diffing the two recordings found it in one reading
  ([`kwdrain_casbytes.out`](../../evidence/kwdrain_casbytes.out)).
- **A second program on a real tape could not be loaded** (fixed 2026-09-28,
  D-CASRELOCK). An earlier report had been withdrawn because of a test tape
  with a 16-byte pad that no machine writes.
- **The search did not filter by type, and a named `BLOAD` loaded the first
  binary file** (fixed 2026-10-08, D-CASTYPE, D-CASBIN;
  [`castype_after.out`](../../evidence/castype_after.out)). The prediction
  of a `Skip :` row for a wrong-type file missed: there is none.
- **Ctrl-STOP printed `load error` and the program ran on** (fixed
  2026-10-08, D-CASBRK); the VG-8020 raises 19.
- **Ctrl-STOP could not break a tape read once the file was found** (fixed
  2026-10-11, D-CASRBRK). Every read verb ran to the end of the data; a
  `LOAD` or `MERGE` kept the lines read so far without a word, and a `BLOAD`
  broken in its address bytes loaded the tape over the wrong memory
  ([`casrbrk_gate.out`](../../evidence/casrbrk_gate.out)).
- **Ctrl-STOP could not break a tape write either** (fixed 2026-10-11, D-CASWBRK).
  On the VG-8020 a `CSAVE`, `BSAVE`, `SAVE` or `PRINT #` to tape broken in its
  data raises `Device I/O error` (19) in the line, which `ON ERROR` traps;
  zerobas wrote on to the end. The first try at measuring it broke each save
  a second in, inside the long leader that opens a file, where the VG-8020
  does not look at the keyboard — both machines ran on, which looked like
  agreement ([`caswbrk_diag4.out`](../../evidence/caswbrk_diag4.out)).
- **openMSX's tape autorun did nothing** (fixed 2026-10-11, D-AUTORUN). With
  `autoruncassettes` on, openMSX waits for the BASIC prompt hooks H.READ and
  H.MAIN and types the load command there; zerobas called neither, so a
  tape inserted at start-up just sat in the player. The VG-8020 calls H.READ
  then H.MAIN at every prompt and H.MAIN alone after a stored line
  ([`autorun_seq_probe.out`](../../evidence/autorun_seq_probe.out)).
- **The reader lost the second block of real recordings**: restarting the
  motor between blocks makes a burst of noise that the leader lock averaged
  in. Real game-tape captures, not synthetic ones, showed it.

- **`TAPION` locked onto data** (found 2026-10-14, D-TAPLEAD). Five reported
  games share one machine-code loader that stopped with its own `Load error`.
  Logging only the published tape entry points and their carry flag on both
  machines showed the loader calling `TAPION` while the previous file was
  still playing: the VG-8020 waited for the next leader and read on, zerobas
  returned within about 27 ms and the next `TAPIN` failed. Requiring a long run
  of short half-periods after the lock got all five past the loader: three now
  reach the VG-8020's screen byte for byte, two run on to a screen that still
  differs. No title that loaded before changed. The games' own bytes were
  never read.

- **`TAPION` could still lock inside data** (fixed 2026-10-15). Called deep
  inside a run of zero bits, the lock measured the long half-periods, so every
  half-period looked short and the check above passed. Punch & Judy stopped
  there with `Device I/O error`. The check now measures whole wave cycles and
  rejects a cycle that is too long *or* too short for the measured leader; a
  first attempt that checked single half-periods refused real leaders in the
  emulator, because the threshold arithmetic eats into the half-period that
  follows it. Punch & Judy now loads past that point.

## How zerobas does it

The open C-BIOS stubs the cassette read and write entries; zerobas provides
all seven in [tape/tape.asm@b9fe47e1a](https://github.com/andete/zerobas/blob/b9fe47e1a6c2/tape/tape.asm). `tapion` waits for a real
edge, skips the motor's spin-up noise, measures 16 leader half-periods and
sets the 0/1 threshold (`LOWLIM`, `&HFCA4`) at 1.75 times the short one;
then it skips one wave cycle and requires 64 more cycles in a row, each
between 0.875 and 1.75 times the leader's -- tape data cannot pass that,
because every byte has a long start bit and short stop bits, so a `TAPION`
called while a file's data is still playing waits for the next real leader
(D-TAPLEAD, 2026-10-14 and 2026-10-15); `tapout` frames each byte with two stop bits; `stmotr` drives the relay.
`tapout` and `tapin` before each byte, and `tapion` on each attempt to lock
on, ask `BREAKX` whether Ctrl-STOP is down; if it is, they return with carry
set at once, the key still down -- as the VG-8020's entries do when called
directly (D-TAPEBIOS, 2026-11-13: `make tapebios-acceptance`; they used to
wait for the release first). BASIC does the waiting: recording a `Device I/O
error` waits for the key to come up and drops a key repeat latched meanwhile
(`set_errflg` / `brk_release`, [basic/catalias.asm](../../basic/catalias.asm)),
so an `ON ERROR` handler is not broken at its first statement.

BASIC reads and writes through four routines, `tap_in`, `tap_read`, `tap_out` and `tap_write` in [basic/field.asm](../../basic/field.asm). They keep
`BC`, `DE` and `HL` and raise `Device I/O error` themselves when the BIOS call fails or Ctrl-STOP is down (`dpl_dio`, which stops the motor).

The wanted name is in `FILNAM`, six characters, all blank for the next file of the right kind: `file_name`
([basic/filename.asm](../../basic/filename.asm)) puts it there for a name with a device, `cas_name` ([basic/tapename.asm](../../basic/tapename.asm)) for
`CLOAD` and `CSAVE`. There is one search, `cas_find` in [basic/tape.asm](../../basic/tape.asm), as the references do it
([every tape call](../../evidence/tapeskip_probe.out)): find a tone, and read ten bytes. At the first one that is not the type asked for, find the next
tone. So a file of another type costs one byte, and the data of a file that is not wanted, whose blocks have tones of their own, is passed the
same way. The name found goes to `FILNM2`.

A program (`CLOAD`) is stored until ten zeros in a row have come; its lines are then linked anew, because the saved links are the saving
machine's addresses. A binary file's entry address goes to `SAVENT`, and `RUNBNF` holds the letter `R` when `,R` was given
([cells](../../evidence/tapecells2_probe.out)). A text is opened as file 0, and the prompt takes its lines from there as if they were typed.
Text output is collected into 256-byte blocks and each block is sent in one go (`cas_wbyte`,
[basic/tapewbyte.asm](../../basic/tapewbyte.asm)), because the tape cannot wait between bytes
([spec-cas-ascii-saveload.md](../../basic/docs/spec-cas-ascii-saveload.md)).
That block is the file's own 256-byte buffer, as in MS-BASIC: file 0's for
`SAVE`, `LOAD` and `MERGE`, the opened file's for `OPEN "CAS:"`.
Byte 6 of the file's block is the position in it. `OPEN ... FOR INPUT` reads
only the header; a block is read when a byte is asked for and the position is
0 (`cas_get`, [basic/tapefile.asm](../../basic/tapefile.asm)), and the motor stops
after it, so the tape waits while the lines are crunched. A byte that was read
and given back, by `EOF` or by the end of a field, is in `CASPRV` (`&HFCB1`,
0 = none), so a zero byte given back is lost
([tapecells_probe.out](../../evidence/tapecells_probe.out)).

`INPUT #` and `LINE INPUT #` take the LF behind a CR; `LINE INPUT #` keeps an
LF without a CR in the line, and both drop a zero byte.

Two internal addresses of the reference's BASIC ROM are tape entries that
machine code calls, and zerobas has them at the same addresses: `&H72E9`
(`tap_read`) calls `TAPION` and `&H72D4` (`tap_in`) calls
`TAPIN`, each keeping `BC` / `DE` / `HL` and ending in `dpl_dio` on a failure.
They sit inside `FIELD`'s code in [basic/field.asm](../../basic/field.asm),
which is laid out around them, and `tools/pin_plan.py` checks both addresses
on every build.

## Related pages

[`CLOAD`](../keywords/CLOAD.md) · [`CSAVE`](../keywords/CSAVE.md) · [`LOAD`](../keywords/LOAD.md) · [`SAVE`](../keywords/SAVE.md) · [`MERGE`](../keywords/MERGE.md) · [`RUN`](../keywords/RUN.md) · [`BLOAD`](../keywords/BLOAD.md) · [`BSAVE`](../keywords/BSAVE.md) · [`OPEN`](../keywords/OPEN.md) · [`EOF`](../keywords/EOF.md) · [`MOTOR`](../keywords/MOTOR.md) · [`SCREEN`](../keywords/SCREEN.md)
— and the concept pages [files-and-devices.md](files-and-devices.md),
[program-text.md](program-text.md) and [errors.md](errors.md).

## Tests that cover it

Every one of these needs a tape, prepared or blank, which the gates mount in
openMSX:

- `make castail-acceptance` — the search rows, two files on one tape, the
  named and bare forms, `OPEN "CAS:"`, and what follows a tape `RUN`.
- `make cassave-acceptance` — the type byte, name and content each save
  verb records, decoded off the recording, on all three machines.
- `make autorun-acceptance` — openMSX's tape autorun with an ASCII, a binary
  and a tokenised tape.
- `make castype-acceptance`, `make casbin-acceptance` — the type filter and
  binary files, and a `.` in the name (`bdot`, `odot`, `blead`).
- `make cassave-acceptance` rows `sav-cas-dot`, `bsv-cas-dot`, `csave-dot`
  and `sav-cas-4` — the name a save writes with a dot, and with four letters.
- `make casbrk-acceptance` — Ctrl-STOP during the search, under `ON ERROR`.
- `make caswbrk-acceptance` — Ctrl-STOP during a write: in the data, in the
  leader, and held after it broke the write.
- `make casrbrk-acceptance` — Ctrl-STOP during a read, in the leader and in
  the data, for every read verb.
- `make basicint-acceptance` — among the BASIC ROM's internal entries,
  `&H72E9` and `&H72D4` read our own tape (row `tap_read`) and raise 19 on
  Ctrl-STOP (row `tap_brk`).
- `make tapionlead-acceptance` — a machine-code loader (our own routine) that
  calls `TAPION` again before the previous file's data has ended.
- `make cas-ascii-acceptance`, `make eofcas-acceptance`,
  `make casprdir-acceptance` — ASCII files and the tape channel.
- `make tapeload-acceptance` — `CLOAD` and `CLOAD?` at their edges.
- `make tapetail-acceptance`, `make loadtail-acceptance`,
  `make savetail-acceptance` — the option and tail errors on tape.
- `make kwsweep` — `CLOAD` against a prepared tape and `CSAVE` onto a blank
  one, compared byte for byte; `make missing-acceptance` — `MOTOR`.
- `make tapebios-acceptance` — the six cassette BIOS entries called directly, against
  the VG-8020.
