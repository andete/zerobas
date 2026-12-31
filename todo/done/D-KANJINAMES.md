- [x] **D-KANJINAMES — In the kanji mode a kanji in a file name loses its second half to the capitals**
      🎚️ TIER 4 — a file name in kanji becomes another name, on the screen and on other machines.
      🤖 **AUTONOMOUS** — measured on the FS-A1WSX and the FS-A1GT, which agree; without `CALL KANJI` or after `CALL ANK` ours is as they are.
      - After `CALL KANJI` a byte of $80–$9F or $E0–$FC in a name keeps the byte behind it as it is: $82 $61 stays $82 $61, where ours stores $82 $41. The next one is a capital again: $9A `zz` is $9A `zZ`.
      - A first half in the last place of the eight or of the three characters: error 67 when a file is made, 53 when one is looked for, 65 as the new name of `NAME`.
      - How the originals know: four bytes at $F30F-$F312, two ranges of first halves, which `CALL KANJI` fills and `CALL ANK` clears. The calls of `$F37D` follow them too, on all six.
      ✅ **CLOSED 2026-12-31**: done the same way. The search makes the capitals once, before it looks, and compares byte for byte, so a file stored with small letters is not found, as on the originals.
      Found on the way and repaired: FMAKE through `$F37D` from a BASIC program, with no place in the directory, stopped the program with `Too many files` where the originals answer $FF; and `CALL KANJI` left the print column
      as it was. Checks: [kanjinames](../../probes/basic/answers/kanjinames.msx2p.out), [kanjitable](../../probes/basic/answers/kanjitable.out) and [kanjifcb](../../probes/basic/answers/kanjifcb.out).
