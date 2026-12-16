- [ ] **D-DOSCURSOR — no cursor at MSX-DOS's prompts with C-BIOS's own main ROM and our disk ROM**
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
