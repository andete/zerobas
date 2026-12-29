- [x] **D-KWPROVEN-2 — Error rows still missing for some BASIC words**
      🎚️ TIER 6 — every error.
      🤖 **AUTONOMOUS** — 125 of 160 words have a row for each error the original gives ([tier-status.md](../../docs/tier-status.md)). Left:
      1. A known error without an agreeing row (error number behind the word): `BSAVE` 2 and 13, `SAVE ,A` 2, `DATA` 6, `READ` 6, `END` 2, `CLS` 2, `CONT` 17, `MID$` 2, `TAN` 6. The rows of `RETURN` with a line number (2 and 8) exist but were not read. Not known: which of these are a difference and which only lack a row.
      2. No list of errors in [kwerrset.py](../../tools/kwerrset.py) yet: `RUN`, `RESUME`, `INPUT`, `PRINT`, `WIDTH`, `AUTO`, `LPRINT`, `LLIST`, `LFILES`, `CLOAD`, `REM`. The script types a program with `ON ERROR` and cannot read some of them; [basrun.py](../../probes/lib/basrun.py) may.
      ✅ **CLOSED 2026-12-30**: 117 wrong or impossible forms of the words named here give the same error on ours as on the six originals, each generation as its own; 71 of them are a check now ([word_errors.bas](../../probes/basic/answers/word_errors.bas)), the ones that end a program were typed by hand.
