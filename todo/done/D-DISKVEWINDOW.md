- [x] **D-DISKVEWINDOW — the disk-error handler runs with the BIOS in page 0 and loses $A8: Retry hangs**
      (Reported 2026-12-16, from a replay of Microsoft's MSXDOS.SYS / COMMAND.COM on C-BIOS 0.34's disk machine with
      our disk ROM.)
      🎚️ TIER 3 — "Abort, Retry, Ignore" after a write-protected or missing disk is a common error path; answering
      Retry never comes back here.
      🤖 **AUTONOMOUS** — a new RAM cell would be Joost's call. As reported: our disk ROM calls the DISKVE handler
      with page 0 on the main ROM; on the references every page is RAM. Microsoft's handler prints its question and
      reads the key through the BIOS (per character BREAKX $00B7, CHSNS $009C, CHPUT $00A2 through CALSLT, the key by
      CHGET $009F). Our console bodies keep the caller's $A8 in one cell, PG_SV_A8 (br_mainin_tmpl in
      [runtime.asm](../../disk/runtime.asm), pg0_mainrom_out in [fat.asm](../../disk/fat.asm)); the nested call
      overwrites it, so the return pages the wrong slot.
      ➡️ When picked up: call the handler with page 0 back on RAM (as the references do: the reported fix with no
      RAM cost), or keep the saved $A8 on the stack across the nested call. Measure first on the CF-3300 which pages
      the handler sees (a handler that prints $A8 and the page-0 slot through BDOS, called on a write-protected disk:
      probes/disk/bdosxe.asm already reaches DISKVE). Then gate the Retry path end to end.
      📎 **2026-12-16, not reproduced on the CF-3300 host** ([`bdosxv.asm`](../../probes/disk/bdosxv.asm) ->
        [`BDOSXV_run1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/BDOSXV_run1.out)): a handler that records $A8, prints through CALSLT ->
        CHPUT, records $A8 again and answers Retry: WRABS and FMAKE on a write-protected disk, RDABS past the end.
        Both machines enter it with $A8 = $FF (every page RAM), keep $FF across the nested call, and come back after
        the Retry. COMMAND.COM's own `COPY` onto a write-protected disk with Microsoft's handler, R then I typed
        ([`WPCOPY_screens1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/WPCOPY_screens1.out)): no hang on either. The report's host was C-BIOS
        0.34's disk machine (C-BIOS as the main ROM); whatever opens the window there is not seen with the CF-3300's
        main ROM. Found on the way: D-DISKVERETRY (the retried call's C), D-DISKVEBLANK (a blank line).
        ➡️ Next: the failing scripts' exact steps on the C-BIOS host from the reporter, or a C-BIOS host machine
        here, are needed before a fix can be judged; the PG_SV_A8 single-cell save is real but unreached on this host.
      ✅ **2026-12-17, DONE: reproduced and fixed.** The separating case is a handler that switches page 1 itself:
        an MSX-DOS whose console calls go $F368 -> the disk ROM's entry -> $F36B returns with page 1 on RAM, and
        bdos_dskio, which called the handler from page 1 (`call jp_hl`), came back into RAM. Microsoft's handler
        and bdosxv.asm's CALSLT one never switch page 1 at the handler's level, so they never showed it; $A8 could not
        either (page 1's ROM and RAM share primary slot 3 on the CF-3300; the secondary slot register tells them
        apart). Measured: the CF-3300 enters the handler with page 1 on RAM (secondary 00), the cbios-disk-rom-4
        build with the disk ROM there (04). Fix: bdd_call enters the handler through $F36B and returns through $F368
        (no RAM cell), and RES_PRINT ($F1C9) starts with $F368, as the CF-3300's $F1C9 returns with the disk ROM in
        page 1 whichever page 1 it got (Microsoft's handler prints through it with page 1 on RAM now).
        📎 Follow-up the same day: RES_PRINT first grew to 16 bytes in RAM, and spec-live's xbblk4.asm (block
        functions under BASIC, no STROUT) stopped finishing; a same-length build with NOPs for the call failed too,
        so something reads or writes $F1D6..$F1D8, which neither our RAM map nor the atlas declares (not found).
        Now RES_PRINT's RAM part is `call $F368 / jp rp_rom` (6 bytes, inside its old 13) and the loop is in the ROM
        (rp_rom, the $4462 pad); disk.asm asserts the 13. ➡️ Who uses $F1D6..$F1D8 is still open.
        [`DSKERR_ownhandler.out`](../../evidence/DSKERR_ownhandler.out): bdosxv.asm --via-bdos SEG, byte for byte the
        CF-3300 on both hosts, the old build never finishing; gated as bdos-acceptance's BDOSXV-SEG.
        [`WPCOPY_screens2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/WPCOPY_screens2.out): Microsoft's COPY onto a write-protected disk
        still answers R and I on both hosts. The reporter's own files, R then I, now screen for screen as the
        CF-3300 (checked locally, not recorded here). Room: f365_iord_tmpl moved to the $41EF pad.
