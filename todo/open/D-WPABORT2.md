- [ ] **D-WPABORT2 — Abort after an Ignored write-protect error: the references ask a second time; ours goes to A>**
      (Reported 2026-12-18 by the companion DOS project, script cmd_open_wp; not yet measured here.)
      🎚️ TIER 4 — an error path: the disk-error question's sequence after Ignore then Abort.
      🤖 **AUTONOMOUS** — measure on the CF-3300.
      📋 Their report: COPY onto a write-protected disk, answered R, I, A: the references ask a fourth time, and a
        second A ends it. The second question is raised inside $50A9 at the warm boot (HL = $D606), which writes back
        the sector the Ignore left unwritten, and the disk refuses again. On ours the A returns to A> at once.
      ➡️ NEXT: the same answers on both machines with bp at DISKVE's handler (registers and stack): which DSKIO call
        raises the fourth question, from which caller; whether ours keeps the unwritten sector dirty after an Ignore
        (D-DISKVERETRY's buffer rules) and flushes it at the warm boot ($50A9).
