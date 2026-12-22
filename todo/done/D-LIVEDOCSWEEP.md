- [x] **D-LIVEDOCSWEEP — Live docs, comments and guards describe the single tree, not the patch era**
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
      ✅ 3b. The two Phase-3 strategy pages, pure history, are in docs/archive/ (2026-12-22). The other design records (docs/spec-*.md,
         docs/decision-*.md) still say "repack"; each is split or archived when its feature is worked on, as Joost ruled 2026-12-08
         ([D-DOCSREF](../open/D-DOCSREF.md)). basic/PROVENANCE.md and sub/PROVENANCE.md are records and keep their words.
      ✅ 4, 5, 6. The preflight's reason for its textual XML read, the lean `--cart` mode of basic_probe_crunch.py, the lean notes of
         basic_probe_linemax.py and the unit tests' docstrings describe the one main ROM (2026-12-22).
