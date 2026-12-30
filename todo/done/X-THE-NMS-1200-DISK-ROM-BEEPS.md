- [x] **The NMS 1200 disk ROM beeps at boot (R0 = $55 at a cartridge's INIT); zerobas's does not**
      🎚️ TIER 6 — a boot-state register only a cartridge's INIT
      🤖 **AUTONOMOUS** — lifted from D-ENTRYTIERS; picked up by tier.
      can read before anything else writes the PSG; pinned in biosl_run.py's ALLOW.
      (Lifted out of D-ENTRYTIERS on 2026-11-23 when that umbrella closed.)
      ✅ **CLOSED 2026-12-31**: every original with a disk ROM beeps once, just after it looked at CTRL and SHIFT; ours too now (evidence/startbeep_probe.out). R0 is $55 with it.
