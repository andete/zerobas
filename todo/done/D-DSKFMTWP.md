- [x] **DSKFMT ON A WRITE-PROTECTED DISK HANGS ZEROBAS FOR GOOD; THE CF-3300 ANSWERS A 0 (WRITE PROTECTED), CY 1, AND
      GOES ON (D-DSKFMTWP, found 2026-12-02 by D-DISKCONTRACT gap 8).**
      🎚️ TIER 3 — common errors: formatting a protected disk is an everyday mistake, and the machine never comes back.
      🤖 **AUTONOMOUS** — black box against the CF-3300; zerobas's side read from our own source and our own PCs.
      📏 dskfmt.asm's disk (build_dskfmt_disk.py --choice 1) made READ-ONLY (disk_probe_diff copies keep the mode):
      the CF-3300's DSKFMT returns A $00 Cy 1 (its codes block at the DSKRST return, [`AE_g8_fmtwp_cf.out`](../../evidence/AE_g8_fmtwp_cf.out)), then the
      program's DSKRST and FMAKE run and FMAKE raises `Write protect error writing drive A / Abort, Retry, Ignore?`
      ([`AE_g8_fmtwp_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_fmtwp_scr.out), [`AE_g8_fmtwp_calls.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_fmtwp_calls.out): 2 BDOS calls); zerobas makes NO BDOS call and shows nothing -- its PC
      cycles $721A..$721E for 40 s (evidence/fmtwp_pc.py@75c35e018), ftk_busy in fmt_track (disk/kernel.asm). Both images
      unchanged ([`AE_g8_fmtwp_img.out`](../../evidence/AE_g8_fmtwp_img.out)).
      🔬 **Why, from our source:** fdc_wp_chkrdy (its name notwithstanding) tests only NOT READY, so Write Track goes to
      the protected disk; the WD2793 refuses it at once, and ftk_busy waits for a BUSY that never comes -- no other
      exit. ftk_loop already answers a finished command with the WP bit as A 0, Cy 1.
      ➡️ ftk_busy leaves for ftk_loop when the status shows WP (4 B before $75A5).
      🔨 **FIXED (2026-12-02):** ftk_busy (disk/kernel.asm) leaves for ftk_loop when the status shows WP (`bit 6,a` /
        `jr nz`, 4 B). After, on the protected disk: zerobas makes the CF-3300's two BDOS calls, DSKRST and FMAKE, with
        the same registers ([`AE_wp_fix_calls.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wp_fix_calls.out); predicted: hit), and DSKFMT answers A $00, Cy 1 on both
        ([`AE_wp_fix_codes.out`](../../evidence/AE_wp_fix_codes.out)). Room before $75A5: the region's last byte, hk_copy's push / pop af around
        hkc_swap (its loop keeps the flags, 2 B), fmt_track's second fmt_buf as a pop (1 B) -- the pad is 0 now.
      ➡️ LEFT (tier 6): DSKFMT's B on that exit -- the CF-3300 $09, zerobas $02 (same capture). fdc_wp_chkrdy's
        name promises a WP test it does not make; every other writer meets WP through its own command's status.
      ✅ **CLOSED 2026-12-02:** the damage is fixed and measured; the register / FCB residue moved to D-REFUSALREGS (tier 6).
