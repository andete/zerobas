- [ ] **D-DISKVEWINDOW — the disk-error handler runs with the BIOS in page 0 and loses $A8: Retry hangs**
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
        [`BDOSXV_run1.out`](../../evidence/BDOSXV_run1.out)): a handler that records $A8, prints through CALSLT ->
        CHPUT, records $A8 again and answers Retry: WRABS and FMAKE on a write-protected disk, RDABS past the end.
        Both machines enter it with $A8 = $FF (every page RAM), keep $FF across the nested call, and come back after
        the Retry. COMMAND.COM's own `COPY` onto a write-protected disk with Microsoft's handler, R then I typed
        ([`WPCOPY_screens1.out`](../../evidence/WPCOPY_screens1.out)): no hang on either. The report's host was C-BIOS
        0.34's disk machine (C-BIOS as the main ROM); whatever opens the window there is not seen with the CF-3300's
        main ROM. Found on the way: D-DISKVERETRY (the retried call's C), D-DISKVEBLANK (a blank line).
        ➡️ Next: the failing scripts' exact steps on the C-BIOS host from the reporter, or a C-BIOS host machine
        here, are needed before a fix can be judged; the PG_SV_A8 single-cell save is real but unreached on this host.
