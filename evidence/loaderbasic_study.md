# Does a loader BASIC fit C-BIOS's empty 16 KB? (D-LOADERBASIC, 2026-12-22)

**Answer.** Not by moving our present code: the statements and functions a loader needs
take **24.0 KB** (23,995 bytes) of it. C-BIOS has 16,315 bytes free at $4000-$7FFF and
4.0 to 5.5 KB of pieces below that.

| Step | Bytes left | Kind |
|---|---|---|
| Today's code for the chosen set | 23,995 | computed from our symbols |
| Without the parts one ROM or a loader does not need | about 21,750 | sizes computed, choice assumed |
| With strings, numbers, variables and flow rewritten smaller | about 18,600 | estimate |
| Room: $4000-$7FFF plus the low pieces | 20,330 (turbo R) to 21,779 (MSX1) | measured |
| Room: $4000-$7FFF alone | 16,315 | measured |

So step 1 is expected to fit with the pieces below $4000, after a rewrite of four areas.
For 16 KB alone, another 2.3 KB must go, and nothing here shows where from. The full
reference BASIC is about 22.4 KB (`evidence/romsize_report.md@a5bdd1314`), so the target is
reasonable; our code is what is large.

## (a) What the programs use

**The disk collection was not measured.** `DISKCORPUS_DIR` is not set in this session, and
the location was not searched for. The set below is therefore my assumption.
The counter is ready; it prints totals only:

    DISKCORPUS_DIR=... python3 scratch/loaderbasic/corpus.py 60

- **Check:** on a 5-line program with known contents, every statement count was right
  (FOR 1, NEXT 3, LET 3, POKE 1, PRINT 1, GOSUB 1, RETURN 1, END 1), and so were PEEK and
  CHR$. It also worked on a disk image made from our own loader program.
- **Run instead:** our 52 programs in `probes/programs/`, 60 s of machine time each, all 52 ran.
  They are test programs, not loaders, so their counts do not say what loaders need.
- **What the count misses:** anything after a loader leaves BASIC, branches not taken, and
  programs waiting for a key (only one Return is pressed, at 9 s, for the date question).
  INT, VAL, LEN, ASC, ABS and CDBL appear under two names in the raw output. A word printed
  as `A/B()` is the function whose token the statement shares.

## (b) Cost per keyword

"Alone" is what the keyword adds to the bare core (15,062 bytes: statement loop, LET,
expressions, variables, strings, errors). "Last" is what is saved by leaving only that
keyword out of the full set; it is small when others share the code. "Own" is how many of
our 52 programs ran it.

| Keyword | Own | Alone | Last | | Keyword | Own | Alone | Last |
|---|---|---|---|---|---|---|---|---|
| NEXT | 33 | 877 | 620 | | BASE | 1 | 831 | 343 |
| READ | 20 | 600 | 530 | | USR | 0 | 280 | 278 |
| PRINT | 16 | 817 | 493 | | INT | 6 | 144 | 134 |
| LOCATE | 2 | 337 | 296 | | STR$ | 3 | 502 | 119 |
| SCREEN | 17 | 548 | 252 | | VARPTR | 0 | 630 | 104 |
| CLEAR | 17 | 321 | 170 | | INKEY$ | 0 | 117 | 87 |
| RETURN | 9 | 390 | 168 | | MID$ | 9 | 270 | 78 |
| ON | 17 | 544 | 161 | | STRING$ | 7 | 234 | 69 |
| BLOAD | 0 | 419 | 160 | | SGN | 0 | 53 | 40 |
| RUN | 52 | 661 | 105 | | ABS | 3 | 44 | 34 |
| ERROR | 0 | 56 | 97 | | VAL | 3 | 121 | 30 |
| BEEP | 0 | 93 | 93 | | RIGHT$ | 1 | 227 | 26 |
| CLOSE | 2 | 202 | 91 | | HEX$ | 0 | 185 | 25 |
| IF | 31 | 388 | 87 | | ASC | 2 | 119 | 24 |
| STOP | 0 | 83 | 82 | | CHR$ | 11 | 184 | 23 |
| WIDTH | 19 | 303 | 75 | | LEFT$ | 3 | 223 | 22 |
| DEF USR | 5 (all DEF) | 59 | 56 | | VPEEK | 6 | 47 | 21 |
| RESUME | 1 | 277 | 51 | | INP | 0 | 8 | 12 |
| LOAD | 0 | 312 | 49 | | LEN | 6 | 101 | 10 |
| RESTORE | 5 | 228 | 43 | | PEEK | 0 | 0 | 8 |
| DIM | 29 | 41 | 41 | | TIME, ERL | 2, 0 | 19 | 5 |

