- [ ] **D-CARTMUSIC — A cartridge whose music routine goes wrong**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — MSX1; it reads RAM from `$F000` that nothing has cleared. See what the originals have there at that moment, and whether the cartridge fails there too.
