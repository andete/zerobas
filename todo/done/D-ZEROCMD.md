- [x] **D-ZEROCMD — After the media error on an all-zero disk, the next command's lookup raises it again on ours**
      (Filed 2026-12-19 from D-DIRZERODOS.)
      🎚️ TIER 6 — every edge: an unformatted disk left in the drive under MSX-DOS.
      🤖 **AUTONOMOUS** — measure what the VG-8020 reads for the lookup first.
      📏 **MEASURED (evidence/AE_dirzerodos.out):** DIR on an all-zero disk, then a command name (A) typed: the
        VG-8020 + HBD-F1 says "Bad command or file name" without a disk error; ours "Unsupported media type error
        reading drive A" again. The CF-3300's row is its Abort answer, so it does not show this.
      📏 **MEASURED (2026-12-19, evidence/AE_zerocmd.out@a5bdd1314, every FDC command per step):** DIR reads the media sector
        (logical 1) on all three. Then the VG-8020 + HBD-F1's next lookup reads the ROOT's first sector (logical 7)
        and no media sector: it keeps the previous disk's layout, finds the all-zero root empty ("Bad command or
        file name"), and the lookups after it read nothing (the sector held). The CF-3300 reads the media sector
        again at the next lookup and asks again ("Disk error", Abort / Retry / Ignore); ours reads the media sector
        again at every lookup and prints the VG-8020's message again.
      ⚖️ **Which is more correct:** ours. It follows the CF-3300's mount rule (a lookup after the time window reads
        the media sector), which ours follows everywhere; the VG-8020's "Bad command" comes from reading the new
        disk with the old disk's layout (its HBD-F1 keeps the mount across the failed check). Matching it would
        mean keeping a mount that failed its media check: more code, and a wrong layout on a real disk change.
      ➡️ Recommendation for Joost: keep ours (close as measured). Only the message text differs from the
        CF-3300's row, by the D-DIRZERODOS split.
      ✅ **CLOSED (Joost 2026-12-19): "yes, close D-ZEROCMD and keep ours"** -- ours keeps the CF-3300's mount rule
        (the media sector read again at the next lookup); the VG-8020's "Bad command" row stays a recorded
        difference (evidence/AE_zerocmd.out@a5bdd1314).
