- [x] **PLAY zeroes the other voices' amplitudes on the VG-8020, not here**
      🎚️ TIER 6 — `V5S3C` on voice A: the VG-8020 writes R9 = R10 = 0 with the note
      🤖 **AUTONOMOUS** — lifted from D-ENTRYTIERS; picked up by tier.
      ([`psgenv_run3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/psgenv_run3.out)); zerobas leaves them. Heard only after a SOUND 9 / 10 set
      them; unchanged by the format switch.
      (Lifted out of D-ENTRYTIERS on 2026-11-23 when that umbrella closed.)
      ✅ **CLOSED 2026-12-27**: ours writes them too since the music player follows the reference: registers 0-3 and 7-10, looked at every
      0.02 s during PLAY on one, two and no voices after SOUND, are the same as the VG-8020's in seven cases (`BEEP` included).
