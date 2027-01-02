# Jobs our BASIC does more than once (D-LOADERBASIC, 2026-12-22)

Design study of `basic/` and `sub/`: nothing was built, run or changed. Sizes come from the symbol
tables of the build at `1e0f49e29`.

**Counted** = bytes of today's code, which I read. **Estimate** = my judgement of what a shared
routine would save; no replacement was written or assembled.
"Loader" = the 23,995-byte set of [the loader study](loaderbasic_study.md).
"Full" = today's two ROMs, with the split between them kept.

## Result

| Loader set | Bytes | Kind |
|---|---|---|
| Today | 23,995 | counted |
| After the removals that need no redesign (study, section d) | about 21,750 | sizes counted, choice assumed |
| After the jobs below, overlaps removed | **about 17,000** (16,000 to 18,600) | estimate |
| Free at $4000-$7FFF | 16,315 | measured |
| Free including the pieces below $4000 | 20,330 (turbo R) to 21,779 (MSX1) | measured |

So the loader set probably fits with the low pieces, with about 1,700 bytes to spare at the bad end
of the range on a turbo R. **It does not fit 16,315 bytes on these figures**: about 700 bytes are
still missing, and only the good end of the range gets there.

This total replaces the study's 18,600; do not add the two sets of savings.

## The jobs, ranked by saving against risk

"Today" is counted, for the full BASIC. The savings are estimates.

| # | Job | Today | Loader saves | Full saves | Risk | Speed |
|---|---|---|---|---|---|---|
| 1 | Cut, copy and store a string | 2,500 | 1,300 | 450 | medium | loader: slower collection |
| 2 | Find, create and store into a variable | 1,970 | 800 | 450 | medium | LET faster |
| 3 | Numbers: text to number, number to integer, rounding | 1,820 + rounding | 890 | 270 | medium | even in the full BASIC |
| 4 | Read a macro string (PLAY and DRAW) | 1,550 | 0 | 750 | medium | PLAY variables slower |
| 5 | Find the handler for a word | 820 | 230 | 280 | low | faster for late entries |
| 6 | Report an error | 320 + 45 checks | 400 | 150 | high | slightly faster |
| 7 | One evaluator for numbers and strings | 690 | 240 | 310 | high | faster |
| 8 | FRE(0)'s depth, taken from job 7's stack | 964 | 0 | up to 900 | high | none |
| 9 | FOR / NEXT: one path | 810 | 330 | 0 | low | loader only: slower NEXT |
| 10 | Call main from the sub-ROM | 122 calls | 230 | 230 | low | none that matters |
| 11 | Sequences of float operations | 1,050 | 0 | 310 | low | under 1% (estimate) |
| 12 | Copy coordinates, read a screen cell | 580 | 0 | 240 | low | small, not per pixel |
| 13 | Lay out a number (PRINT USING) | 980 | 0 | 200 | medium | small |
| 14 | Take one item: READ, INPUT, INPUT# | 540 | 60 | 200 | medium | even |
| 15 | Expect a character | about 35 places | 70 | 120 | low | even |
| 16 | Program lines: find, walk, read line numbers | 610 | 0 | 180 | low | even |
| 17 | Text pointer in HL everywhere | 95 places | 120 | 150 | high | faster |
| 18 | Skip a token (three copies) | 256 | 74 | 0 | low | none |
| 19 | Stack frames: GOSUB, FOR, traps, FN | 500 | 50 | 90 | medium | even |
| 20 | Small ones | 230 | 74 | 140 | low | none |

Loader total: about 4,870, taken from 21,750. The full column adds up to about 5,400 with job 8 and
4,500 without it. Its rows overlap a little more (jobs 6, 7 and 17), so read it as **about 4 KB**.

**Outside the table and the totals: packed numbers** (two digits per byte, 8 bytes instead of 18), step 4
of Joost's order in D-ROMSIZE. Estimate: 400 for the loader, 900 to 1,400 for the full BASIC, of which
600 to 700 is constants (`evidence/romsize_report.md@a5bdd1314`). High risk: it replaces the float core, and it
overlaps jobs 3 and 11. With it the loader would be near 16,500, still not surely under 16,315.

## The jobs

**1. Strings.** Four things are each done several ways:
- *Copy a piece to a new string*: `she_snapshot`, `she_slice`, `she_slice_new`, `she_slice_ofs`,
  the tail of HEX$, and STR$. One routine serves all: source descriptor, start, length; allocate; read
  the source's address again, because a collection may have moved it; copy.
