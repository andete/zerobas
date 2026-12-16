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
