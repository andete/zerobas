- [x] **D-KANJIEDIT — kanji text screen: printing over halves of kanji, and editing around one that did not fit**
      🎚️ TIER 4 — reason: seen only in `CALL KANJI`, on lines with kanji at a row's end or half overwritten.
      🤖 **AUTONOMOUS** — measured on the FS-A1WSX; ours differs in 14 of the cases tried.
      1. A letter or kanji PRINTed over half a kanji: the original leaves the other half on the screen, ours blanks it. Typed ones blank it on both, except the half behind a typed kanji.
      2. BS, DEL and INS near a kanji that did not fit in the last column: the original takes the free cell away with it or puts it back; ours tears the kanji.
      3. INS of a kanji in the last column loses the character behind it on ours.
      4. BS, DEL, INS, a cursor key or a control code after the first byte of a kanji.
      ✅ **CLOSED 2026-12-30**: all four repaired. The editor lays the line out again after each INS and DEL, as the originals do; 24 new cases in [kanjitext_probe](../../probes/kanji/kanjitext_probe.py), 122 of 122 on four of our machines. Left as they are, in [kanji](../../docs/concepts/kanji.md): a lone first half before a control key, a kanji inserted at the end of the last line.
