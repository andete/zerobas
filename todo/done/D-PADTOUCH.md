- [x] **D-PADTOUCH — Touch pad: C-BIOS's GTPAD freezes the position at first touch; PAD(0) stays -1 after pen-up**
      🎚️ TIER 6 — every edge (filed 2026-12-21); no title known to need it.
      🤖 **AUTONOMOUS** — measured with the rig (rigfw board as the host mouse, windowed openMSX,
        evidence/rigfw_window_probe.py@3934b4f4d touchpad), same script on both machines, 2026-12-21:
        - VG-8020 ([`rigfw_window_touchpad_vg_1221.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/rigfw_window_touchpad_vg_1221.out)): touch -> PAD(0) -1,
          position follows the moves (8,8 -> 44,32 -> 12,10); pen up -> PAD(0) 0, position kept.
        - zerobas on C-BIOS 0.35 ([`rigfw_window_touchpad_zb_1221.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/rigfw_window_touchpad_zb_1221.out)): touch ->
          PAD(0) -1 and position 4,5; the moves do not change it, and PAD(0) stays -1 after the pen lifts.
        - The switch (PAD(3)) agrees on both, so the window, focus and grab work (the kwsweep carry row holds).
      The earlier agreeing zerobas run (evidence/rigfw_window_touchpad_zb_after_run.out, 2026-09-27) measured
      zerobas-tape's GTPAD, before the main ROM moved to C-BIOS's cassette and device BIOS; C-BIOS's GTPAD
      (cbios/src/main.asm `gtpad`) had no windowed run until this one.
      ➡️ Fix in cbios/src (zerobas's C-BIOS copy), re-run both machines windowed (Joost's rule: the probe takes the
        host screen; ask first), then an inbox item for C-BIOS.
      ✅ FIXED 2026-12-21: GTPAD's touch read rewritten in cbios/src/main.asm (`gtpad_sense`, `gtpad_frame_si`;
        11 B shorter): sense pin 1 with CS high, then three conversions with SI set before each (discard, X, Y),
        with a bounded end-of-conversion wait. Windowed rig run after
        ([`rigfw_window_touchpad_zb_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/rigfw_window_touchpad_zb_fix.out)): touch -> -1 at 4,5,
        moves -> 40,29 then 8,8, pen up -> PAD(0) 0 with the position kept, switch unchanged -- the VG-8020's shape
        (VG-8020 8,8 -> 44,32 -> 12,10: the same steps, +36,+24 then -32,-22 against our -32,-21; the start
        differs by 4,3, not isolated -- the earlier runs' starts differed too, the pointer's place at launch being one candidate).
        Edit 11 in cbios-repack/README.md; inbox item for C-BIOS filed.
      ⚠️ CORRECTED 2026-12-23: C-BIOS 0.35's GTPAD does follow the pen and does see the lift
        ([`AE_pad_replay.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_pad_replay.out), a scripted pen in an openMSX replay). Why the windowed run
        of 2026-12-21 showed otherwise is not known. The rewrite made one thing worse, a pen lifted during the read left a wrong
        position; it now looks again before it stores. `make pad-acceptance` checks both.
