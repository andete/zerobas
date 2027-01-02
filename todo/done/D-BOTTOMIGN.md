- [x] **D-BOTTOMIGN — zerobas BASIC ignores BOTTOM: a cartridge's work area sits inside the program text**
      🎚️ TIER 1 — happy path: the PUBLISHED way for a cartridge to get more than 2 bytes of RAM (MSX2 Technical Handbook
      ch.5 §7: store BOTTOM, $FC48, in its SLTWRK entry and raise BOTTOM by what it needs) is lost on zerobas -- the first
      program line typed overwrites that work area.
      MEASURED (evidence/claimconv_probe.py@75c35e018, [AE_claimconv.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_claimconv.out), the BOTTOM rows): a test cartridge raises BOTTOM by
      64 from $8000. The CF-3300 starts BASIC's text above it -- TXTTAB $8041 for BOTTOM $8040; zerobas leaves TXTTAB at
      $8001 with BOTTOM $8040. (Slot 1 and slot 2 alike; the signature in the area is still intact at the prompt only
      because nothing was typed yet.)
      FIX DIRECTION: the BASIC start-up takes TXTTAB from BOTTOM + 1 (BOTTOM's own published meaning) instead of a fixed
      $8001 -- find where zerobas's boot sets TXTTAB / BOTTOM (basic/interp.asm's boot, near the HIMEM handling D-CARTCLAIM
      names) and check every other writer of TXTTAB (NEW, CLEAR, LOAD) keeps it. Measure the VG-8020 too (expected as the
      CF-3300). A gate row: BOTTOM raised, a program typed, the signature intact and TXTTAB = BOTTOM + 1 on both.
      🤖 **AUTONOMOUS** — but a BASIC item: by Joost's focus it waits behind the disk ROM's readiness for C-BIOS, beside
      [D-CARTCLAIM](D-CARTCLAIM.md).
      📏 REAL CARTRIDGES (2026-11-26, evidence/cartsurvey.py@75c35e018, [AE_cartsurvey2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cartsurvey2.out) / [AE_cartsurvey3.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cartsurvey3.out)): FM-PAC (also after
      CALL MUSIC), the Checkmark FM Stereo PAK and the Sanyo MRS-001 reserve NOTHING through HIMEM, BOTTOM or SLTWRK
      on either machine -- they cannot show this bug and are not hurt by it. A real-product test needs an RS-232
      cartridge (buffers at CALL COMINI): the Sony HBI-232, or the generic rs232 ROM in the version openMSX's config
      names (sha1 47c78981...; the copy on hand is another version and openMSX refuses it, [AE_cartsurvey1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cartsurvey1.out)).
      ✅ DONE 2026-12-22 (with D-CARTCLAIM): after the cartridge scan the program starts at BOTTOM + 1, with the 0 before it at BOTTOM. `make cartclaim-acceptance`: a cartridge that lowers HIMEM, raises BOTTOM, does both or
        neither, then a typed program; all eight rows agree with the VG-8020 (no disk ROM) and the CF-3300 (disk ROM).
