# The loader BASIC's size after the rewrites (D-LOADERBASIC, 2026-12-23)

**Answer.** The same assumed set of statements and functions as in
[`loaderbasic_study.md`](loaderbasic_study.md) now takes about **17.1 KB** in one ROM. On
2026-12-22 it was about 21.75 KB at the same stage. C-BIOS has 16,315 bytes free at
$4000-$7FFF, and 20,330 or more with the pieces below $4000. So it fits with those pieces,
about 3 KB to spare, and is about 0.8 KB too large for $4000-$7FFF alone.

| Step, each on top of the one before | Bytes |
|---|---|
| Our code for the set, filler in front of fixed addresses taken off | 20,047 |
| One ROM: no calls between ROMs, no second copies | 19,527 |
| Without `INSTR`, the `MID$` statement and `FRE` in the string tenant | 19,219 |
| Without traps, printer and GRP: | 18,624 |
| Errors by number instead of text (the 60 bytes to print one come back below) | 17,954 |
| Without `BASE` and `VARPTR` | 17,304 |
| Less 218 bytes of filler the count missed, plus the 60 | **about 17,150** |

Where the 20,047 are, beside the study's figures. The study's still hold some filler, so
the differences are a little too large:

| Job | 2026-12-22 | 2026-12-23 |
|---|---|---|
| Strings | 4,440 | 3,317 |
| Program flow | 3,898 | 4,049 |
| Numbers | 3,086 | 3,061 |
| Variables and arrays | 2,522 | 1,149 |
| Files and BLOAD | 2,260 | 2,083 |
| Expressions | 1,576 | 1,289 |
| Screen, sprites, VDP | 1,442 | 1,117 |
| Traps, printer, GRP:, key strip, BEEP | 778 | 777 |
| Error texts | 673 | 673 |
| Rest | 3,320 | 2,532 |

What the figures show:

- Numbers did not shrink here, although the number code as a whole lost 2.5 KB: that came out
  of `SIN`, `SQR` and the other functions a loader does not have.
- Program flow is now the largest job, and the only one no rewrite has gone through.

How sure they are:

- The method is the study's: follow every call from the chosen handlers through our own
  symbols and sources, then add what two test programs were seen to enter (816 bytes of the
  disk-loading path). Functions are found through `ev_optab`, which replaced the compare
  chains the study's script read. One false path, from arrays into `ON INTERVAL`, was cut by hand.
- The set itself is still an assumption. The disk collection has not been counted.
- "One ROM" is computed, not built.
