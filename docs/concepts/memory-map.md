<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# The memory map — where BASIC keeps things in RAM

> **Status (2026-11-25):** program, variables and arrays sit at the Philips
> VG-8020's addresses and cost the same bytes. A diskless machine starts with
> `HIMEM` `&HF380`, `FRE(0)` 28815 and `FRE("")` 200, as the VG-8020 does, and
> since D-BOOTCELLS (2026-11-24) the published layout cells -- MEMSIZ, STKTOP,
> FRETOP, FILTAB, NULBUF, SAVSTK -- follow MS-BASIC's rule through boot, `CLEAR`
> and `MAXFILES` ([D-BOOTCELLS](../../todo/open/D-BOOTCELLS.md)). The disk build
> starts with `HIMEM` `&HDE77`, `FRE(0)` 23415 and `FRE("")` 200, as the National
> CF-3300 does ([`AE_diskhost_fre.out`](../../evidence/AE_diskhost_fre.out)); its
> disk ROM claims that RAM in the CF-3300's steps (INIT, then H.RUNC). Who writes
> which part of high RAM, at which moment, on each machine: the generated
> [high RAM atlas](../ram-atlas.md). CTRL held at power-on gives the CF-3300's
> `HIMEM` (`&HE48D`) and free RAM (since 2026-10-27).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

BASIC's RAM starts at `&H8000` on both machines. The program
starts at the bottom, its variables and arrays follow it, the stack and the
string space hang down from the top, and what lies between them is the free
memory `FRE(0)` reports. Above BASIC's top (`HIMEM`) come file buffers, the
disk system's work area on a disk machine, and from `&HF380` the system work
area, where the BIOS and BASIC keep their published variables.

Reference: the VG-8020 for BASIC's layout, the CF-3300 for what a disk ROM
adds. zerobas differs at the top: it keeps its own interpreter variables in
`&HECF8`–`&HF37F` without a disk (`&HE36A`– with one), RAM the VG-8020 leaves
free for programs.

## How it works

### From the bottom up

| region | starts at (published cell) | grows | VG-8020 | zerobas |
|---|---|---|---|---|
| program text | `TXTTAB` `$F676` | up | `BOTTOM` + 1: `$8001`, higher when a cartridge raised `BOTTOM` | the same address |
| simple variables | `VARTAB` `$F6C2` | up | after the program | the same address |
| arrays | `ARYTAB` `$F6C4` | up | after the variables | the same address |
| free memory | `STREND` `$F6C6` | — | end of the arrays | the same address |
| stack: `FOR`/`GOSUB` frames, expressions | `STKTOP` `$F674` | down | below the string space | below the file blocks |
| string space (`CLEAR n`) | `MEMSIZ` `$F672` (top) | down | below the file blocks | right under the ceiling |
| file blocks (`MAXFILES`) | `FILTAB` `$F860` | — | right under `HIMEM` | between stack and string space |
| BASIC's ceiling | `HIMEM` `$FC4A` | — | `$F380` at boot | `$F380` at boot (diskless, since 2026-10-16) |
| interpreter workspace | — | — | none | none on a diskless machine (since 2026-10-16) |
| system work area | `$F380` | — | BIOS and BASIC | BIOS and BASIC |

The first four rows are the same addresses on both machines, measured in nine
states (start-up, variables, arrays, a string, `ERASE`, a program, a run):
none differs ([`ptrchain_after.out`](../../evidence/ptrchain_after.out)).
A numeric variable takes 11 bytes and an array 8 per element plus 8, on both.

The VG-8020's top at start-up, from its own pointers
([`ramlayout_run.out`](../../evidence/ramlayout_run.out)): `HIMEM` `$F380`;
two 265-byte file blocks (channel 1, and channel 0 for `LOAD`/`SAVE`) over a
small pointer table; `MEMSIZ` `$F168`; 200 bytes of strings; `STKTOP` `$F0A0`.

