- [x] **D-START7D17 — A homemade disk ROM starts BASIC at $7D17, where ours had other code**
      🎚️ TIER 1 — happy path: a finished cartridge does not start.
      🤖 **AUTONOMOUS** — Found by the second run over the cartridges: a picture on the FS-A1GT and the NMS 8250, an empty blue screen on ours, on every generation from MSX2 up. The run on MSX2 had counted it as "both run".
      ✅ **CLOSED 2026-12-29**: our start-up routine stands at that address now, and does what six originals do there ([startentry_probe.out](../../evidence/startentry_probe.out)).
