- [x] **D-KANJIKANA — In the kanji mode the KANA key types no kana and GRAPH types a bare letter**
      🎚️ TIER 3 — Japanese users cannot type kana after `CALL KANJI`.
      🤖 **AUTONOMOUS** —
      After `CALL KANJI0`, without the input line of D-KANJITYPE. FS-A1WX, FS-A1WSX, FS-A1ST and FS-A1GT, all four the same ([kanjikeys_probe.out](../../evidence/kanjikeys_probe.out), situation `off`):
      - KANA on, then a key: the kana comes full-width (KANA and `3`: あ, two columns); only ー, ゛ and ゜ come half-width. On our MSX2+ and turbo R the cursor stays where it is and nothing shows.
      - GRAPH and a key with a graphic character: nothing. On ours the letter of its two-byte code shows (GRAPH and `1`: `G`).
      To measure before the fix: what `INPUT$`, `INKEY$` and `LINE INPUT` get, SHIFT with KANA for the small kana, katakana (KANA with CAPS), ゛ behind a kana, MSX-DOS, and whether `CHGET` or the editor makes it.
      The other differences of ours in that situation are CTRL+SPACE itself, and three keys at once, where the machine files of the originals add a fourth key.
      ✅ **CLOSED 2026-12-31**: kana typed are full-width in the kanji mode and GRAPH types nothing, codes as on the four originals ([kanjikana_probe.out](../../evidence/kanjikana_probe.out)). They make them in the interrupt, in H.TIMI, so ours does too: the keys are scanned there and what they typed is changed before a program sees it. The text of a function key stays as it is. Found on the way and fixed: the letters `B`, `D`, `E` and others came out as blocks when the work area landed at one place of every eight ([kanjiplace_probe.py](../../evidence/kanjiplace_probe.py)). MSX-DOS in the kanji mode: [D-KANJISYSTEM](../open/D-KANJISYSTEM.md).
