- [ ] **D-DISKVERETRY — a retried disk error reaches the handler with C = $0C | write on the CF-3300 only**
      (Found 2026-12-16 measuring D-DISKVEWINDOW.)
      🎚️ TIER 6 — a handler that tells errors apart by C sees a different code on its second call; Microsoft's
      handler prints the same text for both (WPCOPY_screens1.out), so nothing visible was found.
      🤖 **AUTONOMOUS** — measured by [`bdosxv.asm`](../../probes/disk/bdosxv.asm) ->
      [`BDOSXV_run1.out`](../../evidence/BDOSXV_run1.out): the handler answers Retry on an operation's first call and
      Ignore on its second. First call, both machines: WRABS on a write-protected disk C=$01, FMAKE there C=$01,
      RDABS past the disk's end C=$02. Second call: CF-3300 C=$0D, $0D, $0C; zerobas C=$01, $01, $02. A, B, D, E,
      $A8 and the BDOS's answers agree.
      ➡️ When picked up: measure what the retried transfer itself returns (is $0C the CF-3300's DSKIO code on the
      retry, e.g. a seek error, or a flag for "retried"?) before choosing; bdd_hand in
      [kernel-rdblk.asm](../../disk/kernel-rdblk.asm) builds C. Then gate BDOSXV (it is allowlisted until then).
