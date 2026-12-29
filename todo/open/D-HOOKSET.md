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
      Without a file the order is right too: 236 typed lines call the same hooks as the VG-8020, and on an MSX2 as the NMS 8250 but for
      `CALL MEMINI` ([`hooksweep.py`](../../evidence/hooksweep.py); 2026-12-29).
      Around files (`hooksweep.py`; the originals agree with each other) main is done: `--devices` 43 lines, all as on the VG-8020 but `?EOF(1)` of a
      tape file open for output (the original waits for the tape there, ours says Illegal function call). `--disk`, 65 lines, all as on the CF-3300.
      What is left around files: `BSAVE"CAS:A",a,b` on a turbo R reads its two numbers before the error, ours after the name; and FIELD on a file
      on GRP: likewise.
      The characters the line editor echoes go past OUTD and ISFL on ours, and SCNE is not called at the end of a line.
      Then: record the originals' lists and let GitHub check ours against them; the machines with MSX-DOS 1 agree. With MSX-DOS 2
      (`--dos2`, FS-A1GT and FS-A1ST) 64 of 65: `CALL SYSTEM` without a system disk, where the start's lines are printed with fewer H.FRET.
      By the ruling our set is the reference's, each contract measured (registers in and out, and what an extension may change). Some sit in
      the statement loop and the evaluator: measure the speed before and after, never slower than the reference.
      On a turbo R BASIC does not call H.OKNO and H.FRQI, which are MSX-MIDI's there (measured on the FS-A1GT).
      At the start BASIC types a RUN of its own, with every hook of it, as five originals do. Their start lines call H.FRET 3 times (MSX2) or 5
      times (MSX2+, turbo R), ours once.
      A statement that starts with a function's token (`LOF(1)`) goes to H.ISMI, as on three originals.
