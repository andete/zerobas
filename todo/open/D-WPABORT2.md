- [ ] **D-WPABORT2 — Abort after an Ignored write-protect error: the references ask a second time; ours goes to A>**
      (Reported 2026-12-18 by the companion DOS project, script cmd_open_wp; not yet measured here.)
      🎚️ TIER 4 — an error path: the disk-error question's sequence after Ignore then Abort.
      🤖 **AUTONOMOUS** — measure on the CF-3300.
      📋 Their report: COPY onto a write-protected disk, answered R, I, A: the references ask a fourth time, and a
        second A ends it. The second question is raised inside $50A9 at the warm boot (HL = $D606), which writes back
        the sector the Ignore left unwritten, and the disk refuses again. On ours the A returns to A> at once.
      📏 **MEASURED (2026-12-18, [AE_wpabort.out](../../evidence/AE_wpabort.out), [wpabort_probe.py](../../evidence/wpabort_probe.py)):**
        COPY SRC.TXT DST.TXT onto a write-protected disk (the session's image re-inserted read-only), answered R, I,
        A, A. The CF-3300 asks four times: (1) the directory sector write (sector 9), R; (2) the same again, I; (3)
        DST's data sector ($2B0), A; then at the warm start the MSX-DOS kernel calls $50A9 (HL $D606, return $D7CE)
        and inside it the FAT image ($E595) goes out, 3 sectors from sector 1, write-protected again: (4), A. The
        kernel calls $50A9 again at the next warm start, which writes nothing and returns: no fifth question. Ours
        asks (1)-(3) the same and enters $50A9 at the same moment, but its $50A9 (w50a9_stub) writes nothing: A>
        after the third. The dirty FAT image (IMG_ST bit 7) stays in RAM.
      📐 **DESIGN:** $50A9 writes a dirty FAT image, clearing bit 7 FIRST so an Abort during that write re-enters
        $50A9 at the next warm start with nothing to write (as the CF-3300's second $50A9). img_flush itself keeps
        bit 7 on a failure (our choice since c25c9cb97; img_load relies on it), so a separate entry: imf_w50 beside
        img_flush (BC kept; IMG_ST bit 7 tested and cleared; img_flush's write past its own test; then the stub's
        `ld a,$FF / ld (DOS_F346),a`, moved out of the $50A9..$50C4 window to make room for the call there).
        Unmeasured, left alone: whether the CF-3300's $50A9 also writes a held data sector (our dbuf_flush).
      💰 PRICE: about 18 B (imf_w50) in a ROM with none free; the window then has room. Needs a carve.
      ➡️ NEXT: the same answers on both machines with bp at DISKVE's handler (registers and stack): which DSKIO call
        raises the fourth question, from which caller; whether ours keeps the unwritten sector dirty after an Ignore
        (D-DISKVERETRY's buffer rules) and flushes it at the warm boot ($50A9).
