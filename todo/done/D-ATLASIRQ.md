- [x] **D-ATLASIRQ — `ramatlas-acceptance` flips on the same build: 8 B under the stack top move**
      🎚️ TIER 2 — a gate that goes red on unchanged code costs a re-run each time and hides a real move behind "the
      atlas again".
      🤖 **AUTONOMOUS** — apparatus; no ruling needed.
      📏 **MEASURED (2026-12-04):** `52b007d2e`'s committed evidence/ramatlas.json, generated in the gate worktree this
        morning, was green against a re-run in the checkout (evidence/AE_1a_recheck.out@a5bdd1314), then RED against a re-run
        of the same rev in the gate worktree (`--tier rerun-red`: evidence/AE_rerunred_1a.out@a5bdd1314; the battery's
        own lines in the gate log, not tracked) -- "4 written at other moments, e.g. $DB4D". A fresh `--run` in the worktree
        differs from the committed file ONLY in ZBD/basic and ZBD/dos, $DB49-$DB50 (56137-56144), and in OPPOSITE
        directions: the committed file had BASIC:1 writing $DB49-$DB4E on ZBD/basic and $DB49-$DB4C + $DB4F-$DB50 on
        ZBD/dos; the fresh run had it the other way round. Same disk image (cmp), same ROMs. Two runs of the check in
        the checkout at 7eb9ecbda's tree: green both times (evidence/AE_atlas_flake_1.out@a5bdd1314, _2.out).
      🧭 **SUSPECT (not measured):** an interrupt landing at a different instruction pushes onto BASIC's stack at a
        different depth during the "BASIC:1" step -- the cells are 70-80 B under STKTOP ($DB99). Which input timing the
        step depends on is the first thing to measure.
      ➡️ **STEPS:** (1) run `python3 -u tools/ram_atlas.py --run ZBD` N times on one build, count the variants of
        $DB40-$DB60; (2) if it varies, find what the BASIC:1 step's timing hangs on; (3) either make the step
        deterministic or have the atlas fold interrupt-depth stack cells into one "stack" row, saying so on the page.
      🔁 Until then a ramatlas red whose only rows are $DB49-$DB50 on ZBD is this item, not the change under gate --
        and it blocks `gate_wt.py --tier rerun-red` (D-GATERERUN) from recording a FULL, as on 2026-12-04.
      ✅ **DROPPED (2026-12-13):** the suite was removed from the gate (Joost: "yes, drop them"); it pinned this build's own RAM layout, which ram-map-check and ram-claim-check cover statically.
