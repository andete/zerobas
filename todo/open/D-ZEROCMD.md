- [ ] **D-ZEROCMD — After the media error on an all-zero disk, the next command's lookup raises it again on ours**
      (Filed 2026-12-19 from D-DIRZERODOS.)
      🎚️ TIER 6 — every edge: an unformatted disk left in the drive under MSX-DOS.
      🤖 **AUTONOMOUS** — measure what the VG-8020 reads for the lookup first.
      📏 **MEASURED (evidence/AE_dirzerodos.out):** DIR on an all-zero disk, then a command name (A) typed: the
        VG-8020 + HBD-F1 says "Bad command or file name" without a disk error; ours "Unsupported media type error
        reading drive A" again. The CF-3300's row is its Abort answer, so it does not show this.
      ➡️ NEXT: log the FDC commands of the typed command's lookup on the VG-8020 and the CF-3300 (does it read the
        disk at all, or answer from what the failed DIR left held?).
