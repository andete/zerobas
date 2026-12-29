- [x] **D-LINE593C — 35 Arabic cartridges call `$593C`, a line; ours had other code there**
      🎚️ TIER 1 — happy path: a cartridge does not start.
      🤖 **AUTONOMOUS** — They call the address through `CALSLT` with BC, DE and `GXPOS`, `GYPOS` set. Which of them crashed changed with every new layout of our ROM.
      ✅ **CLOSED 2026-12-29**: six originals draw the same line as `LINE` does ([cartentry2_probe.out](../../evidence/cartentry2_probe.out)); ours does so now at that address, in every generation. Seven cartridges that crashed in this run start again.
