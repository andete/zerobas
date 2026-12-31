- [ ] **D-KANJITYPE — Typing kanji by their sound in the kanji mode: CTRL+SPACE does nothing on ours**
      🎚️ TIER 3 — Japanese users of the MSX2+ and turbo R (Joost 2026-12-31: "yes, start on kanji").
      🤖 **AUTONOMOUS** — in this order: measure, look for a dictionary with a licence that fits, tell Joost what it costs. Nothing is built, and nothing downloaded, before he has seen that.
      Measured on the FS-A1WX, FS-A1WSX and FS-A1GT, whose screens were the same at every key; the other keys on the FS-A1WSX:
      - CTRL+SPACE after `CALL KANJI` puts an input line in place of the function keys, and a second one takes it away. The cursor of BASIC stays where it is.
      - Letters become hiragana while typing, Latin capitals full-width letters. `nn` is ん, `-` behind a kana is ー. BS, DEL, ESC, left and right edit the line.
      - SPACE converts, also a whole sentence, which comes out in words. SPACE again, or down and up, gives the next and the previous candidate of the word in blue. ESC goes back to the kana.
        Return accepts that word and goes to the next one; typing on accepts everything.
      - F2 makes katakana, F3 half-width katakana, F5 accepts all.
      - A candidate that was chosen comes first the next time.
      - What was accepted arrives as if typed, in Shift-JIS: at the prompt, in `LINE INPUT`, one byte at a time in `INPUT$`, and in MSX-DOS after `CALL SYSTEM`.
      Two parts: the input line, and a dictionary in a ROM of its own, which device 16 of the extended BIOS names: abilities, slot and address, 4 bytes
        ([kanjidev16.out](../../evidence/kanjidev16.out)). The FS-A1FX has a kanji mode and no dictionary: there CTRL+SPACE only makes letters full-width.
      Memory that `CALL KANJI` takes: 546 bytes on the FS-A1FX, 871 and 873 on those with a dictionary, 439 on ours ([kanjimem.out](../../evidence/kanjimem.out)).
      Our kanji ROM has 22 KB free. Never keep lists of candidates from an original: they are its maker's dictionary.
      Dictionaries looked at (2026-12-31, licence texts on the web, nothing downloaded). The best fit is Pubdic+ (Pubdic Project, 1994, `pubdic.p` in FreeWnn's folder PubdicPlus): 44,330 lines, 1.57 MB,
        each with the reading in hiragana, the word, the part of speech and how often it is used. Its own notice allows use, change and sale; the notice goes along and says there is no warranty.
        Read the whole notice before use. Second: Mozc's `dictionary_oss` (BSD, with NAIST's notice for a part), much larger. Not usable: SKK, cannadic, Anthy (GPL or LGPL), JMdict (share-alike).
      Estimated, not measured: 6 to 8 bytes for a word when packed, so 8,000 to 10,000 words in 64 KB and the general part of 28,000 in about 200 KB.
      The interface between the input line and a dictionary (MSX-JE) is published: ASCII, MSX-Datapack volume 2, part 7, chapter 5, from page 473.
