- [ ] **D-HOOKSET — About 40 hooks that both references call and our BASIC does not**
      🎚️ TIER 2 — extensions count on them (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`hookset_probe.py`](../../evidence/hookset_probe.py) counts the calls of each hook for 90 typed lines, in 5 seconds a
      machine; [`hookset_probe.out`](../../evidence/hookset_probe.out) has the VG-8020, the NMS 8250, and ours on MSX1 and MSX2.
      Called by both references and never by ours: ISFL (every character out), GONE, NEWS, PRGE, FRME, FRET, FINP, CRDO, EVAL, PTRG, PRTF,
      OKNO, FING, LOPD, CLEA, RETU, COMP, NTPL, SCRE, INIP, GEND, SCNE, WIDT, FRQI, SAVD, ONGO, SETS, IPL, CMD, ATTR, PLAY, and the BIOS's
      DSPC, ERAC, DSPF, ERAF. DIRD is called for a line that runs, and by the references also for one that is stored. On the MSX2 ours calls
      ERRO, ERRP and ERRF for nine disk statements where the NMS 8250, which has a disk ROM, does not: compare those with the disk machine.
      By the ruling our set is the reference's, each contract measured (registers in and out, and what an extension may change). Some sit in
      the statement loop and the evaluator: measure the speed before and after, never slower than the reference.
      At the start both turbo Rs call H.CRUN before the first prompt; ours does not.
      First the ones no table entry replaces (SETS, IPL, CMD, ATTR: a disk ROM or a cartridge adds the statement there), then the loop's.
