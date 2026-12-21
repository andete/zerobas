- [ ] **D-CBIOSTURBOR — A turbo R C-BIOS machine to stage the turbo R BIOS calls on**
      🎚️ TIER 2 — after the first D-CBIOSMSX2FIX fixes.
      🔭 **SCOUT-THEN-ASK** — scout what a turbo R target needs in cbios/, then bring the size question to Joost.
      🧭 **JOOST 2026-12-21** (D-MSX2STAGE question 5): turbo R alongside MSX2 -- the staging area plans a turbo R
        C-BIOS machine from the start.
      C-BIOS has no turbo R build (its configs stop at MSX2+). D-TRSPEC measured the turbo R calls on the Panasonic
      FS-A1GT / FS-A1ST, reference against reference. Staging their fixes needs a C-BIOS turbo R target in cbios/
      (main ROM, sub-ROM, the R800 / mode-switch calls) and a zerobas_CBIOS_TURBOR machine in
      tools/install_machines.py; then rows in biosl_run.py against the FS-A1GT, pinned like msx2stage-acceptance.
      ❓ FOR JOOST before building: the size of a first turbo R target (MSX2+ ROMs on turbo R hardware with the
        turbo R calls added, or a full turbo R BIOS).
