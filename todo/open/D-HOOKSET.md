- [ ] **D-HOOKSET — About 40 hooks that both references call and our BASIC does not**
      🎚️ TIER 2 — extensions count on them (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`hookset_probe.py`](../../evidence/hookset_probe.py) counts the calls of each hook for 90 typed lines, in 5 seconds a
      machine; [`hookset_probe.out`](../../evidence/hookset_probe.out) has the VG-8020, the NMS 8250, and ours on MSX1 and MSX2.
      Done: CMD, IPL, SETS and ATTR ([`hookadd_probe.out`](../../evidence/hookadd_probe.out)), and the BIOS's DSPC, ERAC, DSPF, ERAF, INIP and ISFL;
      the page is [extension-hooks.md](../../docs/concepts/extension-hooks.md).
      Called by both references and never by ours: GONE, NEWS, PRGE, FRME, FRET, FINP, CRDO, EVAL, PTRG, PRTF, OKNO, FING, LOPD, CLEA, RETU,
      COMP, NTPL, SCRE, GEND, SCNE, WIDT, FRQI, SAVD, ONGO, PLAY; MKIS and CVI without a disk ROM.
      DIRD is called for a line that runs, and by the references also for one that is stored. The characters the line editor echoes go past
      OUTD and ISFL on ours. On the MSX2 ours calls ERRO, ERRP and ERRF for nine disk statements where the NMS 8250, which has a disk ROM,
      does not: compare those with the disk machine.
      By the ruling our set is the reference's, each contract measured (registers in and out, and what an extension may change). Some sit in
      the statement loop and the evaluator: measure the speed before and after, never slower than the reference.
      On a turbo R H.OKNO ($FF75) and H.FRQI ($FF93) are MSX-MIDI's H.MDIN and H.MDTM too: measure on the FS-A1GT whether BASIC still calls them.
      At the start both turbo Rs call H.CRUN before the first prompt; ours does not.
