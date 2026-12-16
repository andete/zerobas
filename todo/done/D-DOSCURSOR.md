- [x] **D-DOSCURSOR — no cursor at MSX-DOS's prompts with C-BIOS's own main ROM and our disk ROM**
      (Reported 2026-12-16.)
      🎚️ TIER 6 — the cursor while a prompt waits; the keys and the screen after them are the same.
      🤖 **AUTONOMOUS** — C-BIOS 0.34's main ROM with the C-BIOS build of our disk ROM, MSX-DOS booted: "Enter new
      date:" and "A>" wait with no cursor, with Microsoft's MSXDOS.SYS 1.03 + COMMAND.COM 1.08 as well. On an MSX2
      reference the same prompts show one. Our own runs disagree with the report on the host: with OUR main ROM on
      the C-BIOS repack machine, A> waits with the cursor ([`DVE_abort_ours.out`](../../evidence/DVE_abort_ours.out), row 10 `A>.`), as on the
      CF-3300 stock and ours ([`AE_g2_abort_scr.out`](../../evidence/AE_g2_abort_scr.out)). So the disk ROM is the same and the main ROM differs.
      C-BIOS's source: its CHGET draws no cursor; CHPUT draws and removes one only while CSRSW ($FCA9) is 1.
      ➡️ When picked up: read CSRSW and the cell after "A>" (work area and VRAM only) while A> waits, on the
      CF-3300 stock, ours on the CF-3300, ours on the repack machine and the C-BIOS disk machine. If the CF-3300's
      CSRSW is 1 there and the disk ROM's console input is what set it, ours should set it too (a disk-ROM fix,
      which would also show the cursor on C-BIOS). If CSRSW is 0 on the CF-3300 too, the cursor is the main ROM's
      own CHGET, and the C-BIOS side goes to its own inbox, not here. Same question as D-SWAPCRLF's "LEFT: BASIC's
      wait draws no cursor"; settle both from one measurement.
      ✅ **MEASURED (2026-12-16): the main ROM's CHGET draws it; our disk ROM matches the stock one.** While the date
        prompt waits, CSRSW is 0 on all four set-ups. The CF-3300 draws the cursor after "Enter new date:" with the
        stock disk ROM and with ours (CURSAV $20, the space under it: [`DOSCURSOR_cf3300.out`](../../evidence/DOSCURSOR_cf3300.out)). C-BIOS's
        main ROM draws none, on its own disk machine and on the repack machine (C-BIOS's BIOS under our BASIC):
        CURSAV $00 ([`DOSCURSOR_cbdos.out`](../../evidence/DOSCURSOR_cbdos.out), [`DOSCURSOR_repack.out`](../../evidence/DOSCURSOR_repack.out)). Predicted "CSRSW decides it": MISSED, it is 0
        where the cursor shows. So nothing for the disk ROM to do; the CHGET behaviour is reported on C-BIOS's side.
        (The earlier `A>.` on the repack machine, DVE_abort_ours.out, came after an Abort: not this wait.)
        `disk_probe_diff.py screen` now prints the cursor cells (the CUR line).
