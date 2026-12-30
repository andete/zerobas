<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="needs a cassette" -->

# The cassette — files on tape, and how BASIC finds them

> **Compared with the real machines:** every measured use of the tape from BASIC agrees: the recorded bytes, the
> search and its messages, Ctrl-STOP. The differences are listed [below](#differences-from-the-reference).

## Summary

Every MSX but the turbo R has a cassette port, and on a machine without a disk drive it is the only storage. A tape holds files one after another; each
has a **type** (a tokenised BASIC program, an ASCII text file, or a binary
block of memory) and a **name** of up to six characters. Each verb writes
one type and reads one type: `CSAVE` and `CLOAD` the tokenised program,
`SAVE "CAS:"`, `LOAD "CAS:"` and `OPEN "CAS:"` the ASCII one, `BSAVE` and
`BLOAD` the binary one.

Reading is a search. The machine plays the tape, prints `Skip :` for each
file of the right type with another name and `Found:` for the one it takes,
and passes files of another type without a word. A file that is not on the
tape is not an error: the machine searches on, past the end of the tape,
until the user presses Ctrl-STOP, which is `Device I/O error` (19).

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
`TAPOUT` (`&H00ED`), `TAPOOF` (`&H00F0`) and `STMOTR` (`&H00F3`).

### The motor

The recorder's motor hangs on a relay, bit 4 of port `&HAA` (0 = running).
The tape verbs switch it on while they read or write and off afterwards;
`MOTOR ON`, `MOTOR OFF` and a bare `MOTOR` (toggle) switch it by hand, through
`STMOTR`. `INP(&HAA) AND 16` reads it back: 16 stopped, 0 running.

### The BIOS calls

Each call has [its own page](../bios/index.md):

- [`STMOTR`](../bios/STMOTR.md): A = 0 stops the motor, an A with bit 7 set toggles it, A $01-$7F
  starts it; the rest of port C, BC, DE and HL are kept.
- [`TAPOON`](../bios/TAPOON.md) / [`TAPION`](../bios/TAPION.md): start the motor, write / find the
  leader, return with the carry clear and interrupts **off**, and select keyboard row 7 in port C.
- [`TAPOUT`](../bios/TAPOUT.md) / [`TAPIN`](../bios/TAPIN.md): one byte, the carry clear on success.
  Call them back to back when reading: a few dozen instructions between two `TAPIN` calls are enough to
  read every byte shifted one bit.
- [`TAPOOF`](../bios/TAPOOF.md) / [`TAPIOF`](../bios/TAPIOF.md): stop the motor, turn interrupts **on**,
  and keep every register.

### A file on tape

A **header block** is ten identical type bytes and the six-byte name, padded
with blanks; then come the **data** blocks.

| type | id byte | written by | read by | the data |
|---|---|---|---|---|
| tokenised BASIC | `&HD3` | `CSAVE` | `CLOAD`, `CLOAD?` | one block: the program as stored in memory, its end marker, then seven zero bytes |
| ASCII | `&HEA` | `SAVE "CAS:"` (with or without `,A`), `OPEN "CAS:" FOR OUTPUT` | `LOAD`, `RUN`, `MERGE "CAS:"`, `OPEN "CAS:" FOR INPUT` | 256-byte blocks, each with its own short leader: text lines ending CR LF; the first Ctrl-Z (`CHR$(26)`) ends the file |
| binary | `&HD0` | `BSAVE "CAS:"` | `BLOAD "CAS:"` | one block: start, end and run addresses (low byte first), then the bytes |

A `SAVE "CAS:"` is always ASCII on an MSX1,
with or without `,A`. The 8-byte sync
pattern `1F A6 DE BA CC 13 7D 74` seen in `.cas` files belongs to that file
container; it is not on the audio tape.

### The name

- **Six characters, padded with blanks**, in the header. A bare
  `SAVE "CAS:"` or `OPEN "CAS:" FOR OUTPUT` records six blanks.
- **The compare is exact, upper and lower case distinct**: `OPEN "CAS:rt"`
  does not find `RT`.
- **A bare name takes the next file of the right type**: `CLOAD`,
  `LOAD "CAS:"`, `BLOAD "CAS:"`, `OPEN "CAS:" FOR INPUT`.
- **A name longer than six** is cut to six.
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
first. Every statement that reads prints these rows when it is typed, `OPEN "CAS:" FOR INPUT` and `MERGE` included. In a running
program none of them does ([measured](../../evidence/typededit_probe.out)). Nothing prints while writing.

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
neither is tokenised.

## Differences from the reference

- **`VARTAB` after `CLOAD`.** The VG-8020 leaves it one byte too high, and inside the program when that ends in a number with zero bytes
  (`10 A=0#`). The NMS 8250 has it right behind the program, and so does zerobas.
- **`TAPION` called deep inside a file's data.** The VG-8020 can take the next file's first byte then; zerobas waits for a real leader. Calling it near the end of a block, as
  known loaders do, works on both.
- **`LOWLIM` and `WINWID`** (`&HFCA4`, `&HFCA5`) hold other values after `TAPION`. A loader that times the bits itself with them would notice; none is known.
- **Reading past the end of a block through the internal address `&H72D4`.** The VG-8020 goes
  on into the next block; zerobas raises
  `Device I/O error`. With no tape in the deck, `&H72E9` waits there, and is an error at once here.
- **Ctrl-STOP held after it broke a write.** The VG-8020 runs the
  `ON ERROR` handler at once, and breaks that too when the key is still down 0.7 s later. zerobas waits until the key is up.
- **The wave** starts high where the VG-8020's starts low. Each machine reads the other's tapes.

## In zerobas

The seven BIOS calls are in C-BIOS's [tape.asm](../../cbios/src/tape.asm). `TAPION` measures the leader to find the speed, and wants a long run of leader before it believes it, so it is not fooled
by the data of another file.

BASIC's side is in [basic/tape.asm](../../basic/tape.asm). There is one search, as on the originals ([every tape call](../../evidence/tapeskip_probe.out)): find a leader and read ten bytes; at the first one
that is not the type asked for, find the next leader. So a file of another type costs one byte. The name wanted is in `FILNAM` and the name found in `FILNM2`.

A text file goes through its file's own buffer of 256 bytes, and the motor stops between the blocks while BASIC works on the lines. After `CLOAD` the lines are linked again, because the
links on the tape are those of the machine that saved it. `BLOAD` puts the start address in `SAVENT`.

Some games call two addresses inside BASIC to read a tape, and zerobas has them too: `&H72E9` starts reading as `TAPION` does, and `&H72D4` reads a byte. Both keep `BC`, `DE` and `HL`.

The tests are `make castail-acceptance cassave-acceptance castype-acceptance casbin-acceptance casbrk-acceptance caswbrk-acceptance casrbrk-acceptance cas-ascii-acceptance
eofcas-acceptance tapeload-acceptance tapionlead-acceptance tapebios-acceptance autorun-acceptance`.

## Related pages

[`CLOAD`](../keywords/CLOAD.md) · [`CSAVE`](../keywords/CSAVE.md) · [`LOAD`](../keywords/LOAD.md) · [`SAVE`](../keywords/SAVE.md) · [`MERGE`](../keywords/MERGE.md) · [`RUN`](../keywords/RUN.md) · [`BLOAD`](../keywords/BLOAD.md) · [`BSAVE`](../keywords/BSAVE.md) · [`OPEN`](../keywords/OPEN.md) · [`EOF`](../keywords/EOF.md) · [`MOTOR`](../keywords/MOTOR.md) · [`SCREEN`](../keywords/SCREEN.md)
— and the concept pages [files-and-devices.md](files-and-devices.md),
[program-text.md](program-text.md) and [errors.md](errors.md).
