- [ ] **D-KANJIGRAPH — In the kanji mode, PRINT on SCREEN 5 to 8 draws its text on the originals; ours stays invisible**
      🎚️ TIER 3 — reason: a program that turns the kanji mode on and prints on its picture shows no text on ours.
      🤖 **AUTONOMOUS** — measure first, then build it in the kanji driver ROM.
      - Seen on the FS-A1WSX, FS-A1GT and FS-A1FX: after `CALL KANJI0` and `SCREEN 5`, 7 or 8, `PRINT` draws letters in the picture, `CHR$(12)` clears them, and `POS`, `CSRLIN` and `LOCATE` work.
        On ours nothing is drawn and the column stands still.
      - To measure: colours, `LINLEN` (64 in `SCREEN 7`), wrapping and scrolling, the page set by `SET PAGE`, `SCREEN 2` to 4 and 6 and 10 to 12, `INPUT`, `CLS`, `KANJI1` to 3, errors, and the way back to the text screen.
