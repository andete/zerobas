- [x] **D-WPABORT2 — Abort after an Ignored write-protect error: the references ask a second time; ours goes to A>**
      (Reported 2026-12-18 by the companion DOS project, script cmd_open_wp; not yet measured here.)
      🎚️ TIER 4 — an error path: the disk-error question's sequence after Ignore then Abort.
      🤖 **AUTONOMOUS** — measure on the CF-3300.
      📋 Their report: COPY onto a write-protected disk, answered R, I, A: the references ask a fourth time, and a
        second A ends it. The second question is raised inside $50A9 at the warm boot (HL = $D606), which writes back
        the sector the Ignore left unwritten, and the disk refuses again. On ours the A returns to A> at once.
      📏 **MEASURED (2026-12-18, [AE_wpabort.out](../../evidence/AE_wpabort.out), [wpabort_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/wpabort_probe.py)):**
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
      ✅ **DONE (2026-12-18), +4 B net, no carve:** placed by function (Joost: look for the synergy, not a carve).
        DSKRST is the same job as $50A9: measured ([AE_dskrst50.out](../../evidence/AE_dskrst50.out),
        [dskrst50_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/dskrst50_probe.py)), the CF-3300's $509F enters $50A9 with the same return
        address and HL = $0080, and $50A9 leaves the DTA alone (a program's SETDTA $9000 survives the warm start).
        So k_509F is `DTA := $0080` running into $50A9, and the write-back moved from DSKRST's own wrapper (dskrst_fl,
        13 B, deleted, with dta_80) into imf_clean, shared by $50A9 / $509F / $F37D's bb_dskrst (which keeps its own A = 0 tail).
        imf_clean returns A = $FF, the stub's $F346 value, so the $50A9..$50C4 window fits the call. Room in the
        $4720 region came from FSIZE: its exits are the shared ds_none (A = $FF, HL = $00FF, Cy) and fw_hl0 (A = HL
        = 0, `xor a`'s flags), so its private tail (6 B) went; rnd_parse's type test `sub 3 / inc a`; hl_shr1 / mpd_ret moved below $46BA.
        After: COPY onto the write-protected disk asks four times on both, the fourth inside $50A9 at the warm
        start, and the second $50A9 writes nothing ([AE_wpabort_after.out](../../evidence/AE_wpabort_after.out)).
        Left: the CF writes the FAT in one 3-sector call (B = 3 at DISKVE), ours a sector per call (B = 1).
