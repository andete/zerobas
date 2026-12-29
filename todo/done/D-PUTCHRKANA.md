- [x] **D-PUTCHRKANA — sub-ROM PUTCHR with the Z flag clear converts romaji to kana; ours puts the letter in as it is**
      🎚️ TIER 5 — kana typing on Japanese MSX2 and up; our main ROM has none yet.
      🤖 **AUTONOMOUS** — measurable on the FS-A1, HB-F1XD and FS-A1WX.
      Reported by C-BIOS, 2026-12-23. With Z set the character goes into the key buffer unchanged, as ours does. With Z clear a letter waits in a state
      of its own (bit 7 of MODE is set for some); other characters go in as they are. Belongs with kana typing as a whole.
      ✅ **CLOSED 2026-12-29**: PUTCHR turns letters into kana as on the HB-F1XD, FS-A1WSX and FS-A1GT: the complete table, each waiting state with each character ([romaji_probe.out](../../evidence/romaji_probe.out), 426 of 426 rows on MSX2, MSX2+ and turbo R).
