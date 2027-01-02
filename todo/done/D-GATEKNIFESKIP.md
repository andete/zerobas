- [x] **D-GATEKNIFESKIP — A DOCS / PROBE-ONLY GATE RE-PINS THE KNIVES AND RUNS THE WHOLE UNIT SUITE: ~15-20 MIN FOR A STATIC**
      🎚️ TIER 2 — reasonable time (the gate's own wall time; filed 2026-11-17 at Joost's request).
      🤖 **AUTONOMOUS** — measured on the STATIC gate of 9152f845, a commit whose only delta from a FULL-green tree was
      the generated docs/tier-status.md:
      - tools/gate_wt.py re-ran the keyword knives (128 s + 78 s) and the tape corpus: it runs them whenever the range
        since the last push touches basic/ sub/ disk/. Here the range still held the unpushed ROM commits, whose EXACT
        bytes the previous FULL gate had knifed minutes before (corrected 2026-11-17: first filed as "every tier");
      - the unit suite (97 files, ~10 min) and selftest-check (~3.5 min) run inside STATIC.
      (1) **NEXT: skip the knives** when the built ROMs are byte-identical to the ones the last green knife pin was
      measured on (the knife ROM guard already records the hashes). A docs or probe commit then saves ~3.5 min, and a ROM
      change still re-pins.
      ✅ **(1) LANDED 2026-11-17:** `knife_key` in tools/gate_wt.py, a sha256 over the built ROMs, their .sym files and
      the knife / corpus harness (kwknife.py, knife_guard.py, tier_table.py, basic_probe_kwsweep.py,
      tapecorpus_run.py). A PASSING knife + corpus run writes it to the gate output folder (knife_inputs.json, runtime state, never committed); a later
      gate whose build hashes the same skips both and says so. tests/test_gate_wt_knife_key.py pins the key: it
      moves for one ROM byte, a .sym change and a harness edit, and refuses an empty build.
      (2) **LATER: a tier for generated-docs-only commits**: only the checks that read the changed files (tiers-md-check,
      citations, bios-spec-index-check, the TODO checks). It needs care: which files may go through it, and how
      gates-plan proves the delta is docs-only. Joost: "file it and do the knife skip after CHPUT".
      ✅ **(2) LANDED 2026-12-02: `tools/gate_wt.py --tier docs`** (`tools/run_gates.py --docs`, `tools/docs_tier.py`,
      docs/archive/spec-gateskip.md §7). It runs only the units that read prose. They were measured by running every STATIC,
      mutator and post unit under an open() audit hook (spec-live, latch-check and refcache-check were classified
      from source): basic-reloc (the citation steps), wall-assertion, ram-map, size, session-path, tracked-inputs,
      todo-citation, todo-marker, todo-items, filed-pin, bios-spec-index, kw-spec-index and tiers-md-check, plus
      selftest-check limited to `check_todo_citations.py`, the only selftest that read prose (ZEROBAS_SELFTEST_ONLY).
      The allowlist covers every path of the unpushed range, both sides of a rename: `docs/**/*.md` outside
      docs/{bios,bdos,disk,keywords}/ and without a spec_rules GENERATED table, `todo/{open,done}/*.md`, `TODO.md`
      and `scratchpad/*.md`. It refuses `scratchpad/*.out`, because spec-live and spec-rules-check judge pages on
      run files. Any other path makes gate_wt exit 1 before it does any worktree work, and the refusal names the
      offending paths. `make gates-plan` offers the tier on a STATIC plan but never picks it.
      tests/test_docs_tier.py pins the allowlist and goes red on a run_gates unit nobody has classified.
      ⏱ The prose units take about 55 serial seconds (tiers-md-check 34 s), plus the warm-up build, against about
      280 s for STATIC. This is an estimate: no gate_wt run of the tier yet. Of the last 150 single commits on main,
      9 qualified; most loop commits carry a spec page or a run file.
      📏 **THE FIRST REAL RUN (2026-12-02): `tools/gate_wt.py --tier docs` on ca8787eb1** (a prose-only range: a
        todo item and a citation-number refresh): GREEN, **63 s wall** -- 5 s build + repack, 57 s of prose units
        (gate_wt's own log; not committed -- the docs tier refuses run files) -- against ~280 s for the day's STATIC gates. 🔮 The estimate "~55 s of units plus the
        warm-up build": hit.
      ✅ **CLOSED 2026-12-02** -- (1) the knife skip and (2) the docs tier both landed, the tier now measured.