- *Store into a variable*: `sh_var_store` and `aeng_copy_str` are the same routine, apart from where
  the parameters and the error go. About 70 bytes, the easiest cut found.
- *HEX$, OCT$, BIN$*: 250 bytes; one builder with the shift as parameter is about 90.
- *Decide whether a copy is needed*: about 395 bytes in the main ROM, in seven routines.

The offset temporaries (127 bytes) protect an array element whose array moves during an expression.
In the callers I listed, only one can still create a scalar inside an expression: a USR routine that
calls the public PTRGET entry. So the guard can go only if that case is handled or ruled out. The
loader also drops the sorting garbage collector (about 400 of its 1,300). *Risk*: the copy rules exist to
keep peak string space equal to the VG-8020's.

**2. Variables.** Five changes:
- `var_str_type` walks a name only to learn if it is a string; `var_name_key` then walks it again and
  knows the same.
- LET holds a scalar's address, but READ, INPUT and FOR hold its name and look it up again. If a
  target is always an address, half of `tgt_*` and `var_store_fac` goes.
- `ary_snapshot_offset` and its partners guard against the same move as in job 1.
- Scalar and array creation share the work of making room (485 bytes).
- Type code 3 for strings removes `elsize_from_type` and its conversions. **Joost already ruled this
  on 2026-10-27** ("Merge to reference codes").

*Limit*: the main ROM's fast lookup must stay, because the other copy is behind a ROM switch. In one ROM
one lookup serves both.

**3. Numbers.** `nx_pki` and `domain_convert_core` both turn a packed number into an integer
(350 bytes). One loop that also says "exact or not" is about 130, and serves FOR and array indexes at
today's speed. Rounding to 6 and to 14 digits are two copies of one routine (saves 70). For the loader,
VAL builds a program token and then decodes it (1,112 bytes with the reader); reading straight into the
number saves about 420 (soft: an earlier pass over the same code gave 170). It also drops the fast integer paths (190).

**4. PLAY and DRAW.** For `=name;` and `X`, DRAW hands the text to the normal evaluator and continues.
PLAY has its own name parser, variable finder, array indexing and number conversion: 955 bytes. PLAY can
use DRAW's method, since it already stops and resumes when its queue is full. The published system
variables name one macro pointer and length, which suggests one shared reader in the reference.
*Limit*: DRAW is in page 0 of the sub-ROM and PLAY in page 1, so sharing the reader itself needs a move.
*Risk*: PLAY's error codes for bad names and subscripts are measured and must stay.

**5. Handlers.** The evaluator finds functions by up to about 25 compares in a row (507 bytes in the
main ROM, 314 in sub-ROM dispatchers). Tables with one lookup routine replace them.

**6. Errors.** Many faults are recorded and raised later. That needs 45 checks, two code
translation tables, and a status byte in every string routine. Raising at once deletes them. Together
with the parameter block for string calls (198 bytes) this is worth about 400 in one ROM. It is
the open study D-DEFERRSTUDY, whose decision is Joost's. In two ROMs the gain is smaller.

**7. One evaluator.** An operand that is not a plain variable is tried as a string first and then again
as a number, at 10 places. USR even needs a cache so that it does not run twice. One evaluator that
returns a value and its type removes this. The published FRMEVL entry works that way. Our
measurement in D-STRPTRDAC shows the reference leaves the string result at DAC+2, in the same cell as a
number. *Risk*: the largest behaviour surface in this list.

