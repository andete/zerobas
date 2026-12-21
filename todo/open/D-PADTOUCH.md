- [ ] **D-PADTOUCH — Touch pad: C-BIOS's GTPAD freezes the position at first touch; PAD(0) stays -1 after pen-up**
      🎚️ TIER 6 — every edge (filed 2026-12-21); no title known to need it.
      🤖 **AUTONOMOUS** — measured with the rig (rigfw board as the host mouse, windowed openMSX,
        evidence/rigfw_window_probe.py touchpad), same script on both machines, 2026-12-21:
        - VG-8020 ([`rigfw_window_touchpad_vg_1221.out`](../../evidence/rigfw_window_touchpad_vg_1221.out)): touch -> PAD(0) -1,
          position follows the moves (8,8 -> 44,32 -> 12,10); pen up -> PAD(0) 0, position kept.
        - zerobas on C-BIOS 0.35 ([`rigfw_window_touchpad_zb_1221.out`](../../evidence/rigfw_window_touchpad_zb_1221.out)): touch ->
          PAD(0) -1 and position 4,5; the moves do not change it, and PAD(0) stays -1 after the pen lifts.
        - The switch (PAD(3)) agrees on both, so the window, focus and grab work (the kwsweep carry row holds).
      The earlier agreeing zerobas run (evidence/rigfw_window_touchpad_zb_after_run.out, 2026-09-27) measured
      zerobas-tape's GTPAD, before the main ROM moved to C-BIOS's cassette and device BIOS; C-BIOS's GTPAD
      (cbios/src/main.asm `gtpad`) had no windowed run until this one.
      ➡️ Fix in cbios/src (zerobas's C-BIOS copy), re-run both machines windowed (Joost's rule: the probe takes the
        host screen; ask first), then an inbox item for C-BIOS.
