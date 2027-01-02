- [x] **D-STARTCLEA — Without a drive the start-up did not call `H.CLEA`, `H.LOPD` and `H.FINP`**
      🎚️ TIER 5 — a cartridge that waits for one of these three hooks to start.
      🤖 **AUTONOMOUS** — The originals call `H.RUNC`, `H.CLEA`, `H.LOPD`, `H.STKE` and `H.FINP` before the first prompt ([record](../../evidence/stkeboot_probe.out)); ours without a disk ROM called only `H.RUNC` and `H.STKE`.
      ✅ **CLOSED 2026-12-29**: the start-up runs the same reset as `RUN`. Check: [stkeboot_probe.py](../../probes/start/stkeboot_probe.py), 32 of 32 starts.