**8. FRE(0).** 964 bytes read the statement again to work out how deep the reference's stack would be.
The costs are measured (`(` 6, operator 8 plus the left operand's width). If job 7's evaluator pushes
frames of those sizes, FRE(0) can read the stack pointer. I have not checked that our evaluator can meet
every size, so the saving is all or nothing.

**9. FOR / NEXT.** Three speed variants, plus the slow path that covers every case. The loader keeps the
slow path. The full BASIC keeps all, because the charter includes speed.

**10. Sub-ROM to main.** Each of 122 calls is 7 bytes. With the address after the call it is 5.
In one ROM the loader's 57 calls become 3 bytes each. The study's 550 did not count these.

**11. Float functions.** SQR, SIN, EXP, LOG, ATN and power are lists of calls such as "copy X to A,
multiply, unpack". One byte per step saves 438 before the small interpreter, about 310 after it.

**12. Graphics.** 52 "copy one word" pairs, 26 of them in twos; four copies of "read pattern and
colour".

**13. PRINT USING** (723 bytes) takes the text PRINT would show, undoes its exponent form, and rounds
the characters again. Working from the digits avoids that.

**14. Reading items.** READ, INPUT and INPUT# each split items and handle quotes. One routine with a
"get next character" pointer serves them; INPUT already has one (`ARL_GETBYTE`).

**15. Expect a character.** `cp`, `jp nz`, `inc hl` becomes a call plus the character. The BIOS
has this at $0008 (SYNCHR), but its error path prints by itself, so it needs work before BASIC can use it.

**16. Program lines.** The line editor has four search loops and four argument readers of its own.

**17. HL.** The evaluator keeps its place in IX, statements in HL: 39 conversions, and longer, slower
instructions. Only worth doing with job 7.

**18. Skipping a token.** One copy per ROM area. Only one ROM removes them.

**19. Stack frames.** FN's frame code moves the machine stack just as `ctl_alloc` does.

**20. Small.** A graphics self-test in the shipped ROM (74; a probe uses it), a second tape-name reader
(35), ten statements that only call a hook (35), and device names compared one by one (30, uncertain).

RAM: none of these designs needs a new cell. Several free some, such as the USR cache.

## What limits sharing today

There are four areas that cannot call each other cheaply: main, sub-ROM page 0, sub-ROM page 1, and
main's page 1 while a page-1 tenant runs. That is why jobs 2, 4, 6 and 18 save less in the full BASIC.
Code in one ROM for the loader removes the limit for that code only.

## Earlier work on these routines

- `spec-basic-dupspan.md`, `spec-basic-dupspan2.md`: merging byte-identical code. Its first estimates
  were too high (403 on paper, 122 shipped). My estimates deserve the same caution.
- `spec-basic-ngram3.md`: `relink` was left out because its flags were not measured.
- `spec-basic-arrays-slice4b-scalar-reloc.md` 13a: the crash that the array offsets fixed,
  `A(0)=VARPTR(B)` with B unset.
- `spec-basic-arrays-slice4a-string-heap.md`: the sorting collector was signed off.
- `spec-basic-frelive.md`: Joost's ruling that FRE(0) matches in every expression, and why no counter
  was put in the evaluator.
- D-LOOPPROF: the FOR and NEXT speed work.
- Open items touched: D-DEFERRSTUDY, D-STRPTRDAC, D-VARLAYOUT, D-ROMSIZE, and the type-code merge
  `X-THE-TWO-TYPE-CODE-NAMESPACES-SHOULD`.

## Measurements needed

1. Peak string space, both machines, for LEFT$, MID$ and concatenation of variables and array elements
   in a small `CLEAR` (job 1).
2. That no array moves during an expression: a test that watches ARYTAB (jobs 1 and 2).
3. Order of errors when a target is new and the right side fails (jobs 2 and 6).
4. The array entry's header on the VG-8020; the scalar's is measured (job 2, D-VARLAYOUT).
5. FRE(0) costs not measured yet: string comparisons, later arguments of MID$, INSTR and STRING$,
   and other statements (job 8).
6. PLAY and DRAW: which names, spaces and subscripts each accepts after `=` (job 4).
7. Time per NEXT, array index and LET, before and after (jobs 2, 3 and 9).

## Decisions for Joost

1. Raise errors at once instead of later (job 6)?
2. One evaluator (job 7)? It is the riskiest change and opens job 8.
3. May the loader be slower than the full BASIC? The total assumes a plain garbage collector, no fast NEXT
   and no fast integer arithmetic. We measured the VG-8020's collection at 760 ticks for 400 strings
   and ours at 2.
4. Packed numbers: when, and also for the loader?
5. Is room below $4000 acceptable for step 1? On these figures 16 KB alone is not reached.

## How sure, and what is not covered

- The sizes today are counted. Every saving is an estimate; none was tried.
- The loader range is my judgement: about two thirds of the savings, to about 1.2 times.
- Best supported: the double string store, the radix functions, the double name parse, the handler
  chains, the sub-ROM calls. Least: jobs 6, 7, 8 and 17.
- Not read, or only in part: the tokeniser and LIST's expander, SCREEN / WIDTH / KEY, the error texts, the tail of LOAD / SAVE, the key strip, the PRINT USING format scanner, the
  printer and GRP: devices, and BLOAD. About 2.5 KB of the loader set is in such files.
- The disk ROM and C-BIOS were not examined. C-BIOS has its own MAPXYC, SETC and READC, which our
  graphics do not use; whether they could serve was not studied.

Scripts: `count.py` (sizes per job), `pat.py` (repeated patterns), `c.py` (listing).
