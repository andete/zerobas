- [ ] **D-LIVEDOCSWEEP — Live docs, comments and guards describe the single tree, not the patch era**
      🎚️ TIER 2 — after D-ONETREE.
      🤖 **AUTONOMOUS** — mechanical, one area per commit, battery green each time.
      🧭 **JOOST 2026-12-21**: *"a clean tree that is usable and comprehensible in its current state is much more
        valuable then keeping around historic cruft."* Evidence, docs/archive/ and todo/done/ keep their words.
      Left over after D-ONETREE and the variants change (docs/variants.md):
      1. Retire the four pages about the retired tooling (docs/spec-cbios-repack-tooling.md,
         docs/cbios-repack-space-analysis.md, docs/cbios-repack-ws2-audit.md, docs/spec-patch-freshness-gate.md) and
         repoint their inbound links.
      2. The `lean` / `repack` build kinds: probes/disk/diskbasic_acceptance.py classifies machines as lean or repack
         and the gates pass `--expect-build repack`. Lean is long gone; one build kind remains, named for what it is.
      3. Patch-era wording in live files ("repacked C-BIOS", "the repack build", the old C-BIOS pin fac3f41, "repack
         machine"): the Makefile's comments, basic/*.asm comments, tools/z80flow/annotations, docs/concepts/,
         docs/spec-*.md and docs/decision-*.md that still read as current.
      4. probes/lib/omsx_preflight.py: the textual XML read is justified by a stray `--` in the old installer's
         comment; the reason now is any third-party config, say so.
