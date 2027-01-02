- [x] **D-INITMOMENT — MSX2: cartridges start 7 ms after the timer interrupt, on the NMS 8250 19.5 ms**
      🎚️ TIER 5 — reason: no program is known to need it; the moment was chosen because most games ran with it.
      🤖 **AUTONOMOUS** — cbios/src/main.asm waits before a cartridge's INIT: 11.1 ms on MSX1, 7.2 on MSX2, 6.0 on MSX2+ and turbo R. The value of MSX2 was the one at which most of the collection
      started, and was measured before the calls that set a screen mode waited for the end of the picture ([modeframe_probe](../../probes/bios/modeframe_probe.py)).
      Now try the NMS 8250's own moment and judge it with the cartridges of a collection run. Measure the HB-F700P's as well.
      ✅ **CLOSED 2027-01-01**: an MSX2 calls INIT two rows before the end of the picture, as six originals do ([initmoment_probe.out](../../evidence/initmoment_probe.out)). On the MSX2+ and the turbo R
      about ten cartridges did worse with that moment, and the FS-A1WSX, FS-A1ST and FS-A1GT make their first call about 6 ms after the interrupt, as ours: they keep it.
