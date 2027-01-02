- [x] **D-MSX2STAGE — Split the build so zerobas can stage C-BIOS's MSX2 / MSX2+ / turbo R BIOS-call fixes**
      🎚️ TIER 1 — Joost 2026-12-03: the second of his two next big targets, after D-FOREIGNBASIC.
      🤖 **AUTONOMOUS** — after D-ONETREE (Joost 2026-12-21: the single source tree first). Joost 2026-12-21: *"the next focus should be the build change (how we
        integrate C-BIOS) and then test and complete the msx2 and higher bios calls"*. Answers to the design's §4:
        (1) the pin and (2) shipping are settled by D-CBIOSVENDOR (one C-BIOS copy, based on 0.35; IPS / BPS retired);
        (3) **the ZB machines carry zerobas's disk ROM** (the MSX2 rows double as a disk-host check); (4)
        **msx2stage-acceptance joins the gate battery once it has rows**; (5) **turbo R alongside MSX2**: the build
        split plans a turbo R C-BIOS machine from the start. (Blocked 2026-12-08 to 2026-12-21: "this can wait for
        later".)
      🧭 **JOOST 2026-12-03:** "consider splitting zerobas's build so it can also do msx2, msx2+ and turbor" -- and, asked
      for the scope: **"the prime goal is be able to use zerobas as a staging area for fixes for the msx2 and higher bios
      calls, basic comes later."** So: no MSX2 BASIC in this item.
      📏 What exists: zerobas is MSX1-only (the repack = C-BIOS's MSX1 main ROM +
      zerobas BASIC; build/sub.rom is zerobas's own overflow ROM, not an MSX2 sub ROM). The MSX2 / MSX2+ spec pages
      (D-MSX2SPEC, D-MSX1ON2, D-TRSPEC) measure C-BIOS's ROMs against the HB-F900 / NMS 8250 / FS-A1WSX; D-CBIOSMSX2FIX
      holds the list of wrong results, POSTPONED "until zerobas takes on MSX2" -- this item is that taking-on.
      ➡️ FIRST: design the split -- a generation parameter in the build (MSX1 unchanged), per-generation repacks and
        openMSX machines on C-BIOS's MSX2 / MSX2+ main + sub ROMs, the spec pages' rows run against them, and where the
        BIOS-call patches live (the way the MSX1 fixes were staged in zerobas, then offered to C-BIOS). Bring the design
        to Joost before building it.
      📐 **DESIGN WRITTEN (2026-12-08): [docs/archive/spec-msx2stage.md](../../docs/archive/spec-msx2stage.md)** -- a `GEN` parameter (msx1 unchanged,
        sha1-checked), `cbios-repack/msx2/*.patch` over the same pinned C-BIOS worktree, `install_cbios_msx2.py
        --from-build` as CBIOS2_ZB_* machines, `zbmsx2*` rows in biosl_run.py, and a pinned `msx2stage-acceptance`.
        The first three steps are identities (empty patch set = stock), then D-CBIOSMSX2FIX one patch at a time.
        ❓ FOR JOOST: the five questions in its §4 (shared pin, shipping, the disk ROM on the ZB machines, the gate's
        place, turbo R). Not built until he has read it.
      🔁 **The build half is done by the single tree (2026-12-21):** cbios/ builds every C-BIOS main ROM, and `make
        machines` installs each as zerobas_CBIOS_<GEN>_<REGION>[_DISK] ([docs/variants.md](../../docs/variants.md)).
        What remains: rewrite the spec for that, point biosl_run's msx2 rows at the staging machines (done: msx2eu /
        msx2jp / msx2p now name zerobas_CBIOS_MSX2_EU / _MSX2_JP / _MSX2+_JP), a pinned `msx2stage-acceptance`, and
        the §4 questions that still apply.
      ✅ **DONE 2026-12-21:** [docs/archive/spec-msx2stage.md](../../docs/archive/spec-msx2stage.md) rewritten for the single tree;
        biosl_run's msx2eu / msx2jp / msx2p rows run on zerobas_CBIOS_MSX2_EU_DISK / _MSX2_JP_DISK / _MSX2+_JP_DISK
        (answer 3: with the disk ROM); `make msx2stage-acceptance` pins every MSX2 spec probe's state on the three
        rows (tests/msx2stage-pin.txt: 9 SAME, 174 DIFFERS, 4 OURS-NO-READING, 5 REF-NO-READING), references
        recorded in tests/recorded/biosl_run.json, in CI (answer 4). The fixes: D-CBIOSMSX2FIX. Turbo R (answer 5):
        D-CBIOSTURBOR.
