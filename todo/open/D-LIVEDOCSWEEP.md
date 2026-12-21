- [ ] **D-LIVEDOCSWEEP — Live docs, comments and guards describe the single tree, not the patch era**
      🎚️ TIER 2 — after D-ONETREE.
      🤖 **AUTONOMOUS** — mechanical, one area per commit, battery green each time.
      🧭 **JOOST 2026-12-21**: *"a clean tree that is usable and comprehensible in its current state is much more
        valuable then keeping around historic cruft."* Evidence, docs/archive/ and todo/done/ keep their words.
      Left over after D-ONETREE and the variants change (docs/variants.md):
      ✅ 1. The four retired-tooling pages moved to docs/archive/ (2026-12-21), links repointed.
      ✅ 2. `--expect-build` and the lean / repack build kinds are gone from diskbasic_acceptance (2026-12-21): the
         runner checks the machine names this tree's main ROM.
      ✅ 3a. "repack" wording in code and code comments (Makefile, basic/, sub/, tools/, tests/, probes/): rewritten
         2026-12-21. What is left there is deliberate: the installer's STALE list, check_knife_guard's pattern for
         older records, allowlist entries.
      3b. docs/spec-*.md, docs/decision-*.md, docs/handover-*.md: about 750 lines of "repack" in design records of
         finished arcs. Rather than rewrite them, decide per page: archive (a finished arc's record) or rewrite (a
         page a reader uses today). basic/PROVENANCE.md and sub/PROVENANCE.md are records and keep their words.
      5. Lean-only code paths still in probes: basic_probe_crunch.py's `--cart` mode and its repack/lean comments,
         basic_probe_linemax.py's LEAN-cart battery note. No lean cart can be built; remove the modes.
      6. Unit-test docstrings name basic/main-reloc.asm and rom_base=$2812 (tests/test_graphics.py, test_sound.py,
         test_input.py, test_mid_stmt.py, ...): since D-ONETREE step 5a every test assembles the merged main ROM.
      4. probes/lib/omsx_preflight.py: the textual XML read is justified by a stray `--` in the old installer's
         comment; the reason now is any third-party config, say so.
