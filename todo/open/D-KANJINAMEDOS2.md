- [ ] **D-KANJINAMEDOS2 — MSX-DOS 2: a file name of eight characters that ends in half a kanji**
      🎚️ TIER 6 — reason: only a program that cuts a kanji in two makes such a name.
      🤖 **AUTONOMOUS** — seen on the FS-A1GT and our turbo R in the kanji mode; measure again first.
      - A name whose eighth byte is the first half of a kanji: the FS-A1GT lists it as `AAAAAAA .B`, ours as `AAAAAAA` without the extension.
      - Seven letters and `CHR$(&H82)+CHR$(8)`: error 59 on the FS-A1GT, ours makes the file.
