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
      📏 **COUNTED (2026-12-02): on "NOT READY" the CF-3300 treats IGNORE as RETRY -- for ever.** BDOSXW's handler now
        counts past its 6 recorded slots (`--hguard N`: Abort from call N; calls past the 6-entry answers table get
        Ignore). With the guard at 200: SFIRST on the emptied drive never returns within 90 s on the CF-3300
        ([`AE_g2e_count.out`](../../scratchpad/AE_g2e_count.out)); its 150th handler entry comes at 28.16 s, 0.46 s after the 1st, every one C = $02
        ([`AE_g2e_n150.out`](../../scratchpad/AE_g2e_n150.out)). 🔮 "7 calls, one per root sector": MISS -- it is the same read retried. Ours: 2 calls, then
        SFIRST answers $FF. So the user of COMMAND.COM sees the question again until a disk goes in or Abort.
        ➡️ The fix (to read first): ours' bdos_dskio on code 2 + Ignore -> go round again, as on Retry. Then measure
        Retry and Abort on the emptied drive (Abort there: the CF-3300 stays at the program's line -- no disk to warm-boot
        from), and other codes with Ignore (write-protect's Ignore DOES go on: BDOSXE / BDOSXW).
      🔴 **A FIX TRIED AND REVERTED (2026-12-02): "Ignore on code 2 = Retry" in bdos_dskio is WRONG.** It made ours
        re-ask on SFIRST as the CF-3300 (150th entry at 27.54 s, [`AE_g2e_n150_ours.out`](../../scratchpad/AE_g2e_n150_ours.out)), but broke BDOSXE / BDOSXE-R:
        RDABS past the last cylinder also answers code 2 (D-DSKIOCYL), and there the CF-3300's Ignore GOES ON
        ([`AE_edr_bdos-acceptance.out`](../../scratchpad/AE_edr_bdos-acceptance.out): ours never reached the anchor). Not committed.
        📏 **THE RULE IS BY CALL, NOT BY CODE** ([`edr_scen.py`](../../scratchpad/edr_scen.py) -> [`AE_edr_scen_stock.out`](../../scratchpad/AE_edr_scen_stock.out); the drive emptied, Ignore, guard 200):
          SFIRST COMMAND.COM (directory)        the CF-3300 RE-ASKS for ever
          FOPEN COMMAND.COM (directory)         RE-ASKS for ever
          RDSEQ WPFILE.DAT (opened before)      returns A = $00, NO handler call
          RDABS sector 20 / sector 700          returns A = $FF, NO handler call (past the last cylinder, a disk in:
                                                the handler IS called and Ignore goes on -- BDOSXE)
        ➡️ NEXT: ours on the same five (scripted: `edr_scen.py ours`), then the rule to match -- a directory read
        re-asks; RDABS on an EMPTY drive does not reach the handler at all (what tells "empty" from "past the end"?
        the FDC's not-ready vs a seek past the last track -- DSKIO's own code is 2 for both); RDSEQ's $00 (was the
        sector still in the buffer?).
