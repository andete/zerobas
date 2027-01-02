- [x] **D-DOSDRVBX's EDGES, NOT MEASURED: SNEXT AFTER ANOTHER DRIVE'S CALL, GETALLOC'S OWN DRIVE, A SEQUENTIAL READ THAT
      DOES NOT MOUNT (D-DOSDRVBX2, filed 2026-12-02 when D-DOSDRVBX closed).**
      🎚️ TIER 6 — every edge: each needs a program mixing drives on a one-drive machine.
      🤖 **AUTONOMOUS** — black box against the CF-3300, a BDOS exerciser (bdos-acceptance's style).
      D-DOSDRVBX makes every BDOS FCB function take its drive from the FCB under MSX-DOS (disk/kernel-chanrand.asm fcb_ix /
      fcb_drv, at each body's head). Not measured: (1) SFIRST on B:, an FCB function on A:, then SNEXT -- zerobas's
      SNEXT follows the LAST drive named (it keeps no search drive of its own); (2) GETALLOC ($1B) mounts the drive the
      last FCB function named and does not read its own E; (3) RDSEQ / WRSEQ / RDRND / WRRND prompt only when they mount
      -- a read that does not mount goes to whatever disk is in the drive (D-COPYSLOW's per-call state). Measure each on
      the CF-3300 first.
      📏 **(2) MEASURED (2026-12-02): GETALLOC E = 2 on the one-drive CF-3300 asks for drive B.** BDOSXW `--op2 0x1B:2`
        through $0005, a key at 25 s: the CF-3300 shows "Insert diskette for drive B: / and strike a key when ready."
        and answers only after the key (anchor 26.6 s); zerobas shows nothing and answers at 8.8 s -- the registers then
        EQUAL (A 2, BC $0200, DE $02C9, HL $016B: one image) and $F247 0 on both ([`AE_getalloc_b.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_getalloc_b.out),
        [`AE_getalloc_b_scr.out`](../../evidence/AE_getalloc_b_scr.out); predicted "the CF-3300 prompts": hit, "$F247 1 there": MISS). ➡️ The fix: `ld a,e` /
        `call dsel_bdos` at getalloc_body's head (the BDOS drive code, the swap prompt) -- 4 B before $7F7C, 0 free.
      🔨 **(2) FIXED (2026-12-02):** getalloc_body (disk/kernel.asm), under MSX-DOS, makes E the operation's drive
        (DK_FCB_DRV, fcb_drv's rule) so fat_mount selects it -- the drive-B prompt and the wait, as the CF-3300; under
        BASIC the cell stays its parser's. (A `call dsel_bdos` alone was not enough: the mount then asked for A again.)
        After: aligned on the key, registers and $F247 equal but IX / IY ([`AE_getalloc_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_getalloc_fix.out); predicted: hit). Room
        before $7F7C: cinl_key gone, its five callers call innoe_body (the same CHGET, BC DE HL kept; no caller read
        B as the key -- ledger row A#1), 14 B; 4 left.
      📏 **(1) MEASURED (2026-12-02): SNEXT keeps SFIRST's drive on the CF-3300.** probes/disk/bdosxd.asm (new: a
        builder-patched SEQUENCE of BDOS calls through $0005, build_bdosxd_disk.py `--step FN:SEL`): SFIRST on B:,
        FOPEN on A:, SNEXT. One key per drive prompt (each prompt empties the keyboard first: keys at 25 and 40 s).
        The CF-3300 prompts B, then A, then **B again for the SNEXT** and waits; zerobas prompts B, then A, and its SNEXT
        goes on with A -- it finishes at 40.7 s ([`AE_xd_snext_scr.out`](../../evidence/AE_xd_snext_scr.out), [`AE_xd_snext.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xd_snext.out)). Predicted: hit. ➡️ SNEXT
        needs its own search drive (SFIRST's), selected again at SNEXT.
      🔬 **(1)'s fix, sized:** sfirst_body keeps the drive fcb_drv set; snext_body puts it back in DK_FCB_DRV before
        the mount (MSX-DOS only, as fcb_drv). The cell: BDOS_SRCHIDX's high byte is free in value (a root holds at most
        224 entries) but dirscan_match reads the word as the index -- masking it costs ~6 B more than a cell of its own,
        and a new cell is a RAM-map change (ram-map-check + a FULL gate). Room before $7F7C: 4 B left after
        D-DOSDRVBX2 (2). ➡️ A carve there, then whichever of the two is smaller.
      📏🔨 **(3) MEASURED AND FIXED (2026-12-02):** BDOSXD FOPEN A:, SFIRST B:, RDSEQ A: -- the CF-3300 asks for drive A
        again before the RDSEQ; zerobas read on with no prompt ([`AE_xd_rdseq_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xd_rdseq_scr.out); predicted: hit). fcb_drv
        (every FCB body's head under MSX-DOS) now ends in dsel_keep (in front of $75A5): DK_FCB_DRV := the FCB's drive
        AND dsel_bdos (the prompt), HL / DE / BC kept. After: both prompt B then A, the three records 0 bytes different
        ([`AE_xd_rdseq_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xd_rdseq_fix.out); predicted: hit). tests/test_dosdrvbx.py's section 3 checks the select (it stopped at fcb_drv's RET).
        Room: hcc_stamp's `jp c, dwr_fail` a `jr c` again (jr_mapper_disk.py@75c35e018) and fcb_drv 1 B shorter, before $5C11.
      ➡️ LEFT: (1) SNEXT keeping SFIRST's drive (sized above).
      🔨 **(1) FIXED (2026-12-02), 0 B:** sfirst_body's `call fcb_drv` moved to snext_body's head (sfirst falls into
        it): SNEXT's DE is the search FCB the DOS kernel kept from SFIRST, its drive byte SFIRST's -- no cell needed
        (the sizing above assumed one). After, BDOSXD SFIRST B:, FOPEN A:, SNEXT: zerobas stops at the third "drive B"
        prompt as the CF-3300 ([`AE_xd_snext_fix_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xd_snext_fix_scr.out); predicted: hit), and with the keys (a run of spaces
        typed from 40 s, so one lands after the third prompt's flush) both reach the anchor, 0 of 24 bytes different
        ([`AE_xd_snext_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xd_snext_fix.out); predicted: hit -- NOT a separating row alone: one image serves both drives, so
        the records would agree before the fix too; the screen is the separation). tests/test_dosdrvbx.py section 2
        now pins SNEXT selecting its FCB's drive. Found on the way: the prompt's CR LF order, filed D-SWAPCRLF.
      ✅ **CLOSED (2026-12-02): all three edges measured on the CF-3300 and fixed.**
