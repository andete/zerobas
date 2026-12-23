# The small BASIC as a real ROM, 2026-12-23

A prototype: one ROM at $4000 with only the statements a loader program is assumed to use, made from the same source files as the
full BASIC. Until now its size was computed from routine lengths; this is an assembled ROM that runs.

## How it is made

- A script reads the main ROM's and the sub-ROM's sources with their build switches applied, 3,493 routines, and checks their order
  against the symbol files of the real build.
- It keeps the routines the chosen statements reach, and writes one assembly file.
- A call from one ROM to the other becomes a direct call. A routine that is only a jump disappears.
- A statement or function that is left out gives error 2. Errors are printed as a number.
- About 30 short pieces are written by hand: the start-up without a second ROM, `LOAD` and `BLOAD` without tape, `KEY ON/OFF`,
  `SCREEN`'s sprite size.

## Size

| | bytes |
|---|---|
| computed for the same set | 16,123 |
| first assembly, tape and second-ROM code still in | 16,696 |
| now | 15,931 |
| room at $4000 | 16,384 |

The computed figure missed 778 B: start-up code, joints and the sprite size of `SCREEN`. The hand-written pieces and the direct calls
gave more than that back.

## What it does

The machine is the C-BIOS MSX1 image without BASIC, with this ROM in the empty 16 KB at $4000. It calls published BIOS entries only.
Each test program is a BASIC cartridge, run on this machine and on the full BASIC; the two screens are compared.

- 18 of 18 programs give the same screen, apart from the two intended differences: `Error 14` for a message, and no prompt after a
  program ends. They cover variables of all types, arrays, strings, `FOR`, `GOSUB`, `ON`, `IF`, `READ`, `ON ERROR`, `RESUME`, `USR`,
  `POKE`, `VPOKE`, `SCREEN`, `COLOR`, `WIDTH`, `LOCATE`, `KEY`, `CLEAR`, `MAXFILES`, `BEEP`, and nine errors.
- `LOAD`, `RUN "name"` and `BLOAD` are in the ROM but not tested: they need a disk ROM, which enters BASIC at fixed addresses.

Ticks for a loop, full BASIC / small BASIC (`TIME`, one run each):

| loop | full | small |
|---|---|---|
| 2000 `FOR`/`NEXT` | 44 | 42 |
| 500 `A=B+1` | 65 | 64 |
| 500 `GOSUB` | 49 | 48 |
| 500 `POKE` | 31 | 30 |
| 500 `VPOKE` | 33 | 32 |
| 300 `MID$` | 47 | 46 |
| 300 `VAL("&H1F")` | 47 | 41 |
| 200 `LOCATE`, `PRINT` | 56 | 54 |
