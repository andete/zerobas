- [x] **D-CHGETSTOP — CHGET WITH INTFLG 4 (STOP'S PAUSE) CLEARS IT AND RETURNS THE NEXT KEY**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      With INTFLG = 4, CHGET sets INTFLG to 0 and returns the next key from the buffer as usual, already there or typed
      while waiting (an earlier note said a key was dropped: corrected by measurement). Other INTFLG values stay; CHSNS
      leaves INTFLG alone. Check docs/bios/CHGET.md and zerobas's CHGET.
      🔬 **CHECKED STATICALLY (2026-12-03): zerobas's CHGET CARRIES THE FIX.** C-BIOS 1e6292c ("CHGET: end the STOP
        pause", in v0.32) is an ancestor of the repack's PINNED_TAG c0c0b31 (tools/build_repacked_cbios.py), whose
        src/main.asm has the INTFLG 4 -> 0 step; no cbios-repack/*.patch hunk touches chget. Not yet MEASURED: from
        BASIC (`DEFUSR=159:POKE -869,4:A=USR(0)`) both the CF-3300 and zerobas stay in BASIC's own STOP pause and the
        typed keys never reach the CHGET ([`AE_chgetstop_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_chgetstop_scr.out)) -- the route cannot show it.
        ➡️ Measure without BASIC: an INTFLG field in probes/bios/spec/xchg_cases.py (a case parameter and one record
        byte), INTFLG 4 with a code waiting, on the VG-8020 against zerobas; close on a match.
      ✅ **MEASURED -- CLOSED (2026-12-03), already as the reference.** evidence/xchgstop.asm@a5bdd1314 (xchg.asm with INTFLG set per
        case, read back where CNSDFG was), `--row nodisk`, the VG-8020 against zerobas: CHGET with a code waiting and
        INTFLG 4 -> A $41, INTFLG 0; INTFLG 3 -> kept 3; INTFLG 0 -> 0; CHSNS with INTFLG 4 -> kept 4 -- the same on
        both, no divergence anywhere in the run ([`AE_xchgstop.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xchgstop.out); predicted: hit). The fix came with the C-BIOS
        pin (1e6292c in c0c0b31, above).
