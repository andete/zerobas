- [ ] **D-TOOLSET — A small set of reusable tools and libraries instead of a new script per question**
      🎚️ OTHER — the apparatus (Joost 2026-12-05: "we should really try to get to a small set of usable tools or
      utility libraries that can get used again and again").
      ⏫ D-TIGHTEN rank 5.
      🤖 **AUTONOMOUS** — the direction is Joost's; each consolidation step is a normal slice.
      Today a question gets a new script: ~700 probes and ~270 knives, much of it repeated setup (boot a machine,
      type a program, read the screen, plant a byte, compare two machines). probes/lib/ (21 modules: omsx_repl,
      omsx_run, probe_report, probe_sides, rigfw, ...) is the start of a library but is not what new scripts reach
      for first.
      Plan: (1) from D-TOOLINDEX and D-SCRIPTCULL, list the recurring jobs (run BASIC on both references and
      zerobas and diff; knife a ROM site and confirm the build changed; profile T-states; read work-area RAM);
      (2) one library entry or one command-line tool per job, documented in the index; (3) new probes and knives
      are written against it -- a new script that repeats library setup is the thing to fix; (4) existing
      callers move over as they are touched (gradual).
