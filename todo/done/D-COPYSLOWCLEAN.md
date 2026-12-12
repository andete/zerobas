- [x] **D-COPYSLOWCLEAN — Cleanup after D-COPYSLOW: comments, specs, tools still describe the old disk RAM**
      (Joost 2026-11-28: "seems like at some point we need to do a cleanup?".)
      🎚️ TIER 6 — every error: doc / comment debt, no behaviour. Do it once step 4 is in, so one sweep covers every
      step's leftovers instead of chasing a moving layout.
      🤖 **AUTONOMOUS** — a grep-driven sweep, then a STATIC gate (docs / comments) or SCOPED (tools).
      FOUND 2026-11-28 (step 2.4a): 21 files outside TODO-done still name mechanisms D-COPYSLOW removed --
      `FCH_STATE0` / `FCH_STATESZ` / `DSK_ENGTAB` (the 50-byte channel rows and main's dead FAT block),
      `DBUF_PTR` / `MBUF_PTR`, `F37D_STUB` (the 28 B door), `BR_BDOS` (br3), soon `DRV_TRAMP` (2.5):
      basic/PROVENANCE.md, basic/fat-prim-body.inc, basic/fatiocreate-body.inc, basic/files.asm, sub/fatprim.asm,
      disk/{disk,equates,fat,init,kernel,pageenv,runtime}.asm/.inc, docs/archive/spec-diskcode-eviction.md,
      tools/{gen_resident_abi,ram_map,ws_shift}.py. Re-derive the list with
      `grep -rlwE "FCH_STATE0|FCH_STATESZ|DSK_ENGTAB|DBUF_PTR|MBUF_PTR|F37D_STUB|BR_BDOS|DRV_TRAMP" basic disk sub tools docs`.
      RULE for the sweep: a DATED history sentence ("until 2026-11-28 ...", "removed by D-COPYSLOW 2.x") STAYS --
      it is true; a present-tense description of the old model ("the row's +46", "reads its buffer bases from RAM")
      is rewritten or cut (memory a-fix-falsifies-the-justification-beside-it). Also: TXTMAX's derivation still
      mentions the old rows' reservation (basic/sysvars.inc) -- check whether program RAM still gives up the 750 B
      the rows took (that would be a TIER 4 RAM-usage finding, file it separately).
      ✅ **DONE 2026-12-12:** none of FCH_STATE0 / FCH_STATESZ / DSK_ENGTAB / DBUF_PTR / MBUF_PTR / F37D_STUB / BR_BDOS /
        DRV_TRAMP is defined in any build. Present-tense descriptions rewritten to the FCB slots (basic/files.asm,
        basic/sysvars.inc, disk/kernel-chanout.asm, docs/disk/work-area.md, tools/ram_map.py, tools/ws_shift.py), and
        DOUT_BLK, an unused constant for the old row's cached block address, removed with the comments that named it
        (disk/fat.asm, disk/kernel-chanrand.asm, tools/gen_resident_abi.py, so disk/basic-resident-abi.inc). Dated history
        kept, as the rule says: basic/PROVENANCE.md, docs/concepts/files-and-devices.md, the docs/spec-* design records.
        The TXTMAX question: TXTMAX is $E595, the FAT image's start; nothing reserves the old rows' 750 B. All seven
        build/*.rom byte-identical; tenant closure and dead-code reports unchanged; ram-map-check green.
