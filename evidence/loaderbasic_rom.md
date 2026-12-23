# The small BASIC as a real ROM, 2026-12-23

One ROM at $4000 with only the statements a loader program is assumed to use, made from the same source files as the
full BASIC. Until now its size was computed from routine lengths; this is an assembled ROM that runs.

## How it is made

`make loader` ([`tools/loader_rom.py`](../tools/loader_rom.py)), about 3 seconds:

- It reads the main ROM's and the sub-ROM's sources with their build switches applied, 3,493 routines, and checks their order against
  the symbol files of the real build.
- From the start address it takes every routine that is called, jumped to, named in a table or fallen into, except a list of entry
  points that are left out. That gives 971 routines of the main ROM and 268 of the sub-ROM, in one assembly file.
- A call from one ROM to the other becomes a direct call. A routine that is only a jump disappears.
- A statement or function that is left out gives error 2. Errors are printed as a number.
- The hand-written pieces are in [`loader/pieces.asm`](../loader/pieces.asm): the start-up without a second ROM, `LOAD` and `BLOAD`
  without tape, `KEY ON/OFF`, `SCREEN`'s sprite size, and the 14 fixed addresses at which our disk ROM enters BASIC.

## Size

| | bytes |
|---|---|
| computed for the same set | 16,123 |
| first assembly, tape and second-ROM code still in | 16,696 |
| first ROM that ran, no disk | 15,931 |
| with the fixed addresses for a disk ROM | 15,265 |
| after the rewrites of the same day | 15,074 |
| with seven more words | 15,727 |
| with the addresses games enter | 15,798 |
| with `FRE`, `ON STOP GOSUB` and `STOP ON` | 16,291 |
| with what a real disk ROM needs for LOAD and RUN | 16,309 |
| with what a real disk ROM needs for every disk statement | 16,361 |
| with one of two equal routines kept | 16,347 |
| with C-BIOS's own cartridge scan | 16,195 |
| now, with the start screen of a Japanese machine | 16,223 |
| room at $4000 | 16,384 |

The computed figure missed 778 B: start-up code, joints and the sprite size of `SCREEN`. The hand-written pieces and the direct calls
gave more than that back. The last step came from choosing the routines by what is reached instead of from a list: 70 were not needed.

## What it does

The machine is the C-BIOS MSX1 image without BASIC, with this ROM in the empty 16 KB at $4000. It calls published BIOS entries only.
`make loader-acceptance` runs each test program on this machine and on the full BASIC and compares the two screens.

- 22 of 22 programs in a cartridge give the same screen, apart from the two intended differences: `Error 14` for a message, and no prompt after a
  program ends. They cover variables of all types, arrays, strings, `FOR`, `GOSUB`, `ON`, `IF`, `READ`, `ON ERROR`, `RESUME`, `USR`,
  `POKE`, `VPOKE`, `SCREEN`, `COLOR`, `WIDTH`, `LOCATE`, `KEY`, `CLEAR`, `MAXFILES`, `BEEP`, and nine errors.
- 13 of 13 disks give the same screen with our disk ROM: `AUTOEXEC.BAS`, `RUN "name"`, `LOAD` with `,R`, `BLOAD` alone, with `,R`, `,S`
  and an offset, a missing file, and a list of files from `DATA`.
- A statement that is left out (`PLAY`) and an operator that is (`^`) give error 2.
- With five other makers' disk ROMs in the place of ours (NMS 1200, CF-3300, NMS 8250, FS-A1F, HB-F500) all 13 give the screen of
  the VG-8020 with an NMS 1200: `python3 probes/disk/realdisk_acceptance.py --small`.

Ticks for a loop, full BASIC / small BASIC (`TIME`, one run each, on the ROM of 15,265 bytes):

| loop | full | small |
|---|---|---|
| 2000 `FOR`/`NEXT` | 44 | 42 |
| 500 `A=B+1` | 65 | 64 |
| 500 `GOSUB` | 49 | 48 |
| 100 `RESTORE`, `READ` of 4 integers | 37 | 29 |
| 100 `RESTORE`, `READ` of 4 strings | 30 | 21 |
| 500 `POKE` | 31 | 30 |
| 500 `VPOKE` | 33 | 32 |
| 300 `MID$` | 47 | 46 |
| 300 `VAL("&H1F")` | 47 | 41 |
| 200 `LOCATE`, `PRINT` | 56 | 54 |

