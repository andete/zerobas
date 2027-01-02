- [x] **D-DOSCURSOR — no cursor at MSX-DOS's prompts with C-BIOS's own main ROM and our disk ROM**
      (Reported 2026-12-16.)
      🎚️ TIER 6 — the cursor while a prompt waits; the keys and the screen after them are the same.
      🤖 **AUTONOMOUS** — C-BIOS 0.34's main ROM with the C-BIOS build of our disk ROM, MSX-DOS booted: "Enter new
      date:" and "A>" wait with no cursor, with Microsoft's MSXDOS.SYS 1.03 + COMMAND.COM 1.08 as well. On an MSX2
      reference the same prompts show one. Our own runs disagree with the report on the host: with OUR main ROM on
      the C-BIOS repack machine, A> waits with the cursor ([`DVE_abort_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DVE_abort_ours.out), row 10 `A>.`), as on the
      CF-3300 stock and ours ([`AE_g2_abort_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2_abort_scr.out)). So the disk ROM is the same and the main ROM differs.
      C-BIOS's source: its CHGET draws no cursor; CHPUT draws and removes one only while CSRSW ($FCA9) is 1.
      ➡️ When picked up: read CSRSW and the cell after "A>" (work area and VRAM only) while A> waits, on the
      CF-3300 stock, ours on the CF-3300, ours on the repack machine and the C-BIOS disk machine. If the CF-3300's
      CSRSW is 1 there and the disk ROM's console input is what set it, ours should set it too (a disk-ROM fix,
      which would also show the cursor on C-BIOS). If CSRSW is 0 on the CF-3300 too, the cursor is the main ROM's
      own CHGET, and the C-BIOS side goes to its own inbox, not here. Same question as D-SWAPCRLF's "LEFT: BASIC's
      wait draws no cursor"; settle both from one measurement.
      ✅ **MEASURED (2026-12-16): the main ROM's CHGET draws it; our disk ROM matches the stock one.** While the date
        prompt waits, CSRSW is 0 on all four set-ups. The CF-3300 draws the cursor after "Enter new date:" with the
        stock disk ROM and with ours (CURSAV $20, the space under it: [`DOSCURSOR_cf3300.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_cf3300.out)). C-BIOS's
        main ROM draws none, on its own disk machine and on the repack machine (C-BIOS's BIOS under our BASIC):
        CURSAV $00 ([`DOSCURSOR_cbdos.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_cbdos.out), [`DOSCURSOR_repack.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_repack.out)). Predicted "CSRSW decides it": MISSED, it is 0
        where the cursor shows. So nothing for the disk ROM to do: it is C-BIOS's CHGET.
        (The earlier `A>.` on the repack machine, DVE_abort_ours.out, came after an Abort: not this wait.)
        `disk_probe_diff.py screen` now prints the cursor cells (the CUR line).
      ✅ **FIXED in the repack (2026-12-16, Joost: "we fix in zerobas and then c-bios takes over the fix").** The
        CF-3300's rule, measured in BASIC: CHGET through USR draws the cursor with CSRSW 0 and none with CSRSW 1
        ([`DOSCURSOR_usr_csrsw0_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_usr_csrsw0_stock.out), [`DOSCURSOR_usr_csrsw1_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_usr_csrsw1_stock.out)). [`cbios-repack/chget-cursor.patch`](https://github.com/andete/zerobas/blob/37279b7396b0/cbios-repack/chget-cursor.patch): CHGET's wait
        is `chget_key`, at the end of the pad before $0D01 (BASIC's islands use its start), drawing chput's cursor
        while it waits when CSRSW = 0. After: the repack machine's date prompt waits with the cursor
        ([`DOSCURSOR_repack_fixed.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_repack_fixed.out)) and the BASIC cases match the CF-3300 ([`DOSCURSOR_usr_csrsw0_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_usr_csrsw0_ours.out),
        [`DOSCURSOR_usr_csrsw1_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_usr_csrsw1_ours.out)). Every local acceptance suite and recorded answer green but the two no-BASIC
        suites, whose installed C-BIOS host no longer matches its pin (not this change). C-BIOS takes the patch over.
