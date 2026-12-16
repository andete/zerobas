- [ ] **D-DISKVEBLANK — a repeated "Abort, Retry, Ignore" gets a blank line before it on the CF-3300 only**
      (Found 2026-12-16 measuring D-DISKVEWINDOW.)
      🎚️ TIER 3 — the screen of a common error (a write-protected disk) under MSX-DOS differs: the same
      MSXDOS.SYS handler prints its message one line lower on the CF-3300 after an answered prompt.
      🤖 **AUTONOMOUS** — [`WPCOPY_screens1.out`](../../evidence/WPCOPY_screens1.out): `COPY AUTOEXEC.BAT X.TXT` on a
      write-protected disk, R then I typed. CF-3300: message, "Abort, Retry, Ignore? R", a blank row, the message
      again, "... I", a blank row, the message again. zerobas: the same rows with no blank ones. The first message
      is preceded by one blank row on both.
      ➡️ When picked up: the handler is Microsoft's on both machines, so the difference is in what our side leaves
      it -- the console's logical column ($F237), CSRX, or what the BDOS prints itself around the handler call.
      Measure those cells at the handler's entry (bdosxv's handler can record them) on both.
