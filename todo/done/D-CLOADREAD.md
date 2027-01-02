- [x] **D-CLOADREAD — After CLOAD zerobas calls H.READ; the VG-8020 prints Ok and calls H.MAIN alone**
      🎚️ TIER 6 — invisible to openMSX's autorun (D-AUTORUN's 9/9) and to
      BASIC; only a program that hooks H.READ itself can tell.
      🤖 **AUTONOMOUS** — but priced against the binding wall: main page 1
      has 4 B (2026-10-11), and the fix is a path flag CLOAD sets and
      `repl` tests before `call H_READ`.
      📏 [`autorun_seq_probe.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/autorun_seq_probe.out): the
      VG-8020's log ends `2RMM` -- the prompt after the marker line, then
      CLOAD's lone M. Unmeasured: LOAD (no `,R`), MERGE and BLOAD's returns.
      ✅ DONE 2026-12-24 ([`hread_hmain.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/hread_hmain.out)): CLOAD and a CLOAD? that agrees prompt without
      H.READ. Measured with it: an ASCII LOAD, MERGE or RUN calls H.MAIN for every line it reads, blank ones and the end
      included; zerobas called none and now does. BLOAD and the tokenised LOAD already matched. `make hreadmain-acceptance`.
