- [x] **D-COPYDRIVE — `COPY "A.TXT" TO "B:"`, a drive without a name, is Bad file name with our disk ROM**
      🎚️ TIER 2 — a common way to copy to the other drive.
      🤖 **AUTONOMOUS** — the reference's answer is measured, the disk ROM's room is the limit.
      Found 2026-12-23 while testing our BASIC with other makers' disk ROMs. With a real disk ROM the name is taken from the source, so
      `COPY "A.TXT" TO "A:"` is a copy to itself: error 5. Our disk ROM answers 56 to both.
      Where: `hk_copy` in `disk/kernel-date.asm`. A blank destination name as eleven `?` gives the source's name in `hkc_df`.
      Measure also: a blank source (`COPY "A:" TO "B:"`), and `COPY "A.TXT" TO ""`.
