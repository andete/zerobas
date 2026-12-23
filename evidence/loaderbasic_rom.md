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
  without tape, `KEY ON/OFF`, `SCREEN`'s sprite size, and the 11 fixed addresses at which our disk ROM enters BASIC.

## Size

| | bytes |
|---|---|
| computed for the same set | 16,123 |
| first assembly, tape and second-ROM code still in | 16,696 |
| first ROM that ran, no disk | 15,931 |
| now, with the fixed addresses for a disk ROM | 15,265 |
| room at $4000 | 16,384 |

The computed figure missed 778 B: start-up code, joints and the sprite size of `SCREEN`. The hand-written pieces and the direct calls
gave more than that back. The last step came from choosing the routines by what is reached instead of from a list: 70 were not needed.

## What it does

The machine is the C-BIOS MSX1 image without BASIC, with this ROM in the empty 16 KB at $4000. It calls published BIOS entries only.
`make loader-acceptance` runs each test program on this machine and on the full BASIC and compares the two screens.

- 18 of 18 programs in a cartridge give the same screen, apart from the two intended differences: `Error 14` for a message, and no prompt after a
  program ends. They cover variables of all types, arrays, strings, `FOR`, `GOSUB`, `ON`, `IF`, `READ`, `ON ERROR`, `RESUME`, `USR`,
  `POKE`, `VPOKE`, `SCREEN`, `COLOR`, `WIDTH`, `LOCATE`, `KEY`, `CLEAR`, `MAXFILES`, `BEEP`, and nine errors.
- 9 of 9 disks give the same screen with our disk ROM: `AUTOEXEC.BAS`, `RUN "name"`, `LOAD` with `,R`, `BLOAD` alone, with `,R`, `,S`
  and an offset, a missing file, and a list of files from `DATA`.
- A statement that is left out (`PLAY`) and an operator that is (`^`) give error 2.
- Not tested: another disk ROM than ours, and real loader disks.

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

## What else would fit

What the ROM grows by when one more entry point is let in (made with the same tool, assembled, not run):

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
