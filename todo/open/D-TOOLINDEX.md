- [ ] **D-TOOLINDEX — A generated index of tools/: one line each, who runs it, when to use it**
      🎚️ OTHER — the apparatus is undocumented as a whole (Joost 2026-12-05: "do we even know which tools we have
      and when to use them?").
      ⏫ D-TIGHTEN rank 5.
      🤖 **AUTONOMOUS** — filed on Joost's go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 107 top-level tools/*.py; 82 run by make or the gates, 21 only by
      another tool, 4 by hand and named only in docs, 0 by nothing. docs/dev-workflow.md names one tool.
      Plan: a generated page (like TODO.md): each tool's docstring first line, how it is run (make target /
      called by / by hand), grouped as build, gates, run-by-hand, helpers. A check refuses a tool without a
      one-line description and an index that is out of date. Do this first: D-SCRIPTCULL and D-TOOLSET need the
      map.
