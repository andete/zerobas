- [x] **D-DISKVEBLANK — a repeated "Abort, Retry, Ignore" gets a blank line before it on the CF-3300 only**
      (Found 2026-12-16 measuring D-DISKVEWINDOW.)
      🎚️ TIER 3 — the screen of a common error (a write-protected disk) under MSX-DOS differs: the same
      MSXDOS.SYS handler prints its message one line lower on the CF-3300 after an answered prompt.
      🤖 **AUTONOMOUS** — [`WPCOPY_screens1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/WPCOPY_screens1.out): `COPY AUTOEXEC.BAT X.TXT` on a
      write-protected disk, R then I typed. CF-3300: message, "Abort, Retry, Ignore? R", a blank row, the message
      again, "... I", a blank row, the message again. zerobas: the same rows with no blank ones. The first message
      is preceded by one blank row on both.
      ➡️ When picked up: the handler is Microsoft's on both machines, so the difference is in what our side leaves
      it -- the console's logical column ($F237), CSRX, or what the BDOS prints itself around the handler call.
      Measure those cells at the handler's entry (bdosxv's handler can record them) on both.
      ✅ **Done (2026-12-17).** The cause was not a console cell: after the answer key, Microsoft's handler calls
      two disk-ROM entries directly, with page 1 on the disk ROM: $5445 (CONIN, the key with its echo), then
      $5183, which prints CR LF and returns A = $0A, F = $44, BC/DE/HL/IX/IY kept (measured on the CF-3300).
      Ours had no entry at $5183; it was the middle of a loop that printed nothing and changed H. `k_5183`
      (disk/kernel.asm) is now pinned there; `ms_cvs` and `hkm_io` moved to the $553C and $5E10 pads to make
      room. Both zerobas hosts now give the CF-3300's COPY screen row for row, and the new CRLFX row of
      bdos-acceptance records the entry's registers and cursor (0 of 16 bytes differ on both hosts).
      Evidence: [`CRLF5183_regs.out`](../../evidence/CRLF5183_regs.out). Docs: disk/docs/fixed/5183.md.
