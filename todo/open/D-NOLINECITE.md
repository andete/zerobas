- [ ] **D-NOLINECITE — CITE A FILE + LABEL OR HEADING, NEVER A LINE NUMBER; A GATE REFUSES NEW LINE CITATIONS**
      🎚️ APPARATUS — every line citation rots on the next edit above it, and each rot costs a fix cycle
      (`check_todo_citations.py --fix` exists only because of this).
      🤖 AUTONOMOUS — the rule is ruled; the conversion is mechanical and may go to a Sonnet agent in a worktree,
      verified here (a converted citation must resolve: the label exists in that file, the heading in that page).
      🧭 **JOOST 2026-12-05:** "any line citation is a recipe for breakage" -- then "yes" to filing this item.
      📏 MEASURED 2026-12-05 (`git grep -oE "<file>.(asm|inc|py|md):[0-9]+"`, tracked files): docs/ 2191,
      disk/ 256, probes/ 113, todo/ 99, tools/ 42, basic/ 41, sub/ 2 -- about 2,700. Recount, do not quote.
      ➡️ THE RULE: a citation names a file and a STABLE ANCHOR -- an asm/inc LABEL, a Python def/class, a markdown
        heading, a todo item ID. Never `:<line>`.
      ➡️ STEPS: (1) the gate: a check that refuses a NEW line citation in tracked docs/ todo/ tools/ probes/ and
        the ROM sources (scratchpad/ evidence is a record and is exempt), wired into the pre-commit pass;
        (2) convert the existing ones per directory, each to the nearest enclosing label / def / heading, with a
        resolver that refuses an anchor it cannot find; (3) retire `check_todo_citations.py --fix`.
      ✅ The TODO.md citations went with the TODO switch (2026-12-05: TODO.md a generated index, prose to
        docs/roadmap.md and todo/history/): `check_todo_citations.py` now REDs any `TODO.md:<n>` outside scratchpad/
        -- the first slice of step (1). This item is everything else (code files, docs, `TODO-done.md`).
