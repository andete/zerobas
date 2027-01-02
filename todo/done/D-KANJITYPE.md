- [x] **D-KANJITYPE — Typing kanji by their sound in the kanji mode: done but for the last checks**
      🎚️ TIER 3 — Japanese users of the MSX2+ and turbo R (Joost 2026-12-31: "yes, start on kanji").
      🤖 **AUTONOMOUS** — Joost said yes to the plan at the end (2026-12-31): slot 0-3, slot 0 expanded on our MSX2+, `CALL KANJI` up to 871 bytes.
      Measured on the FS-A1WX, FS-A1WSX and FS-A1GT, whose screens were the same at every key; the other keys on the FS-A1WSX:
      - CTRL+SPACE after `CALL KANJI` puts an input line in place of the function keys, and a second one takes it away. The cursor of BASIC stays where it is.
      - Letters become hiragana while typing, Latin capitals full-width letters. `nn` is ん, `-` behind a kana is ー. BS, DEL, ESC, left and right edit the line.
      - SPACE converts, also a whole sentence, which comes out in words. SPACE again, or down and up, gives the next and the previous candidate of the word in blue. ESC goes back to the kana.
        Return accepts that word and goes to the next one; typing on accepts everything.
      - F2 makes katakana, F3 half-width katakana, F5 accepts all.
      - A candidate that was chosen comes first the next time.
      - What was accepted arrives as if typed, in Shift-JIS: at the prompt, in `LINE INPUT`, one byte at a time in `INPUT$`, and in MSX-DOS after `CALL SYSTEM`.
      The table from letters to kana: 3,113 inputs, the same on the FS-A1WX, FS-A1WSX, FS-A1ST and FS-A1GT ([kanjiroma_probe.out](../../evidence/kanjiroma_probe.out)). A lone `x` is ー, `n` before
        another consonant and `nn` are ん; letters that cannot become a kana stay letters, with all that follow (`bda` is ｂｄａ).
      Every key with every modifier in eight situations, 5,432 tests: the same on those four machines ([kanjikeys_probe.out](../../evidence/kanjikeys_probe.out), one line for the keys that do the same). Left out:
        SHIFT+CTRL+F1 and SHIFT+GRAPH+F1, whose result depends on the speed of the machine.
      Two parts: the input line, and a dictionary in a ROM of its own, which device 16 of the extended BIOS names: abilities, slot and address, 4 bytes
        ([kanjidev16.out](../../evidence/kanjidev16.out)). The FS-A1FX has a kanji mode and no dictionary: there CTRL+SPACE only makes letters full-width.
      Memory that `CALL KANJI` takes: 546 bytes on the FS-A1FX, 871 and 873 on those with a dictionary, 439 on ours ([kanjimem.out](../../evidence/kanjimem.out)).
      Our kanji ROM has 22 KB free. Never keep lists of candidates from an original: they are its maker's dictionary.
      Dictionaries looked at (2026-12-31, licence texts on the web, nothing downloaded). The best fit is Pubdic+ (Pubdic Project, 1994, `pubdic.p` in FreeWnn's folder PubdicPlus): 44,330 lines, 1.57 MB,
        each with the reading in hiragana, the word, the part of speech and how often it is used. Its own notice allows use, change and sale; the notice goes along and says there is no warranty.
        Both notices read in full: an MIT-style text; the copyright line and the permission go along with the data. Downloaded with Joost's yes on 2026-12-31, not in the repo yet.
        Second: Mozc's `dictionary_oss` (BSD, with NAIST's notice for a part), much larger. Not usable: SKK, cannadic, Anthy (GPL or LGPL), JMdict (share-alike).
      Joost, 2026-12-31: the dictionary should match the original in what it supports. So the same abilities (sentences, words with their endings, names, places, remembering a choice);
        the words and their order come from Pubdic+ only, never from an original.
      Measured with a trial packing in blocks of 512 bytes, unpacked again and compared: all 43,936 words 311 KB; without names, places, biology and computing 33,980 words, 238 KB;
        the most used words of all kinds: 9,310 in 64 KB, 18,320 in 128 KB, 36,255 in 256 KB. The tables for word endings and the program that searches come on top.
      The aim (Joost, 2026-12-31: "something compatible with reference systems"): a program that uses MSX-JE finds ours in the same way and gets the same kind of answers; the same keys, screen and steps;
        a ROM of its own named by device 16; memory use and remembered choices as measured on the originals. The size of the ROM follows from that and is no question for Joost.
      To compare with: the National FS-4500 and FS-4700F have a dictionary chip of their own (106 KB compressed) beside a 32 KB window for the program; the Sony HB-F1XDJ, HB-F1XV and HBI-J1 one ROM with
        switched banks and SRAM in a 64 KB window; the Panasonics the firmware ROM, with SRAM (openMSX's machine descriptions, file sizes).
      The interface between the input line and a dictionary (MSX-JE) is published; described in [MSX-JE](../../docs/concepts/msx-je.md). The four Panasonics have every ability of it, adding words included.
      The calls of that interface, 51 programs, the same on the four Panasonics ([msxje_probe.out](../../evidence/msxje_probe.out)): the order of the calls, every drawing code, the ends of the lists, the groups, and what an accepted word does.
        `python3 probes/kanji/msxje_probe.py --check MACHINE` compares ours once there is a dictionary.
      The calls of MSX-JE change none of BASIC's published cells, and a choice that was accepted is still first after power off and on (same file). The Panasonics have 16 or 32 KB of battery memory for all their software.

      **The plan**
      - **Slot 0-3 for the dictionary**, as on the Sony HB-F1XDJ and HB-F1XV. On our turbo R it is free. On our MSX2+ slot 0 becomes an expanded slot, with the main ROM in 0-0, as on all Sony and Panasonic machines that
        have a dictionary. Tried with a dummy ROM there: the kanji, printer and MSX-DOS checks pass on both. The Panasonics have it in 3-3, where ours has the disk ROM.
      - **One ROM with switched banks of 8 KB and 8 KB of battery memory** (openMSX's ASCII8SRAM8, a type that cartridges have too, so the same file also works as a cartridge). It holds the words, the search
        and the calls of MSX-JE.
      - **The input line in the kanji driver ROM** (3-0, 22 KB free), as a program that uses MSX-JE. Without a dictionary it does what the FS-A1FX does: letters become full-width, nothing converts.
      - **RAM: no new fixed address.** The dictionary works in the memory of the program that calls it and in its battery memory. `CALL KANJI` takes 503 bytes now, below HIMEM; with the input line at most the 871 of
        the FS-A1WX. A machine that never says `CALL KANJI` loses nothing.
      - **The words** come from Pubdic+, with its notice beside the licence.

      **The steps**
      1. The words and the way to choose them: `cbios/tools/kanji_words.py`, which packs the words, reads them back as the ROM will, and converts sentences. 38 of 53 test sentences come out right at once
         (2026-12-31); most others only have another word with the same sound first. A sentence needs 37 lookups on average, 76 at most in the test, and lists that fit in a work area of 512 bytes.
      2. The packed words: `cbios/src/kanji_words.bin` (320 KB) with Pubdic+'s notice. Done.
      3. The dictionary's ROM, `cbios/src/kanji_dict.asm`, 8 KB: done, with remembered choices and added words in the battery memory. On our MSX2+ and turbo R with the ROM in slot 0-3 (a trial machine) the 100 programs
         of [msxje_probe](../../evidence/msxje_probe.out) give the originals' answers, but for 123 of 911 rows, where our words differ ([msxje_ours.out](../../evidence/msxje_ours.out)).
         Time on the machine: 0.03 s a key (FS-A1WSX 0.046), the space key 0.25 to 0.45 s (0.24 to 0.37), the next candidate the first time up to 0.9 s (0.13), then up to 0.3 (0.3). `tests/test_kanji_dict.py`.
      4. The input line in the kanji driver ROM, `cbios/src/kanji_line.asm`: done. The same 217 situations as the FS-A1WSX and the FS-A1GT ([kanjiline_probe](../../evidence/kanjiline_probe.out)): programs that clear
         the screen, switch the keys or the mode, or read slowly, and the colours of its row. Of 5,432 key presses 205 differ on the turbo R: rare combinations of SHIFT with CTRL or GRAPH, and other words
         of our dictionary. `CALL KANJI` takes 832 bytes on the MSX2+.
      5. The machine files with slot 0-3, on the MSX2+ with slot 0 expanded: done, also C-BIOS's own openMSX files; `make kanjitype-acceptance`. Not in the blueMSX and RuMSX files: those can't be tried here.
      6. Pages: msx-je.md, kanji.md, known-differences.md: done.
      ✅ **CLOSED 2026-12-31**: kanji can be typed on the MSX2+ and turbo R, all suites green on GitHub and here. Differences that stay: [kanji.md](../../docs/concepts/kanji.md).