Also in the set, at 28 bytes or less each when left out: DATA, VPOKE, POKE, CLS, OUT, END,
GOSUB, GOTO, FOR, COLOR, KEY, DEFINT and its three relatives, MAXFILES, REM, ELSE, ERR, SPACE$.
LET is part of the core.

**Not in the set**, with what each would add: INPUT or LINE INPUT 2,400, FRE 1,240, RND 460,
OPEN 400, PUT SPRITE 240, PSET 180, INSTR 120, SOUND 41. RND is the one most likely to be missed.

Where the 23,995 bytes are, and how much of each was entered when I ran a typical loader
(25 statement kinds, two BLOADs) and a wider program:

| Job | Needed | Entered, both | Entered, loader |
|---|---|---|---|
| Strings | 4,440 | 2,539 | 1,481 |
| Program flow: dispatch, FOR, GOSUB, IF, READ, RUN | 3,898 | 2,326 | 1,624 |
| Numbers | 3,086 | 2,346 | 814 |
| Variables and arrays | 2,522 | 1,738 | 813 |
| Files and BLOAD | 2,260 | 1,436 | 1,109 |
| Expressions | 1,576 | 1,241 | 940 |
| Screen, sprites, VDP | 1,442 | 961 | 688 |
| Traps, printer, GRP:, key strip, BEEP | 778 | 147 | 44 |
| Error texts | 673 | 0 | 0 |
| Rest: PRINT, USR, CLEAR, start-up | 3,320 | 2,212 | 1,524 |
| **Total** | **23,995** | **14,946** | **9,037** |

## (c) What disappears in one ROM

About **550 bytes**: 435 of calls between the ROMs, 24 of table rows, and 89 for the second
copy of the token skipper. This is a small part of the problem. The 3.5 to 4 KB of
duplication in the size report is mostly in code a loader does not use.

## (d) Which routines are larger than the job needs

Removable without a new design (computed sizes, overlap taken off, about 2,250 together):

- **Calls between ROMs and the second copy:** 550.
- **Error texts:** 673 becomes "Error 11 in 100", about 60 bytes. Saves 610.
- **Traps, printer, GRP: and key strip:** saves about 700, keeping BEEP.
- **BASE and VARPTR:** saves 447, if loaders do not use them.

Needing a smaller design (my estimates, about 3,150 together):

| Area | Today | Smaller design | Saves |
|---|---|---|---|
| Strings | 4,440 | One simple garbage collector instead of the 866-byte one (550); one routine that cuts a piece of a string, used by LEFT$, RIGHT$, MID$ and assignment (800) | 1,350 |
| Numbers | 3,086 | One general add/multiply path without the fast variants; packed digits | 650 |
| Variables, arrays | 2,522 | One lookup for scalars, arrays and the fixed PTRGET entry, instead of a fast and a general one | 600 |
| Program flow | 3,898 | One stack-frame routine for FOR and GOSUB; READ through the normal assignment | 550 |

The fast variants exist for speed, so the smaller versions will be slower. That matters
little for a loader, but it would matter for step 3 (the full language).

A cross-check on 16 KB: at the reference's density (22.4 KB against our 48.5 KB for the
same language) this set would be about 11 KB. That is a ratio, not a design.

## How sure the figures are

- **23,995 is an upper estimate for the set.** It follows every call in our code, including
  some that cannot happen in a loader. I cut 8 false links at fixed addresses by rule, and by
  hand the paths to the prompt, tokeniser, line editor, tape and drawing. If one of those cuts
  is wrong, the figure is too low by that routine.
- **14,946 is a lower figure** for the same code: labels actually entered by two programs,
  tokeniser excluded. The loader entered 789 bytes of disk-loading code that the call graph
  had missed; they are included in the 23,995.
- **Second method:** all labels add up to the ROM totals (32,762 and 32,752). Files used for at
  least half add up to 22,459 bytes whole, of which the set uses 20,074; 3,132 more come from
  files used for less than half. Together 23,206, the total before the disk-loading code.
- **Room below $4000** is in pieces (largest 1,907 bytes), so some is lost at the edges. MSX2
  has about 4,300 bytes there, turbo R 4,015, MSX1 5,464.
- **Not included:** what the disk ROM needs from BASIC beyond this path, and starting a BASIC
  cartridge, which was not run.

Not done: the collection count, and any trial of the smaller designs. The estimates could be
tested first on strings, the largest area.

Scripts, in `scratch/loaderbasic/`: `marg.py` (cost per keyword), `w3.py` (jobs, glue),
`t3.py` (the two programs), `own.py` (the 52 programs), `corpus.py` (the collection).