### The stack

On both machines one region, growing down from the stack top, holds the Z80
stack, the `FOR`/`GOSUB` frames and expression work; reaching the arrays is
`Out of memory` (error 7). zerobas computes its stack top as the reference
does (ceiling − file blocks − string space). The frames differ in size:

| frame | VG-8020 | zerobas |
|---|---|---|
| one `FOR` | 25 bytes | 25 bytes |
| one `GOSUB` | 7 bytes | 7 bytes |
| inside a `DEF FN` call | 14 bytes | 13 bytes |

([`gosub7_fremops.out`](../../evidence/gosub7_fremops.out), 2026-10-17; the
`GOSUB` frame was 8 bytes until that day.) A program near the end of memory
still runs out a few frames sooner here, because zerobas keeps a larger
reserve for its own stack before it refuses a frame.

**The stack hook.** Whenever BASIC resets its stack it first calls the
published hook `H.STKE` (`&HFEDA`, normally a plain `RET`), so a program or
a cartridge can take over at that moment. Counted on the CF-3300 with a
handler of our own: `CLEAR`, `NEW`, `LOAD`, `RUN`, typing a program line and
an error each call it once, and so does the start of BASIC, after the
banner; a statement typed without a line number, `GOTO`, `STOP`, `CONT` and
the end of a program do not. zerobas calls it at the same moments since
2026-10-22.

### What moves the boundaries

| statement | effect, on both machines |
|---|---|
| `CLEAR n` | string space becomes n bytes; the stack top moves down by the difference, and `FRE(0)` with it |
| `CLEAR n,top` | `HIMEM` becomes `top`, `&H8000` to `&HF380` whatever it was at start-up; refused when the program and string space would not fit. Without a disk zerobas's ceiling is the same `&HF380` since 2026-10-16 |
| `MAXFILES=n` | 267 bytes of `FRE(0)` per channel, 0 to 15; `FRE("")` unchanged; open files are closed and variables cleared |
| `DIM`, a new variable | `ARYTAB`/`STREND` move up |
| a program edit | everything above the program moves; variables are cleared |
| `RUN`, `NEW`, `CLEAR` | variables cleared; the string-space size is kept |

### `FRE(0)` on the two machines

Every allocation measured costs the same on both: `CLEAR 1000` 800 bytes,
`DIM A(100)` 816, `DIM A%(100)` 210, a 100-character string 6 (plus 100 of
string space), a 10-line program 270
([`fremem_run.out`](../../evidence/fremem_run.out)). Apart from the frames
above, what differs is the starting point. Measured with the same program on all four machines on
2026-09-30 ([`engrow0_run.out`](../../evidence/engrow0_run.out)), start-up
`HIMEM` is `$F380` on the VG-8020, `$E000` on zerobas without a disk, `$DE77`
on the CF-3300 and `$DD12` on zerobas with one; zerobas's `FRE(0)` is **4711
bytes below the VG-8020's** without a disk and **76 below the CF-3300's** with
one.

(Those readings predate 2026-10-16.) The diskless gap was zerobas's workspace
-- 1672 bytes at `$ECF8`–`$F37F` from 2026-10-14, 2550 at `$E98A` from
2026-10-13, 4992 at `$E000` before -- and is gone since 2026-10-16: zerobas
keeps no state there, and the ceiling is `$F380`
([`wszero_s15_clear.out`](../../evidence/wszero_s15_clear.out): `CLEAR 28800`
fits on both, 14 bytes more left here). The VG-8020 in turn spends about 270
bytes on channel 0, which zerobas does not reserve yet.

