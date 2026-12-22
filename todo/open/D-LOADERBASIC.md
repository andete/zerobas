- [ ] **D-LOADERBASIC — Study: a small BASIC inside C-BIOS's own main ROM, grown in steps from there**
      🎚️ TIER 2 — a study: no code changes; what it finds goes to Joost before anything is built.
      🤖 **AUTONOMOUS** — the study only (sizes of our own code, and which statements programs use).
      🧭 **JOOST 2026-12-22**: "How could we slowly and space efficiently introduce basic to C-BIOS?", and on a first step that runs
        saved programs: "If step one does not fit in 16k I'd be highly dissapointed knowing that bios+basic fits in 32k on a real
        system". His ruling that BASIC is not ready for C-BIOS stands: it is built and judged in zerobas first.
      The room: C-BIOS's main ROM has all of $4000-$7FFF free on every generation (16 KB), and 4 to 5 KB in pieces below it.
      The route: (1) run saved programs, no new ROM; (2) the prompt; (3) the whole language with an optional second ROM;
        (4) the MSX2 statements. One source, smaller builds of it. What a loader needs goes in the main ROM, the rest in the second.
      📏 2026-12-22, label spans per source file in today's ROMs (approximate): BASIC is about 22 KB in the main ROM and 32 KB in the
        sub-ROM. The largest: graphics 5.9 KB, float and its functions 7.9 KB, strings and heap 5.0 KB, PLAY's parser 2.5 KB.
      ➡️ The study: (a) which statements and functions the disk collection's BASIC programs run on the way to starting (names and counts
        only, no listing; the collection's place is never written here); (b) the bytes each needs with everything it calls, from our
        symbols; (c) what of that is glue between ROMs or a second copy, and falls away when it lives in one ROM; (d) the answer: does
        step 1 fit in 16 KB, and if not, which routines are larger than the job needs.
