- [ ] **D-MSX2STAGE — Split the build so zerobas can stage C-BIOS's MSX2 / MSX2+ / turbo R BIOS-call fixes**
      🎚️ TIER 1 — Joost 2026-12-03: the second of his two next big targets, after D-FOREIGNBASIC.
      ⛔ **BLOCKED** — Joost 2026-12-08: "this can wait for later". The design is written (below, docs/spec-msx2stage.md);
      nothing is built and its five questions stay open until he picks it up again.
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
      📐 **DESIGN WRITTEN (2026-12-08): [docs/spec-msx2stage.md](../../docs/spec-msx2stage.md)** -- a `GEN` parameter (msx1 unchanged,
        sha1-checked), `cbios-repack/msx2/*.patch` over the same pinned C-BIOS worktree, `install_cbios_msx2.py
        --from-build` as CBIOS2_ZB_* machines, `zbmsx2*` rows in biosl_run.py, and a pinned `msx2stage-acceptance`.
        The first three steps are identities (empty patch set = stock), then D-CBIOSMSX2FIX one patch at a time.
        ❓ FOR JOOST: the five questions in its §4 (shared pin, shipping, the disk ROM on the ZB machines, the gate's
        place, turbo R). Not built until he has read it.