With a disk the gap went the other way for a while: once zerobas's workspace
moved up, its disk ROM's start-up `HIMEM` followed it to `$E07C`, 517 bytes
**more** free memory than the CF-3300 in every shape. Since 2026-10-19 the
disk ROM sets the CF-3300's own `$DE77`, and `FRE(0)` at start-up, after
`MAXFILES` and after `CLEAR` reads the same on both
([`diskfre_after.out`](../../evidence/diskfre_after.out), gated by
`diskfre-acceptance`). Inside one program, `FRE(0)` also depends on how deep the expression is that
reads it — on the VG-8020 each level of nesting costs a few bytes — so compare
readings taken by the same statement shape (see [`FRE`](../keywords/FRE.md)).

### The disk work area

The CF-3300's disk ROM lowers `HIMEM` at start-up to `$DE77` and keeps 5385
bytes above it. zerobas's disk ROM lowers it by 750 bytes, for its per-channel
disk state (50 bytes for each of 15 channels); its other cells live in
zerobas's own workspace, and its two 512-byte sector buffers just above the
ceiling, in memory a diskless machine gives to programs. `&HC000`–`&HDFFF` is MSX-DOS's when the machine boots
MSX-DOS; BASIC and MSX-DOS never run together, so in BASIC it is ordinary
memory (see [msx-dos.md](msx-dos.md)).

### The published variables

Programs `PEEK` and `POKE` the system work area by documented address, and
zerobas keeps the commonly used cells where the reference keeps them: the
pointers above, `HIMEM`, `CURLIN` (`$F41C`), `ERRLIN`, `ERRFLG`, `ONELIN`,
`DEFTBL`, `USRTAB`, `VALTYP`, and the BIOS's own cells (cursor, colours,
`JIFFY`, the key buffers), which C-BIOS maintains.
[docs/ram-map.md](../ram-map.md) lists every one.

A watchpoint comparison (D-RAMFOOT, 2026-09-24) found 29 published variables
the VG-8020 writes and zerobas did not. Joost ruled *"All 29"*: keep them all
at the published address, scratch included. Where they stand:

| | variables |
|---|---|
| now kept, matching | `VARTAB`† `ARYTAB` `STREND` `TEMPST` `TEMPPT` `DAC` `FBUFFR` `RNDX` `TTYPOS` `FNKSWI` `ATRBYT` `CNSDFG` |
| already read the same | `PRTFLG` `DIMFLG` `SUBFLG` `PRMFLG` `PTRFIL` `ESCCNT` `GRPHED` |
| a stated difference (Joost, 2026-09-25: *"Stop here"*) | `ENDFOR` `TEMP` `ARYTA2` `DSCTMP` `ARG` `DECCNT` `HOLD` `HOLD2` `HOLD8` `LINWRK` |
| not yet | `FRETOP` |

† not one of the 29; it moved with the pointers. The stated ten are the
reference's internal pointers and scratch. Partly matched: `DAC` holds floats
and `USR`'s argument, but integers reach `DAC+2` only for `USR`; `FBUFFR`
holds a printed float's text, not an integer's (after `STR$`, one space more).

## Example

```
10 T=0:V=0:A=0:S=0
20 T=PEEK(&HF676)+256*PEEK(&HF677)
30 V=PEEK(&HF6C2)+256*PEEK(&HF6C3)
40 A=PEEK(&HF6C4)+256*PEEK(&HF6C5)
50 DIM Q(9)
60 S=PEEK(&HF6C6)+256*PEEK(&HF6C7)
70 PRINT T;A-V;S-A
80 X=PEEK(&HF678)+256*PEEK(&HF679)
90 PRINT HEX$(X)
100 CLEAR 500:PRINT FRE("")
RUN
 32769  44  88
F67A
 500
```

