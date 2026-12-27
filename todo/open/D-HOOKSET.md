- [ ] **D-HOOKSET — About 40 hooks that both references call and our BASIC does not**
      🎚️ TIER 2 — extensions count on them (filed 2026-12-26).
      🤖 **AUTONOMOUS** — what is left is small and hardly met. [`hookset_probe.py`](../../evidence/hookset_probe.py) counts the calls of each hook for 90 typed lines, in 5 seconds a
      machine; [`hookset_probe.out`](../../evidence/hookset_probe.out) has the VG-8020, the NMS 8250, and ours on MSX1 and MSX2.
      Done: CMD, IPL, SETS and ATTR; the BIOS's DSPC, ERAC, DSPF, ERAF, INIP and ISFL; and NEWS, GONE, PRGE, FRME, EVAL, NTPL, PTRG, FING, OKNO, FRQI,
      FRET, FINP, CRDO, PRTF, COMP, SCRE, WIDT, PLAY, ONGO, RETU, CLEA, LOPD, and DIRD for a line that is stored
      ([`hookregs_probe.out`](../../evidence/hookregs_probe.out), [`hookadd_probe.out`](../../evidence/hookadd_probe.out)).
      The page, with the differences that are left, is [extension-hooks.md](../../docs/concepts/extension-hooks.md).
      SAVD is called since 2026-12-27, at the start of LOC, LOF, EOF and FPOS.
      GEND ($FEC6) and SCNE ($FF98) are called since 2026-12-27, with the references' contract
      ([`devhook_probe.out`](../../evidence/devhook_probe.out), 49 cases, `make devhook-acceptance`). SCNE is not called at the end of a line.
      Called by both references and not by ours: MKIS and CVI without a disk ROM.
      The characters the line editor echoes go past OUTD and ISFL on ours.
      By the ruling our set is the reference's, each contract measured (registers in and out, and what an extension may change). Some sit in
      the statement loop and the evaluator: measure the speed before and after, never slower than the reference.
      On a turbo R BASIC does not call H.OKNO and H.FRQI, which are MSX-MIDI's there (measured on the FS-A1GT).
      At the start both turbo Rs call H.CRUN before the first prompt; ours does not.
