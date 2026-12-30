- [x] **D-DEADIF — The check for unused code does not see through every `IF`**
      🎚️ APPARATUS — unused bytes can stay unnoticed; it never reports used code.
      🤖 **AUTONOMOUS** — [check_dead_code.py](../../tools/check_dead_code.py) looks at the code before a label to see whether it runs on into it. When that code ends in an `ENDIF` whose `IF` is before an earlier label, it takes the label as used.
      Left: read the `IF`s over the whole file. In September this concerned 24 places, and the ones that could be decided hid no bytes. There are more `IF`s now, one for each generation of MSX: count again first, and close this when nothing comes out.
      ✅ **CLOSED 2026-12-30**: counted again: 15 such places in the main ROM, none in the disk ROM. With all fifteen taken as ending there, the check still finds no unused code.
