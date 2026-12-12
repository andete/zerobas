- [x] **D-STAGEERAFNK — CALL SYSTEM's key row through ERAFNK, not by hand; staged in zerobas for C-BIOS**
      🎚️ TIER 6 — every edge (filed 2026-12-12). Pays ~20-25 B of disk ROM back; low priority.
      🤖 **AUTONOMOUS** — step 1 is a black-box measurement; step 2's inbox item is written, not sent to C-BIOS work.
      (Joost 2026-12-12: stage C-BIOS gaps in zerobas first, C-BIOS takes them from there.)
      CALL SYSTEM (hk_system, disk/kernel-basent.asm) hides the key row by writing CNSDFG / CRTCNT and blanking the
      row in VRAM itself, "because C-BIOS's ERAFNK is not ours to rely on". The CF-3300 leaves CNSDFG 0 / CRTCNT 24 at
      A> (scratchpad/callsystem_cells.out).
      1. Measure first: does C-BIOS's ERAFNK ($00CC) leave the same cells and screen as the CF-3300's CALL SYSTEM? If
         yes, the block becomes `call $00CC` now, nothing to stage.
      2. If not: fix ERAFNK in zerobas's repack main ROM, measure it there, write the C-BIOS inbox item (WHAT / WHY
         measured / HOW zerobas did it / ACCEPTANCE). The disk ROM calls ERAFNK only once the pinned stock C-BIOS
         (tools/cbios-nobasic.pin, CBIOS2_CUR_MSX1_EU_NOBASIC_DISK) carries the fix: that machine runs our disk ROM
         without zerobas's main ROM.
      ✅ **DONE 2026-12-12, nothing to stage** ([`AE_callsystem_erafnk.out`](../../scratchpad/AE_callsystem_erafnk.out)): C-BIOS has a
        real ERAFNK since 71893a7 (in the pinned a1be29b), zerobas's main ROM its own. CALL SYSTEM now sets CRTCNT 24
        (C-BIOS keeps 23 while the row shows; ERAFNK blanks row CRTCNT) and calls $00CC: the same cells and screen as
        the CF-3300 in SCREEN 0 and 1, on the repack and on the VG-8020 with our disk ROM; callsystem-acceptance 12/12.
        33 B freed (the $5FE5 pad).
