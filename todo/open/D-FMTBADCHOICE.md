- [ ] **D-FMTBADCHOICE — FORMAT's choice question ignores a key outside the list; the CF-3300 ends with an error**
      (Found 2026-12-18 by the companion DOS's FORMAT script.)
      🎚️ TIER 3 — FORMAT A: then `9` (the list has 2 to 4 entries): the CF-3300 echoes `9` and COMMAND prints
        "Bad parameter" after the key prompt. Ours doesn't echo, keeps waiting, and takes the next key as the choice,
        so the format goes ahead on a key the user didn't mean as one.
      🤖 **AUTONOMOUS** — measure on the CF-3300 first.
      ➡️ NEXT: measure on the CF-3300 under MSX-DOS (the fmtdos harness): the echo, the error code the $4025 entry
        returns for an out-of-range key (COMMAND turns it into "Bad parameter"), and whether "Strike a key" still
        comes first. Then the same from BASIC's CALL FORMAT. Then fix in the choice loop (fmt_dlg).
