- [x] **WITH CTRL HELD AT BOOT, DISK FILE #6's FCB SLOT COVERS THE FAT ENGINE's PARKED CELLS (D-CTRLSLOT6, found 2026-12-01
      by D-COPYSLOW step 3's plan).**
      🎚️ TIER 3 — a common-error-class risk to the DISK's contents: a CTRL boot (one drive) with six disk files open can
      write FCB bytes over the FAT engine's state while the FAT is being written. Not seen to happen yet.
      🤖 **AUTONOMOUS** — the fix's layout is D-COPYSLOW step 3 S4's; measure the CF-3300's CTRL layout first.
      BY ARITHMETIC (dout_slot0, disk/fat.asm: slot 0 = CLAIM_D + CTRL_HIMEM - GETWRK_AREA + 62 - 37 with CTRL held;
      slot n = slot 0 + 37 n): CTRL_HIMEM $E48D -> slot 0 $E4A6, slot 6 $E584-$E5A8. The parked FAT-cache cells sit at
      $E595-$E5A0 (disk/equates.inc: FAT_FATSEC $E595, FAT_WRTMP $E597, FAT_WRTMP2 $E599, FAT_ALLOCHINT $E59B,
      FAT_DEFER $E59D, FAT_FCACHE $E59E, RND_HSEC $E59F) -- inside slot 6. OPEN "X" AS #6 then PRINT# / PUT on a
      CTRL-booted machine writes FCB fields (size, clusters, random record) over FAT_FATSEC / FAT_DEFER / RND_HSEC: the
      engine's idea of which FAT sector WBUF holds, whether it is dirty, and PUT's held data sector. Disk files are #1-#6
      (D-DISKFNUM6), so slot 6 is reachable. The assert that guards the slots (disk/kernel.asm near dout_slot0's users,
      "k:6030" in the plan) covers the normal layout only.
      Where it goes: D-COPYSLOW step 3 deletes four of the seven cells and gives FAT_DEFER / RND_HSEC / the allocation
      hint new homes; its S4 decides the CTRL layout from M3 (where the CF-3300 puts drive A's FAT image when booted with
      CTRL -- unmeasured: the CF's own slots 1-6 at HIMEM $E48D would reach $E5A8 too). evidence/copyslow_fatimage_plan.md.
      ➡️ FIRST: a run that shows it (CTRL boot, OPEN #6, PRINT# past a cluster, CLOSE, then the disk's FAT) on zerobas,
      and M3 on the CF-3300.
      ✅ **SHOWN BY A RUN (2026-12-01, [AE_m3_ctrl.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m3_ctrl.out), bfiles_probe.py@75c35e018 MFCTRL2):** CTRL boot, MAXFILES=6, six files opened -- zerobas
        writes $E4CB-$E5A8 (the six slots, the CF's own addresses) including $E595-$E5A0, the parked FAT cells; FILES
        then writes $E59B-$E59D (FAT_ALLOCHINT / FAT_DEFER) over slot 6's bytes. The CF-3300 keeps its FAT image at
        $E5A9 there, right above slot 6 (D-COPYSLOW M3). The fix is step 3's layout (S4); no corruption of the disk was
        looked for yet.
      ✅ **FIXED 2026-12-01 (D-COPYSLOW step 3 S4; Joost: "Move slot 6 under CTRL").** With CTRL held at boot (DRVCNT 1),
        disk file #6's FCB lives at SLOT6_CTRL = $F0A0-$F0C4 -- a span zerobas never writes (docs/ram-atlas.md, every
        run), the CF's media-buffer span, which zerobas does not use. Slots 1-5 keep the CF's addresses ($E4CB-$E583).
        dout_row's body (dout_row_b, disk/fat.asm) returns it for channel 6; dout_blk maps it back to channel 6; an
        assert keeps CTRL's slots 1-5 below the FAT image. The CF-3300 instead shifts its whole work area ~20 B up under
        CTRL (evidence/AE_s4_ctrllayout.out) -- zerobas's buffers are fixed, so slot 6's address on a CTRL boot is
        the one divergence. Witness: [AE_s4_ctrl_zb.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s4_ctrl_zb.out) (CTRL boot, six files open, FILES): the OPENs write
        $E4CB-$E583 and the image from $E594, nothing in $E584-$E593; 🔮 HIT. bootkeys, diskbasic, fcb0, closefail,
        nobasic, diskguard, dskib, copy, programs, diskfull, asavechan, bdos, dossession, tgtspc green; 103 unit tests.
