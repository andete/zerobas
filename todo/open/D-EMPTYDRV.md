- [ ] **AN EMPTY DRIVE THROUGH THE BDOS: THE CF-3300 CALLS THE DISK-ERROR HANDLER AGAIN AND AGAIN ON "NOT READY" (6+
      TIMES IN ONE SFIRST), ZEROBAS TWICE AND THEN ANSWERS "NOT FOUND" (D-EMPTYDRV, found 2026-12-02 by D-DISKCONTRACT
      gap 2's empty-drive row).**
      🎚️ TIER 3 — common errors: an empty drive is the everyday disk error; under COMMAND.COM each handler call is one
      "Not ready error reading drive A / Abort, Retry, Ignore?".
      🤖 **AUTONOMOUS** — black box against the CF-3300.
      📏 BDOSXW with `--waitkey 1` (CONIN before record 2) and record 2 = SFIRST COMMAND.COM (`--op2 0x11:fcb2`); the
      harness empties drive A at 25 s (`disk_probe_diff --swap-image eject`, new) and types a key at 27 s; the
      program's DISKVE handler answers Ignore (after 6 calls: Abort, its hang guard):
        the CF-3300   handler entered at 27.70 s with A = 0 (drive A:), C = $02 (not ready); the 2nd entry 0.003 s later,
                      the 7th at 27.79 s ([`AE_g2e_handler_stock.out`](../../scratchpad/AE_g2e_handler_stock.out), [`AE_g2e_handler_n2.out`](../../scratchpad/AE_g2e_handler_n2.out),
                      [`AE_g2e_handler_n7.out`](../../scratchpad/AE_g2e_handler_n7.out)); SFIRST never returns before the guard's Abort, and after it the
                      screen stays at the program's line ([`AE_g2e_screen_stock.out`](../../scratchpad/AE_g2e_screen_stock.out)) -- an Abort with no disk to
                      warm-boot from.
        zerobas       handler entered TWICE (A = 0, B = 1, C = $02, SFIRST in progress), then SFIRST answers A = $FF
                      and the program goes on ([`AE_g2e_ours.out`](../../scratchpad/AE_g2e_ours.out)).
      🔮 "the same on both" (60 %): MISS.
      ➡️ NEXT: COUNT the CF-3300's calls exactly (a BDOSXW variant whose handler counts past its 6 recorded slots), and
      whether each is a directory sector (SFIRST walks the root: 7 sectors on a 720 KB disk?) or a retry of one; then
      FOPEN / RDSEQ / WRSEQ on the emptied drive, and Retry; then ours' rule to match.
