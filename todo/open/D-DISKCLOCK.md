- [ ] **D-DISKCLOCK — The disk ROM does not use the MSX2 clock chip**
      🎚️ TIER 3 — filed 2026-12-22, seen while testing the BLT disk calls.
      🔭 **SCOUT-THEN-ASK** — the disk ROM is the hard budget (93 B free): measure what it costs, then ask Joost.
      On our MSX2 and MSX2+ machines the disk ROM asks the date at start-up, and GDATE and GTIME do not follow the clock. The three
      MSX2 references never ask. They give the clock chip's date and time in GDATE and GTIME, and in the files they write
      (docs/bdos/SYSTEM.md, "With a clock chip"). The CF-3300, our MSX1 reference, has no clock chip and asks.
      Open: how the references' disk ROMs decide that there is a clock chip.