## Seven more words, chosen by a count

The count (names and counts only) went over 574 different BASIC programs of a disk and tape collection and asked for each
whether the small BASIC has every word in it. It is a count of words, not a run. Programs with every word present:

| | before | with the seven |
|---|---|---|
| `AUTOEXEC.BAS` (32) | 21 | 28 |
| disk programs with `BLOAD` (80) | 46 | 61 |
| tape programs with `BLOAD` (62) | 19 | 20 |

The seven are `CALL`, `COPY`, `FILES`, `INPUT$`, `STRIG()`, `VDP()` and `VDP()=`. Together with three more fixed addresses they take 653
bytes; 657 are free. `TRON` and `STOP ON` are out: `TROFF` and `ON STOP` are not there either.

- `VDP()=` goes straight to the register write (`spr_tenant` in [`loader/pieces.asm`](../loader/pieces.asm)). Through the entry that all drawing
  statements share it brought in 4,700 bytes of them.
- `COPY` and `FILES "name"` gave error 9 at first: the disk ROM reads the name with BASIC's `FRMEVL` ($4C64) and `FRESTR` ($67D0), and the
  small ROM had other code there. Both are fixed addresses now, and so is `CHRGTR` ($4666).
- `make loader-acceptance` had 39 programs then, eight of them for these words, each against the full BASIC.

## The disk collection run on it

144 disks, each started on the full BASIC with drive and looked at after 20 and 45 seconds; 55 run lines of BASIC, and those ran
on the small BASIC too.

| | disks |
|---|---|
| the same screen, or the same line with a moving screen | 29 |
| the same error at the same line | 14 |
| different | 12 |

The 12:

- 1 wanted `RUN` at MS-BASIC's fixed address `$73AC`, from its boot sector. That address was missing. It is there now, with the other
  ones games are known to enter: `$475A`, `$4EF8`, `$6CF3`, `$72D4` and `$72E9`. The program now starts, and stops at `FRE`.
- 2 stop at a word that is left out: `FRE` (1) and `ON STOP GOSUB` (1). With `FRE` let in, the first one runs on to line 170, the last line the full BASIC
  reaches.
- 1 is saved as text. The small BASIC cannot read that, and named a wrong line in the error; now it names none.
- 8 are not a fault of the small BASIC: they use MSX2 BIOS entries or video ports, or restart on the CF-3300 as well.

## `FRE`, `ON STOP GOSUB` and `STOP ON`

Joost, 2026-12-23: add them. Together 493 bytes; 93 are free. `FRE` is 77 of those. The rest is `ON STOP`, with the part that starts a
trap's handler and the one that ends it at `RETURN`: the first estimate (about 185) had left those out.

- The three disks that missed a word now get to the same line as on the full BASIC.
  One of them then runs machine code that ends differently on the two; why is not known.
- `FRE(0)` inside a larger sum does not count what that sum holds on the stack: `A-FRE(0)` differs by 16 bytes.
- The gate has 44 programs. Two press Ctrl+STOP: trapped twice and then a break after `STOP OFF`, and one held by `STOP STOP`.

## What else would fit

Measured before the seven words went in: what the ROM grows by when one more entry point is let in (assembled, not run).

| | bytes |
|---|---|
| `STRIG()` | 12 |
| `TIME=` | 33 |
| `CINT`, `CSNG`, `CDBL`, `FIX` | 33 |
| `SOUND` | 41 |
| `SPC`, `TAB` | 81 |
| `VARPTR` | 88 |
| `VDP()`, reading | 89 |
| `INSTR` (246 before its rewrite) | 164 |
| all of these together | 504 |

These are larger:

| | bytes |
|---|---|
| `SQR` | 355 |
| `EXP` | 638 |
| `LOG` | 705 |
| `DEF FN` and `FN` (991 before their rewrite) | 481 |
| `SIN`, `COS`, `TAN`, `ATN`, `RND` | 1,149 |
| `^` | 1,274 |
| all the maths functions and `^` | 2,481 |
| `INPUT` | 2,275 |
| `PLAY` | 2,471 |

`OPEN` and `FRE` have no figure yet.
