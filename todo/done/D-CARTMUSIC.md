- [x] **D-CARTMUSIC — A cartridge whose music routine goes wrong**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — MSX1; it reads RAM from `$F000` that nothing has cleared. See what the originals have there at that moment, and whether the cartridge fails there too.
      ✅ **CLOSED 2026-12-29**: the program's own fault, and it needs a matching moment. Its music routine takes 1 ms and can't stand being called again before it is done.
      When the first frame interrupt comes within that time it fails: on the VG-8020, the VG-8020/20 and the HX-10 as on `zerobas_MSX1_EU`. The HB-75P and the
      NMS 8250 fall just outside it, as do our Japanese and MSX2 machines.