The program starts at `&H8001` (32769); four numeric variables take 44 bytes
and `Q(9)` 88; `TEMPPT` points at the empty temporary pool; `CLEAR 500` makes
a 500-byte string space. Nothing here depends on `HIMEM`, which differs.

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_memory-map.out`](../../evidence/kwdoc_memory-map.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

- **14 bytes more free memory on a diskless machine** (TIER 4, D-FREPLUS14):
  28829 against 28815 at start-up, and the same 14 after every `CLEAR` measured
  ([`wszero_s15_clear.out`](../../evidence/wszero_s15_clear.out)). Until
  2026-10-16 it was the other way round, 1658 bytes LESS
  ([`wszero_s6_fremem.out`](../../evidence/wszero_s6_fremem.out)): `CLEAR 27500`
  was `Out of memory` here ([`wszero_s6_clear2.out`](../../evidence/wszero_s6_clear2.out))
  and fits now, as does `CLEAR 28800`.
- **`DIM` leaves a little more room unused** (D-DIMRESERVE, TIER 4): sized to
  leave `K` bytes of `FRE(0)`, a `DIM` fits on the VG-8020 down to `K` = 110 and
  here down to 140 (it was 280 until 2026-10-10). zerobas keeps 116 bytes for its
  own stack below the top of memory, the deepest it goes without its formula
  check plus room to spare; the remaining 30 bytes are its deeper stack. A
  program line is stored to exactly the VG-8020's edge
  ([gate](../../probes/basic/basic_probe_dimedge.py)). Joost ruled on 2026-10-09
  to match the reference ([`DIM`](../keywords/DIM.md)).
- **Frame sizes** (table above). Joost ruled on 2026-09-27 that zerobas should
  never be worse; only `GOSUB` (8 against 7) is, and making it 7 turned out to
  be a redesign — that choice is back with him.
- **`STKTOP`, `MEMSIZ` and `FRETOP` are not published.**

## What we found, and how

- **SHIFT or CTRL held at start-up did nothing** (fixed 2026-10-10 and
  2026-10-27, D-BOOTKEYS). On the CF-3300 SHIFT leaves the disk system out
  (`HIMEM` `&HF380`), and CTRL keeps one drive and puts `HIMEM` at `&HE48D`
  instead of `&HDE77`: 1558 bytes more for programs, and the same after
  `MAXFILES` and `CLEAR`
  ([`ctrlram_run.out`](../../evidence/ctrlram_run.out)). zerobas's disk
  buffers sat in that RAM; they moved above it, and both keys now match.
- **zerobas never called the stack hook** (fixed 2026-10-22, D-HSTKE). The
  memory manager MemMan prints `No free segment for MemMan` on a machine
  without extra memory by pointing `H.STKE` at its own code and restarting
  BASIC; zerobas showed nothing. Watching the hook cells while MemMan ran on
  the CF-3300 showed the write
  ([`stke_memman.out`](../../evidence/stke_memman.out)); a counting handler
  of our own then showed when the reference calls it
  ([`stke_when.out`](../../evidence/stke_when.out),
  [`stke_when2.out`](../../evidence/stke_when2.out),
  [`stke_when3.out`](../../evidence/stke_when3.out)), and zerobas matches
  every row ([`stke_when_zb.out`](../../evidence/stke_when_zb.out)). A
  first reading counted `RUN` twice; it was the program line typed just
  before it.
- **zerobas kept its own copies of some published cells** (2026-10-13, Joost:
  every memory location zerobas invented is checked against how the
  reference does the job). The VG-8020 keeps `MAXFILES` in `MAXFIL`
  (`&HF85F`) and the `TRON` switch in `TRCFLG` (`&HF7C4`); zerobas kept both
  in its own workspace and left the published cells at 0. Both now use the
  published cells. `DATPTR` (the `READ` position) is next; it needs a change
  in how an unpositioned `DATA` pointer is written
  ([`officialcell_probe.out`](../../evidence/officialcell_probe.out)).
- **More of zerobas's own state now sits in the published cell for the same
  job** (2026-10-15, D-WSZERO S8). The `CONT` position is in `OLDLIN` /
  `OLDTXT`; the `AUTO` / `RENUM` line and step in `AUTLIN` / `AUTINC`; `DRAW`'s
  scale, angle and blank-move flag in `DRWSCL` / `DRWANG` / `DRWFLG`; the
  printer column in `LPTPOS`; the expression type in `VALTYP`; the error
  trap's stack and statement pointers in `SAVSTK` / `SAVTXT` / `ERRTXT`;
  `PAINT`'s border in `BRDATR`; `BSAVE`'s end in `SAVEND`; and whether a
  disk ROM was found in `DRVINF`. A program that loads data over zerobas's
  workspace no longer loses its `DRAW` scale or makes a `"A:X"` file name
  look for a disk that is not there. Where zerobas encodes a value its own
  way (`OLDLIN` holds the line's address, not its number), a `PEEK` still
  differs from the reference. The state zerobas keeps between statements
  (open channels, the cursor, `CONT`'s and `RESUME`'s flags, the prompt) moved
  the same day into `PARM1`'s last bytes (`&HF71C`–`&HF73F`), which the
  VG-8020 uses only while a `DEF FN` call runs. The workspace is the same size until the last
  of it has moved: raising the ceiling one step at a time only moves the
  stack to a different spot that games use.
- **No zerobas state is left in the diskless workspace** (2026-10-15 to
  2026-10-16, D-WSZERO S9 to S16). What `$ECF8`–`$F37F` still held moved out,
  each piece where the reference keeps the same thing: into the published cell
  for the same job where there is one (`INPUT #`'s read mode in `FLKINP`,
  `PLAY`'s voice mask in `PRSCNT`, the "output goes to a file" flag in the low
  byte of `PTRFIL`), into `BUF` for state that lives only during one statement,
  into registers (`POINT`'s coordinates, the type of a number being widened) or
  onto the Z80 stack for the length of one call (`INPUT$`'s count, and the
  string engine's arguments and results, an 18-byte block that the reference
  never keeps either). Two behaviours changed with it: `INPUT$` puts its result
  in string space before it reads, as `INKEY$` does, and an `INPUT$` inside
  another `INPUT$`'s channel number no longer breaks the outer one. `FRE(0)` does
  not change yet: the ceiling a diskless program can use moves up to `&HF380` in
  one step, next, and that is when the workspace's bytes become the program's.
- **zerobas kept its own copies of buffers the reference already has**
  (2026-10-12, Joost: *"our own buffers, test what buffers the reference uses,
  and see if we can meet the same"*). A watch on the VG-8020's work area showed
  which buffer it uses for each job ([`refwork_probe.out`](../../evidence/refwork_probe.out)):
  the typed line goes to `BUF` (`&HF55E`), the crunched line to `KBUF`
  (`&HF41F`), and zerobas wrote neither. Both now use the reference's buffers
  (D-RAMBUF, D-RAMKBUF). The bytes freed this way sit in the
  middle of zerobas's workspace, so `FRE(0)` grows only once what lies below
  them moves up — which it then did (D-RAMSHIFT, 2026-10-13): the workspace's
  lowest 618 bytes moved into the freed space as one block, checked name by
  name by [`tools/ws_shift.py`](../../tools/ws_shift.py), and `FRE(0)` rose by
  exactly 618 in every state measured ([`fremem_shift.out`](../../evidence/fremem_shift.out)).
- **Without a disk, zerobas kept a disk's buffers anyway** (2026-10-13,
  D-RAMCEIL, D-RAMFLD). Both machines share one main ROM, so the memory a disk
  needs was reserved on both. The ceiling is now chosen at start-up: without a
  disk it sits above the first of the disk-only buffers (FIELD's 256-byte
  record buffer, moved to the bottom of the workspace), 256 bytes higher
  ([`ramfld_fremem.out`](../../evidence/ramfld_fremem.out)). Before moving
  it, a write watch showed what a diskless machine still touches: FIELD's
  table is cleared on every `NEW` and `RUN` even without a disk, and read on
  every string access, so it stays where it was
  ([`dowrite_probe.out`](../../evidence/dowrite_probe.out)).
- **The disk's two sector buffers were also the tape's** (2026-10-13,
  D-CASFCB, D-FATFLOOR). zerobas read and wrote cassette files through 512
  bytes inside the disk's sector buffers, so those buffers could not move
  where a diskless program lives. The VG-8020 does all tape I/O through the
  channel's own 256-byte buffer — channel 0 for `SAVE` and `LOAD`, the opened
  channel for `OPEN` ([`casbuf_probe.out`](../../evidence/casbuf_probe.out)),
  and zerobas now does too. That left both 512-byte buffers used only by
  Disk BASIC, and they moved to the bottom of the workspace, under the
  diskless ceiling: 1024 bytes more `FRE(0)` without a disk, none lost with
  one ([`fatfloor_fremem.out`](../../evidence/fatfloor_fremem.out)).
- **`DRAW` kept its own copy of every string, and the disk system's cells sat
  in the middle of zerobas's workspace** (2026-10-13, D-DRAWINPLACE). The
  VG-8020 reads a `DRAW` string where it is; zerobas copied it into 256 bytes
  of its own. It now reads in place too, and the disk system's own
  variables moved down beside its buffers, under the diskless ceiling: 288
  bytes more `FRE(0)` without a disk
  ([`drawcompact_fremem.out`](../../evidence/drawcompact_fremem.out)). On the
  way it turned out that, with a disk, a disk access overwrote `DRAW`'s
  remembered scale: the two had shared bytes (fixed by the same move).
- **zerobas kept a 256-byte string scratch area of its own** (2026-10-14,
  D-STRSCRBUF). The VG-8020 builds string results in the string space and
  reads typed input from its line buffer `BUF`; zerobas's string engine already
  did the former, and the few routines still staging in its own area (`INPUT`,
  `READ`, file names, `KEY`) now stage in `BUF` too. That gave 256 bytes back
  to programs, with and without a disk
  ([`strscrbuf_fremem.out`](../../evidence/strscrbuf_fremem.out),
  [`strscrbuf_disk.out`](../../evidence/strscrbuf_disk.out)).
- **Channel 0 had no block, and the blocks sat the other way round** (fixed
  2026-10-10, D-FCBSHAPE). Both references keep a block for channel 0 — the
  one `LOAD` and `SAVE` use — at every `MAXFILES`, `0` included, and put the
  2-byte pointer table *below* the blocks, so the top block stays put as
  `MAXFILES` grows and `VARPTR(#1)` moves by 265
  ([`fcb0_run.out`](../../evidence/fcb0_run.out)). zerobas now does both:
  `VARPTR(#0)` is an address, and every program has 267 bytes less `FRE(0)`,
  as on the references.
- **8 KB was reserved for nothing** (fixed 2026-09-01, D-RECLAIM): MSX-DOS's
  area was kept free in BASIC too. Joost ruled *"BASIC and DOS never
  co-exist"*; `FRE(0)` rose by 8192 ([spec-reclaim.md](../spec-reclaim.md)).
- **`HIMEM` said `$F380` while zerobas used the RAM under it** (fixed
  2026-09-25, D-HIMEMLIE): machine code put just under it would have hit the
  interpreter. Joost ruled *"truthful"*; it now starts at zerobas's ceiling.
- **A 1280-byte listing buffer was dropped** (2026-09-26, Joost: *"Drop
  DETOKBUF"*): the ceiling rose to `&HE000` ([spec-detokbuf-drop.md](../spec-detokbuf-drop.md)).
- **There were two stacks** (merged 2026-09-12, D-SPMERGE, Joost: *"the most
  compatible one"*). The Z80 stack sat in a few hundred bytes at the top, so a
  formula 16 parentheses deep wrecked the machine, where both references go
  32 deep ([spec-basic-spmerge.md](../spec-basic-spmerge.md)).
- **Joost's hunch that the reference is "very economical" with RAM held**:
  fewer cells written on 12 of 16 operations, 527 against 843 (D-RAMFOOT,
  [`ramfoot_run.out`](../../evidence/ramfoot_run.out)).
- **A file channel cost 306 bytes** (fixed 2026-09-30, D-FCBSHAPE): blocks now
  have the reference's 265-byte shape and cost 267, as on both references.
- **A comment said 376 bytes of workspace were spare; 10 were** (2026-08-22,
  [deffn-ramhunt-2026-08-22.md](../deffn-ramhunt-2026-08-22.md)); the map is
  now generated from the source and checked.

## How zerobas does it

Every RAM cell is declared in [basic/sysvars.inc](../../basic/sysvars.inc)
(and `disk/equates.inc`, `sub/`); [tools/ram_map.py](../../tools/ram_map.py)
generates [docs/ram-map.md](../ram-map.md) from them.

The boundaries are derived, not stored, in
[sub/strheap.asm](../../sub/strheap.asm): `strheap_ceiling` is the lower of
`HIMEM` and the text ceiling boot chose (`TXTCEIL`: `$ECF8` without a disk,
`$E36A` with one); `strheap_floor` subtracts the string space;
`strheap_chantab` subtracts `MAXFILES` × 267; `strheap_varceil` is the stack
top. `strheap_ctllim` stores the two that are needed on every push — the
published `STREND` and `CTLLIM`, the stack's floor — and `ctl_alloc` in
[basic/str-engine.asm](../../basic/str-engine.asm) refuses a frame that would
reach it, keeping a reserve for the Z80 stack. The cold start in
[basic/interp.asm](../../basic/interp.asm) sets `HIMEM` to `TXTMAX` unless a
disk ROM has already lowered it (`install_basic_hooks`,
[disk/kernel.asm](../../disk/kernel.asm)); `CLEAR` checks and records its two
arguments in [basic/clear.asm](../../basic/clear.asm).

## Related pages

- Keywords: [`FRE`](../keywords/FRE.md), [`CLEAR`](../keywords/CLEAR.md),
  [`VARPTR`](../keywords/VARPTR.md), [`PEEK`](../keywords/PEEK.md),
  [`POKE`](../keywords/POKE.md), [`DIM`](../keywords/DIM.md),
  [`OPEN`](../keywords/OPEN.md) (`MAXFILES`), [`USR`](../keywords/USR.md),
  [`BLOAD`](../keywords/BLOAD.md).
- Concepts: [strings-and-string-space.md](strings-and-string-space.md),
  [variables.md](variables.md), [program-text.md](program-text.md),
  [files-and-devices.md](files-and-devices.md), [msx-dos.md](msx-dos.md).
- More keywords: [`GOSUB`](../keywords/GOSUB.md).
- Generated maps: [docs/ram-map.md](../ram-map.md) (zerobas's declared cells) and [docs/ram-atlas.md](../ram-atlas.md)
  (who writes each range of high RAM, at which moment, on each machine -- measured).

## Tests that cover it

- `make ram-map-check` — the generated map matches the source.
- `python3 -u tools/ram_atlas.py --check` — the high RAM atlas still describes this build (on demand; not a gate).
- `make txtceil-acceptance`, `make ctllim-acceptance`
  — zerobas's own map: declared spans really hold what they claim, the program
  stops at the string space, the stack stops at the arrays.
- `make parennest-acceptance` — deep expressions; `make clearpool-acceptance`,
  `make binfre-acceptance` — what `CLEAR` and `FRE` see.
- `make chancost-characterize`, `make fcbhdr-acceptance` — a file channel's
  cost and block.
- `make fcb0-acceptance` — channel 0's block, the stride and the blocks' order.
- `make sysvarsweep`, `make kwram` — the documented work-area cells, and RAM
  usage per keyword, against the reference.
- `tests/test_hstke.py` (in `make unit-test`) — the stack hook is called with
  every register kept, from `NEW` and not from the early reset at start-up.
