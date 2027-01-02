- [x] **ON THE C-BIOS PORT'S HOST THE DISK IS NOT UP WHEN A CARTRIDGE'S H.STKE RUNS: DRVINF ($FB21) STAYS 0 -- THE
      STOCK CF-3300 DISK ROM UNDER THE SAME C-BIOS HAS IT SET (D-STKEDRV, found 2026-12-02 by D-DISKCONTRACT gap 1's
      NOBASIC spec row).**
      🎚️ TIER 1 — happy path: a cartridge that waits for the disk system the published way (its INIT points H.STKE,
      $FEDA, at its own code) finds no disk on the machine the disk ROM is being ported to.
      🤖 **AUTONOMOUS** — reference-faithful: the stock disk ROM's black-box behaviour on the same host is the target.
      📏 [`stkedrv_before.out`](../../evidence/stkedrv_before.out) ([`stkedrv_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/stkedrv_probe.py): the XDSKIO1 rung as the cartridge -- its
      H.STKE body CALSLTs DSKIO in the slot $FB22 names, or skips the call when it is 0; DRVINF / H.STKE / the first
      record read at 5, 15, 30 s; work-area cells and VRAM only):
        nb-ours   (CBIOS2_CUR_MSX1_EU_NOBASIC_DISK)          DRVINF $0000 at every reading; the body ran at once and
                                                              SKIPPED the call -- the registers as entered, the buffer E5
        nb-stock  (the same machine, the CF-3300's disk ROM)  DRVINF $0287 by 15 s; the body RAN (F = $42, a real read)
        cf-stock  (National_CF-3300)                          DRVINF $0287 by 15 s; the body RAN
        cf-ours   (the CF-3300's BIOS, our disk ROM)          DRVINF $0287 at 5 s, but still at OUR date prompt at
                                                              30 s (a CR typed at 20 s did not end it) -- unexplained,
                                                              not this item's subject; measure separately
      WHY: C-BIOS calls H.STKE BEFORE H.RUNC (C-BIOS src/main.asm: search_roms, H_STKE, run_basic_roms, ..., H_RUNC);
      MS-BASIC the other way round. Since D-DISKROMHOST step 2a (2026-11-24) our INIT is phase 1 only and the drive
      tables -- DRVCNT, DRVTBL+0, the DRVINF copy (install_res_print, D-DRVINT), DSK_MEDIA, DSK_CURDRV -- are set by
      `init_p2` on the first H.RUNC. The stock sets DRVINF before H.STKE on BOTH hosts. Side effect seen with no
      cartridge: none (C-BIOS reaches H.RUNC, phase 2 runs, the date prompt shows).
      ➡️ Move the drive set-up a DSKIO call needs into phase 1 (INIT), leaving the DOS boot / date prompt / the BDOS
      door in phase 2 -- then nb-ours should read as nb-stock, and xdskio1 on `biosl_run.py --row cf3300nb` (the new
      row) should leave the "call skipped" records. Price it against the disk ROM's walls (`make basic-reloc`). The
      ram atlas will move (INIT writes cells earlier): FULL gate.
      ✅ **FIXED 2026-12-02.** The disk ROM was at its wall (`check_disk_walls.py`: 33 B usable, 17 + 16 B holes; a
      26 B phase-1 routine fit nowhere). So phase 1 calls the EXISTING `set_ramad` -- `install_basic_hooks` (disk/kernel.asm)
      after the HIMEM claim, 3 B -- and init_p2 still calls it on the first H.RUNC; the 3rd byte from `hkk_done`'s tail
      `jp hk_claim_status` -> `jr`. Every cell set_ramad writes is in the claim INIT has just made (RES_PRINT $F1C9 and
      the drive cells sit above INIT_HIMEM $F195). 🔮 "nb-ours reads as nb-stock": HIT --
      [`stkedrv_after.out`](../../evidence/stkedrv_after.out): DRVINF $0287 at 5 s, the body RAN (B = 0, a real read; F = $44 where the
      stock gives $42 -- the same split our ROM shows on the BASIC host's `cf3300` row, gap 4's, not this item's).
      xdskio1 on the new `biosl_run.py --row cf3300nb` now reads OUR side byte-identical to the BASIC host's `--row
      cf3300` (54 differences against the CF-3300 on each: [`AE_g1r_xdskio1_cf.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g1r_xdskio1_cf.out),
      [`AE_g1r_xdskio1_nb2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g1r_xdskio1_nb2.out); before: every record "call skipped",
      [`AE_g1r_xdskio1_nb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g1r_xdskio1_nb.out)). cf-ours unchanged (still at our date prompt at 30 s -- see above;
      not measured further). Gate: FULL (INIT writes cells earlier on every host).
