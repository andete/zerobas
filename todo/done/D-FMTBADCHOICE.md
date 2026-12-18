- [x] **D-FMTBADCHOICE — FORMAT's choice question ignores a key outside the list; the CF-3300 ends with an error**
      (Found 2026-12-18 by the companion DOS's FORMAT script.)
      🎚️ TIER 3 — FORMAT A: then `9` (the list has 2 to 4 entries): the CF-3300 echoes `9` and COMMAND prints
        "Bad parameter" after the key prompt. Ours doesn't echo, keeps waiting, and takes the next key as the choice,
        so the format goes ahead on a key the user didn't mean as one.
      🤖 **AUTONOMOUS** — measure on the CF-3300 first.
      ➡️ NEXT: measure on the CF-3300 under MSX-DOS (the fmtdos harness): the echo, the error code the $4025 entry
        returns for an out-of-range key (COMMAND turns it into "Bad parameter"), and whether "Strike a key" still
        comes first. Then the same from BASIC's CALL FORMAT. Then fix in the choice loop (fmt_dlg).
      📏 **MEASURED (2026-12-18):** [AE_fmtbad.out](../../evidence/AE_fmtbad.out) (MSX-DOS),
        [AE_fmtbadbas.out](../../evidence/AE_fmtbadbas.out) (CALL FORMAT). The CF-3300 takes any digit 1..9, echoes it,
        prints "Strike a key when ready", waits for the key, then prints "Bad parameter" itself and returns A = 0
        with no carry (the same as after a format that worked). Letters, `0`, `:`, ESC and RETURN are ignored. BASIC
        does the same and ends at `Ok`.
      ✅ **KEYS FIXED (2026-12-18), 0 B:** fd_choice takes 1..9; dskfmt_body's own bad-parameter answer (carry, 12)
        stops the format, and COMMAND and BASIC pass it over silently. The next key is no longer taken as a choice.
      ➡️ LEFT: the "Bad parameter" line itself, about 23 B (the text and a branch on code 12), which the disk ROM
        doesn't have free. Ask Joost whether a missing message line counts as wording (his 2026-11-10 ruling) or
        needs the carve.
      ✅ **DONE (2026-12-18):** Joost: the missing "Bad parameter" line is an acceptable difference; no carve for it.
