- [ ] **D-HOOKSET — About 40 hooks that both references call and our BASIC does not**
      🎚️ TIER 2 — extensions count on them (filed 2026-12-26).
      ⛔ **BLOCKED** — what is left waits until after the first release: no disk ROM measured takes these hooks, and the ROM is nearly full. [`hookset_probe.py`](../../evidence/hookset_probe.py) counts the calls of each hook for 90 typed lines, in 5 seconds a
      machine; [`hookset_probe.out`](../../evidence/hookset_probe.out) has the VG-8020, the NMS 8250, and ours on MSX1 and MSX2.
      Done: CMD, IPL, SETS and ATTR; the BIOS's DSPC, ERAC, DSPF, ERAF, INIP and ISFL; and NEWS, GONE, PRGE, FRME, EVAL, NTPL, PTRG, FING, OKNO, FRQI,
      FRET, FINP, CRDO, PRTF, COMP, SCRE, WIDT, PLAY, ONGO, RETU, CLEA, LOPD, and DIRD for a line that is stored
      ([`hookregs_probe.out`](../../evidence/hookregs_probe.out), [`hookadd_probe.out`](../../evidence/hookadd_probe.out)).
      The page, with the differences that are left, is [extension-hooks.md](../../docs/concepts/extension-hooks.md).
      SAVD is called since 2026-12-27, at the start of LOC, LOF, EOF and FPOS.
      Called by both references and never by ours: GEND, SCNE; MKIS and CVI without a disk ROM. Measured 2026-12-27 on the VG-8020 and the NMS 8250:
        - GEND ($FEC6), for GRP:, CRT: and LPT:, not for LPRINT or LLIST: A = 0 open (behind NULO), 2 close, 4 GET and PUT, 6 a byte out, 8 a byte
          in, $0A LOC, $0C LOF, $0E EOF, $10 FPOS, the codes a cartridge's device gets; HL = the file's block. Six places here, about 45 bytes;
          about 85 are free, in pieces. Not measured yet: which words an extension drops, and what it may change.
        - SCNE ($FF98), for each item of a line RENUM looks at, a constant and the end of the line too: A = the token, HL = its place, DE = the line.
          Ours goes from line number to line number (tok_skip_to), so it would need a walk of its own.
      The characters the line editor echoes go past OUTD and ISFL on ours.
      By the ruling our set is the reference's, each contract measured (registers in and out, and what an extension may change). Some sit in
      the statement loop and the evaluator: measure the speed before and after, never slower than the reference.
      On a turbo R BASIC does not call H.OKNO and H.FRQI, which are MSX-MIDI's there (measured on the FS-A1GT).
      At the start both turbo Rs call H.CRUN before the first prompt; ours does not.
