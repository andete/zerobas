- [x] **D-IC1RESTART — ic1 and ic1a: the machine starts again, or stays blue on MSX2+**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — our MSX2 with the drives built in runs it since the interrupt takes less stack ([D-INTSTACK](../done/D-INTSTACK.md)). With the two-drive cartridge it still starts again after a while, and our MSX2+ goes blue after the picture. Look at the screen only: the disk's `FRAY.DOS` is probably MSX-DOS itself.
      It runs with one drive on our MSX2, with a maker's disk ROM on our MSX2, and with our disk ROM (one drive or two) on an NMS 8220.
      Not the cause: what is in RAM at power-on, the motor's switch-off, an empty `B:`, the top of memory.
      ✅ **CLOSED 2026-12-29**: both are turbo R programs. On our turbo R they run on to their menu as on the FS-A1GT; on MSX2 and MSX2+ the originals stay at the first picture for ever.
