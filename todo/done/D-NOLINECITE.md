- [x] **D-NOLINECITE — CITE A FILE + LABEL OR HEADING, NEVER A LINE NUMBER; A GATE REFUSES NEW LINE CITATIONS**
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
      ✅ STEPS (1) AND (2) DONE 2026-12-05 (worktree branch, unmerged): `tools/check_line_citations.py` (`make line-citation-check`,
        in `precommit_bookkeeping` UNITS and the `run_gates.py` battery) REDs any `<file>.<ext>:<n>` / `.ext#L<n>` naming a
        tracked file outside scratchpad/, todo/history/, docs/archive/TODO-done.md and `NOT-A-CITATION` lines; 0 offenders. Every
        existing one was resolved AT THE COMMIT THAT LAST WROTE THE CITING LINE (git blame), not against today's file:
        ~1,400 became file + label / def / heading (or a TODO-done block title), ~500 are commit-pinned `path@<sha>:<n>`
        (the anchor is gone today, or the line was blank / label-less at that commit), ~30 name a file that is not in this
        repo (C-BIOS) and stay. ROM hashes identical before and after.
      ✅ BARE FRAGMENTS AND WRAPPED FILE NAMES DONE 2026-12-05 (worktree branch, unmerged): the gate now also REDs a
        wrapped file before the colon (`` `x.asm`:988 ``, `"x.py":34`, `[x.md](u):5`) and a bare `:<n>` of two or more  NOT-A-CITATION
        digits in markdown and in comment / docstring text of .py .asm .inc .sh .tcl and Makefile (a slice `[:12]`, a  NOT-A-CITATION
        time `12:34`, a dict `{a:12}`, `ERR 5:20`, a pinned `@sha:120` and a `NOT-A-CITATION` line stay green; 14 new
        selftest arms). Converted the same way, at the commit that last wrote the citing line (blame ignoring the step-2
        rewrite, following moves for todo/): about 48 wrapped-file citations in 9 files and about 245 bare fragments in
        55 .md files; roughly 160 became a label / def / heading, about 16 simply dropped the number because the label
        was already named beside it, about 75 are commit-pinned, 7 line-number discussions and 2 citations of files no
        longer in the tree carry `NOT-A-CITATION`, and ~14 refusals of the resolver were settled by hand. 11 code-comment
        sites (graphics, interp, str-engine, sysvars, strheap, three probes) were reworded to name the label or the
        thing. The line numbers in several of these docs were written from an uncommitted working copy, so the commit
        pin is the best the history can say for them, not a proof.
      ✅ PINS MUST RESOLVE (2026-12-05): a check over every `path@sha:n` found 59 of 599 broken -- bound to the wrong
        file (the line past the file's end at that commit; a bare line number bound to the citation before it) or a bare
        basename ambiguous at that sha (`arrays.asm`: basic/ and sub/). The gate now REDs a pin that is not a full path
        present at its sha with its lines inside the file; all were re-resolved (22 to a label, 18 re-pinned, 7 pinned
        to the commit without a number because the number came from an uncommitted copy, 5 C-BIOS / quoted lines
        marked `NOT-A-CITATION`).
      ✅ STEP (3) DONE 2026-12-05: `tools/check_todo_citations.py` deleted rather than trimmed -- the only citations it
        still verified sit in frozen records, and `TODO.md:<n>` is refused by the line-citation gate. Its prose selftest
        went with it (the DOCS tier drops selftest-check), and so did pick_gates' citation-renumber filter.
      ⚠️ WHAT NO GATE CAN SEE: a label that exists but is the WRONG one for the sentence. Samples after step 3: 13/15
        and 4/6 right, the rest coarse or a guess (closed items). Read a cited label before building on it.
      ✅ The TODO.md citations went with the TODO switch (2026-12-05: TODO.md a generated index, prose to
        docs/roadmap.md and todo/history/) -- the first slice of step (1). This item is everything else (code files, docs, `TODO-done.md`).
