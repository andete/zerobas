- [ ] **D-PUTCHRKANA — sub-ROM PUTCHR with the Z flag clear converts romaji to kana; ours puts the letter in as it is**
      🎚️ TIER 5 — kana typing on Japanese MSX2 and up; our main ROM has none yet.
      🤖 **AUTONOMOUS** — measurable on the FS-A1, HB-F1XD and FS-A1WX.
      Reported by C-BIOS, 2026-12-23. With Z set the character goes into the key buffer unchanged, as ours does. With Z clear a letter waits in a state
      of its own (bit 7 of MODE is set for some); other characters go in as they are. Belongs with kana typing as a whole.
