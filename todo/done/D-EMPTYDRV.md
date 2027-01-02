- [x] **AN EMPTY DRIVE THROUGH THE BDOS: THE CF-3300 CALLS THE DISK-ERROR HANDLER AGAIN AND AGAIN ON "NOT READY" (6+
      TIMES IN ONE SFIRST), ZEROBAS TWICE AND THEN ANSWERS "NOT FOUND" (D-EMPTYDRV, found 2026-12-02 by D-DISKCONTRACT
      gap 2's empty-drive row).**
      🎚️ TIER 3 — common errors: an empty drive is the everyday disk error; under COMMAND.COM each handler call is one
      "Not ready error reading drive A / Abort, Retry, Ignore?".
      🤖 **AUTONOMOUS** — black box against the CF-3300.
      📏 BDOSXW with `--waitkey 1` (CONIN before record 2) and record 2 = SFIRST COMMAND.COM (`--op2 0x11:fcb2`); the
      harness empties drive A at 25 s (`disk_probe_diff --swap-image eject`, new) and types a key at 27 s; the
      program's DISKVE handler answers Ignore (after 6 calls: Abort, its hang guard):
        the CF-3300   handler entered at 27.70 s with A = 0 (drive A:), C = $02 (not ready); the 2nd entry 0.003 s later,
                      the 7th at 27.79 s ([`AE_g2e_handler_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_handler_stock.out), [`AE_g2e_handler_n2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_handler_n2.out),
                      [`AE_g2e_handler_n7.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_handler_n7.out)); SFIRST never returns before the guard's Abort, and after it the
                      screen stays at the program's line ([`AE_g2e_screen_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_screen_stock.out)) -- an Abort with no disk to
                      warm-boot from.
        zerobas       handler entered TWICE (A = 0, B = 1, C = $02, SFIRST in progress), then SFIRST answers A = $FF
                      and the program goes on ([`AE_g2e_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_ours.out)).
      🔮 "the same on both" (60 %): MISS.
      ➡️ NEXT: COUNT the CF-3300's calls exactly (a BDOSXW variant whose handler counts past its 6 recorded slots), and
      whether each is a directory sector (SFIRST walks the root: 7 sectors on a 720 KB disk?) or a retry of one; then
      FOPEN / RDSEQ / WRSEQ on the emptied drive, and Retry; then ours' rule to match.
      📏 **COUNTED (2026-12-02): on "NOT READY" the CF-3300 treats IGNORE as RETRY -- for ever.** BDOSXW's handler now
        counts past its 6 recorded slots (`--hguard N`: Abort from call N; calls past the 6-entry answers table get
        Ignore). With the guard at 200: SFIRST on the emptied drive never returns within 90 s on the CF-3300
        ([`AE_g2e_count.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_count.out)); its 150th handler entry comes at 28.16 s, 0.46 s after the 1st, every one C = $02
        ([`AE_g2e_n150.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_n150.out)). 🔮 "7 calls, one per root sector": MISS -- it is the same read retried. Ours: 2 calls, then
        SFIRST answers $FF. So the user of COMMAND.COM sees the question again until a disk goes in or Abort.
        ➡️ The fix (to read first): ours' bdos_dskio on code 2 + Ignore -> go round again, as on Retry. Then measure
        Retry and Abort on the emptied drive (Abort there: the CF-3300 stays at the program's line -- no disk to warm-boot
        from), and other codes with Ignore (write-protect's Ignore DOES go on: BDOSXE / BDOSXW).
      🔴 **A FIX TRIED AND REVERTED (2026-12-02): "Ignore on code 2 = Retry" in bdos_dskio is WRONG.** It made ours
        re-ask on SFIRST as the CF-3300 (150th entry at 27.54 s, [`AE_g2e_n150_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_n150_ours.out)), but broke BDOSXE / BDOSXE-R:
        RDABS past the last cylinder also answers code 2 (D-DSKIOCYL), and there the CF-3300's Ignore GOES ON
        ([`AE_edr_bdos-acceptance.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_bdos-acceptance.out): ours never reached the anchor). Not committed.
        📏 **THE RULE IS BY CALL, NOT BY CODE** ([`edr_scen.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/edr_scen.py) -> [`AE_edr_scen_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_scen_stock.out); the drive emptied, Ignore, guard 200):
          SFIRST COMMAND.COM (directory)        the CF-3300 RE-ASKS for ever
          FOPEN COMMAND.COM (directory)         RE-ASKS for ever
          RDSEQ WPFILE.DAT (opened before)      returns A = $00, NO handler call
          RDABS sector 20 / sector 700          returns A = $FF, NO handler call (past the last cylinder, a disk in:
                                                the handler IS called and Ignore goes on -- BDOSXE)
        ➡️ NEXT: ours on the same five (scripted: `edr_scen.py@75c35e018 ours`), then the rule to match -- a directory read
        re-asks; RDABS on an EMPTY drive does not reach the handler at all (what tells "empty" from "past the end"?
        the FDC's not-ready vs a seek past the last track -- DSKIO's own code is 2 for both); RDSEQ's $00 (was the
        sector still in the buffer?).
      📏 **OURS ON THE SAME FIVE (2026-12-02, the revert built; [`AE_edr_scen_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_scen_ours.out)):** RDSEQ A $00 and RDABS
        A $FF with NO handler call -- as the CF-3300; SFIRST and FOPEN return $FF with 0 handler calls where the
        CF-3300 re-asks for ever. ⚠️ An earlier run of the same SFIRST case entered ours' handler TWICE
        ([`AE_g2e_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2e_ours.out)) -- 0 now: ours' empty-drive result looks TIMING-dependent (the eject at 25 s, the
        key at 27 s; the 2-second mount skip, the FDC's not-ready detection) -- understand that first.
        🧭 Candidate rule, once that is understood: Ignore on a not-ready READ INTO FAT_MBUF ($EB95 -- since
        D-WPFILE S1 / S2 exactly the directory and mount reads, the CF-3300's own directory buffer) re-asks; RDABS (into
        the DTA) and data reads ($ED95) do not -- which keeps BDOSXE's past-the-end RDABS going on.
      🔴 **CORRECTION (2026-12-02): the "0 handler calls" in BOTH scenario tables above were read at the WRONG offset**
        (edr_scen.py@75c35e018 took the count at regs + 3*8 + 6*8; the record block is FOUR records: + 4*8 + 6*8). Two repeat runs of
        ours' SFIRST read 2 calls, as the first measurement ([`AE_edr_var1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_var1.out), [`AE_edr_var2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_var2.out)) -- the "timing" doubt
        above was the script. The RE-ASKS rows (no `done`: independent of the offset) and the record-2 A values stand.
        Re-run with the offset fixed: [`AE_edr_scen2.out`](../../evidence/AE_edr_scen2.out).
      📏 **CORRECTED TABLE (2026-12-02, [`AE_edr_scen2.out`](../../evidence/AE_edr_scen2.out)):** RDSEQ (A $00), RDABS sector 20 and 700 (A $FF): ONE handler call
        on BOTH machines; SFIRST / FOPEN: the CF-3300 re-asks for ever, ours 2 calls (the mount's read and the
        directory's, both into $EB95) then $FF. Only the directory reads differ.
      ✅ **FIXED (2026-12-02):** bdos_dskio's Ignore path `call bdd_nr / jr z, bdd_retry` -- bdd_nr (15 B) answers Z when
        the code is NOT READY on a READ (C = 2) and the read's destination (the saved HL's high byte, SP + 9) is
        FAT_MBUF's: an Ignore there goes round again. Room: wps4_mover moved dskrst_fl -> $4720 and bb_dskrst ->
        $46BA (the $75A5 pad 6 -> 22 B, [`AE_edr_moves.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_moves.out)). 🔮 SFIRST / FOPEN re-ask, RDSEQ / RDABS one call, BDOSXE
        green: HIT ([`AE_edr_scen3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_edr_scen3.out): all five as the CF-3300; bdos-acceptance 34/34).
        Subject suites, re-run on a build that did not change during the run (a first run overlapped a rebuild: void):
        bdos / bdos-cfhost / bdos-nobasic 34/34, dossession, fat-error, diskbasic, unit-test (evidence/AE_edr3_*.out).
        **D-EMPTYDRV CLOSED.** Not measured: Retry / Abort on the emptied drive (Abort: the CF-3300 has no disk to
        warm-boot from and stays put), WRSEQ / FCLOSE there.
