- [x] **D-KANJIGRAPH — In the kanji mode, PRINT on SCREEN 5 to 8 draws its text on the originals; ours stays invisible**
      🎚️ TIER 3 — reason: a program that turns the kanji mode on and prints on its picture shows no text on ours.
      🤖 **AUTONOMOUS** — measure first, then build it in the kanji driver ROM.
      - Seen on the FS-A1WSX, FS-A1GT and FS-A1FX: after `CALL KANJI0` and `SCREEN 5`, 7 or 8, `PRINT` draws letters in the picture, `CHR$(12)` clears them, and `POS`, `CSRLIN` and `LOCATE` work.
        On ours nothing is drawn and the column stands still.
      - Measured on the FS-A1WSX and FS-A1GT, both the same:
        - **Place.** Row r is lines 16r to 16r+15 (8 lines a row with `KANJI2` and `KANJI3`), column c is 8 dots wide, or 6 with `KANJI1` and `KANJI3`. A blank is drawn too, in the background colour. The dots go into the active
          page (`SET PAGE`), without `PSET`'s logical operation, and the vertical scroll register is ignored.
        - **Size** (`LINLEN`, rows). `SCREEN 5`, 8 and 10 to 12: 32 or 40 by 13, or by 24 interlaced. `SCREEN 6` and 7: 64 or 80. `SCREEN 2` and 4: 32 by 12. `SCREEN 3`: 8 by 3, a letter's dot is one block.
        - **Past the last row** the rows move up inside the picture itself, by copying; the lines below the last row stay. `CHR$(12)` fills the whole picture. `ESC K`, `J`, `L`, `M`, TAB and DEL work.
        - **Kanji**: a blank over one half leaves the other half; one that does not fit goes to the next row. As in the text screen.
        - **Colours**: `SCREEN 6` takes the lowest two bits, `SCREEN 8` and 12 the whole number.
        - **Statements**: `CLS` clears the picture and leaves the column. `WIDTH` is error 5. `CALL KANJI0` leaves the picture, `CALL ANK` goes to the text screen. `INPUT` goes to the text screen first, as without the kanji mode.
      - Still to measure: the colour bytes in `SCREEN 10` and 11, what is written in lines 212 to 215, `SCREEN 3`'s blocks, `KANJI2` in the other modes.
      - To build: our text screen keeps its characters in the page's hidden lines; in a graphics mode that room is the program's, so there the letters are drawn at once and nothing is kept.
      ✅ **CLOSED 2026-12-31**: built in cbios/src/kanji_graph.asm. All 79 programs of [kanjigraph_probe.out](../../evidence/kanjigraph_probe.out) and 125 random ones (kind `kanjigraph`, 3,000 tests) agree with the originals, but for two tests.
      One line above is wrong: the letters do follow the vertical scroll register. The two tests, left as they are: `KEY ON` as the first thing after `SCREEN 7` in `KANJI3`, with the cursor on the last row, leaves four odd lines in the
      picture on the originals; and after `ESC M` in `SCREEN 5` a place in `SCREEN 3` counted as left free. What the originals write in lines 212 to 215 isn't copied either. The later moment at which the text screen is set is D-KANJISCRMOD.
