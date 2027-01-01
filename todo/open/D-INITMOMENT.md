- [ ] **D-INITMOMENT — MSX2: cartridges start 7 ms after the timer interrupt, on the NMS 8250 19.5 ms**
      🎚️ TIER 5 — reason: no program is known to need it; the moment was chosen because most games ran with it.
      🤖 **AUTONOMOUS** — cbios/src/main.asm waits before a cartridge's INIT: 11.1 ms on MSX1, 7.2 on MSX2, 6.0 on MSX2+ and turbo R. The value of MSX2 was the one at which most of the collection
      started, and was measured before the calls that set a screen mode waited for the end of the picture ([modeframe_probe](../../evidence/modeframe_probe.py)).
      Now try the NMS 8250's own moment and judge it with the cartridges of a collection run. Measure the HB-F700P's as well.
