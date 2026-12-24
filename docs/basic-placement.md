# BASIC on every generation: where each part goes, and how big it may be

Joost, 2026-12-24: bring BASIC up to par with the reference, "also size wise", and "consider msx1, msx2, msx2+ and turbo-r
together now so we can make proper choices for placement and size". This page is the proposal for that. The measurements
are facts; **the targets are proposals, to be decided before code changes**.

## The room

| | MSX1 | MSX2 and up |
|---|---|---|
| Main ROM, BIOS and BASIC | 32 KB | 32 KB |
| Free for BASIC beside C-BIOS's BIOS | about 21.7 KB | about 21 KB (turbo R 20.5) |
| Sub-ROM | none | 16 KB, about 8 KB free beside C-BIOS's part |

Ours today is about 46 KB: 20.5 in the main ROM and 26 in a sub-ROM of our own, which no real MSX1 has.

## Where the references run each statement

[basic_where_probe.py](../evidence/basic_where_probe.py) runs 189 statements, in several screen modes, on a VG-8020 and on six machines
from MSX2 to turbo R: NMS 8250, HB-F900, FS-A1WX, FS-A1WSX, FS-A1GT, FS-A1ST. It notes which ROM is selected and which published sub-ROM entry is
reached ([results](../evidence/basic_where_probe.out)). The six agree, but for `KEY 1,"A"` and `MOTOR`, which are about the machine
and not about the place.

| What | MSX1 | MSX2, MSX2+, turbo R |
|---|---|---|
| Language: expressions, numbers, strings, variables, `FOR`, `GOSUB`, `READ`, `PRINT`, `PRINT USING`, traps | main | main |
| `PLAY`, `SOUND`, `STICK`, `STRIG`, `PDL`, `PAD`, `LOCATE`, `KEY OFF` | main | main |
| `PSET`, `POINT`, `LINE`, `CIRCLE`, `PAINT`, `DRAW` in SCREEN 2 | main | **main** |
| The same in SCREEN 3 | main | main, with the pixels by the sub-ROM's cursor calls (`$0091`-`$00C5`) |
| `PSET`, `LINE`, `PAINT` in SCREEN 5 and 8 | -- | sub-ROM: `$006D`, `$0075`, `$0069`; `POINT` by `$0095`, `DRAW` by `$0085` |
| `CIRCLE` in SCREEN 5 and 8 | -- | no published entry reached |
| `PUT SPRITE` | main | main in SCREEN 2 and 3; sub-ROM `$0151` in SCREEN 5 and 8 |
| `SPRITE$` | main | main |
| `COLOR`, `SCREEN`, `WIDTH` | main | sub-ROM: `$0155`, `$0159`, `$015D` |
| `VDP`, `BASE`, `VPOKE`, `VPEEK` | main | sub-ROM: `$0161`-`$0175` |
| `CLS`, `BEEP`, `KEY ON` | main | sub-ROM BIOS calls `$0115`, `$017D`, `$011D` |
| `SET ...`, `GET DATE`, `GET TIME`, `COPY` of pixels | -- | sub-ROM: `$0179`, `$01B1`, `$018D` |
| `SET SCROLL`, SCREEN 10 to 12 | -- | MSX2+ and turbo R: the same entries as `SET` and `SCREEN` |

What follows from it:

- **One BASIC for all four, in the main ROM.** The MSX2 moves about ten statements out of it, not the drawing. So the
  main ROM's size has to be solved for MSX1, and that solves most of it for the others.
- **The MSX2 difference is small and clear**: the statements with a sub-ROM entry. On MSX1 their code is in the main ROM; on the
  others the main ROM calls the entry, and the MSX2 statements come with it.
- **The MSX2+ and turbo R add no place of their own** in these rows. `CALL PAUSE`, `CALL PCMPLY` and the kanji statements are not measured.
- Our own sub-ROM has no counterpart on a real machine. It goes when the main ROM holds everything.

## The size of each part

Today's bytes are label spans ([basic_sizes.py](../evidence/basic_sizes.py), [output](../evidence/basic_sizes.out)). The targets add up to the
room on MSX1; how they are divided is an estimate, as no reference ROM was read.

| Part | Main | Our sub-ROM | Today | Target |
|---|---|---|---|---|
| Running a program: dispatch, `FOR`, `IF`, program store | 5,807 | 757 | 6,564 | 3,100 |
| Typing and listing: editor, tokeniser, `LIST`, keyword table | 272 | 5,053 | 5,325 | 2,800 |
| Expressions, variables, arrays, `DEF FN` | 3,557 | 303 | 3,860 | 2,300 |
| Strings and their storage | 2,040 | 2,807 | 4,847 | 1,600 |
| Numbers: arithmetic, conversion, `SIN` to `RND` | 2,407 | 2,826 | 5,233 | 3,300 |
| `PRINT`, `PRINT USING`, `INPUT`, `READ` | 1,577 | 1,771 | 3,348 | 1,500 |
| Drawing and sprites | 1,062 | 5,306 | 6,368 | 2,500 |
| Screen settings | 0 | 484 | 484 | 500 |
| `PLAY`, `SOUND`, `BEEP` | 147 | 2,395 | 2,542 | 1,000 |
| Files, tape and cartridge devices | 2,627 | 3,355 | 5,982 | 1,500 |
| Traps, error messages | 454 | 737 | 1,191 | 900 |
| Glue and the rest | | | about 850 | 300 |
| **Total** | | | **about 46,600** | **21,300** |

The disk statements' own work is in the disk ROM already; the main ROM has only their heads, which call the disk ROM's hooks. The disk ROM
is full, so nothing more goes there.

The pass by job of 2026-12-22 ([basic synergy](../evidence/loaderbasic_synergy.md)) estimated about 4 KB from sharing routines
as they are. The rest has to come from simpler designs per part, so each part starts with measuring how the reference does it.

## Speed

Joost, 2026-12-24: where ours is faster than the reference the lead may go if that saves room; it never becomes slower. The probe's cycle
counts are the reference's times, one run each and with the interrupts in them.

Slower than the VG-8020 already, by more than 5% (cycles, VG-8020 and ours): a filled `LINE` in SCREEN 3 (342,000 and 1,117,000), `PUT SPRITE`,
`FRE(0)`, `CLOSE`, `PAINT` in SCREEN 3, `ON INTERVAL`, `SPRITE$` in SCREEN 3, `MAXFILES`, `VDP(n)`.

## Order

Joost, 2026-12-24: the places before the shrinking.

1. **BASIC on an MSX2 machine**, still with our own sub-ROM next to C-BIOS's, so that every later choice is tested on both. A test
   machine; not shipped.
2. **The sub-ROM statements** to C-BIOS's sub-ROM on MSX2 and up, at the published entries, and the MSX2 statements with them.
3. **Smaller designs, one part at a time**, those furthest over target first: drawing, files and tape, running a program, strings,
   typing and listing.
4. Our own sub-ROM goes when it is empty.

## Open

- The aim on MSX1 is 32 KB. Whether a part that cannot reach its target may stay in a second ROM is decided when one gets stuck.
- The slot of our sub-ROM on MSX2 and up meanwhile: 3-0 holds C-BIOS's there.
