- [x] **D-STARTUPREAD — Cut what every session reads first: LOOP-RESTART.md, the done archive, the agent's memory**
      🎚️ OTHER — efficiency of the working process (Joost 2026-12-05: the project has been "run loose" for too
      long; "time to tighten it up so it runs more efficient").
      ⏫ D-TIGHTEN rank 1.
      🤖 **AUTONOMOUS** — filed on Joost's go-ahead, 2026-12-05. Do this before the other tightening items: it is
      read every session, so every line cut pays back at once.
      On 2026-12-05 (recount, don't quote): evidence/LOOP-RESTART.md@a5bdd1314 is 3,430 lines and the loop prompt says to
      read it first; docs/archive/TODO-done.md is 41,383 lines; the agent's memory notes (outside the repo) are 647
      files, the index at its load limit plus an overflow index of about 65 KB.
      Plan: (1) LOOP-RESTART.md becomes a short restart page -- current state and the rulings still in force,
      each once, pointing at docs/roadmap.md and the items; superseded rulings and dated narrative go (git
      history keeps them); (2) docs/archive/TODO-done.md stays an archive but nothing reads it at startup, and the
      restart page does not send anyone there; (3) the memory notes are consolidated the same way: durable
      rules and how to apply them, no dated narrative, merged duplicates. Check after each step: a fresh session
      can restart from the page alone.
      ✅ **Steps 1 and 2 done 2026-12-05.** evidence/LOOP-RESTART.md@a5bdd1314 is 40 lines (was 3,430): where things live,
        what to pick, how a slice runs, the loop command. Its 222 rulings and lessons were inventoried first: 96
        already covered elsewhere, 29 already in their items, 47 stale, 24 superseded; the ones with no other home
        (T2/T5 measuring, only Joost reverses a ruling, the ROM-space rulings, C-BIOS rebases keep our patches,
        `PUT` past the last record) are now in docs/roadmap.md. Three citations of the old text are pinned to
        `scratchpad/LOOP-RESTART.md@3e58af1f3`. Nothing read at startup points at docs/archive/TODO-done.md.
      ✅ **Step 3 done 2026-12-05.** The memory index loaded every session went from 12.1 KB to 6.7 KB: one line per
        rule, today's rulings in, dropped links kept reachable through the overflow index; 59 finished-slice notes
        moved to an archive folder that is not loaded. Close when Joost has seen the restart page and the new loop
        command.
      🧭 **JOOST 2026-12-05:** "the order is right" (the restart page's What to pick). Closed.
