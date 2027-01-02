- [x] **D-LOADCLOSE — A successful LOAD or MERGE closes every open file on the CF-3300; zerobas keeps them**
      🎚️ TIER 6 — every edge: no program seen relying on it either way. Raise it if one turns up (a chained program
      that keeps writing #1 after a MERGE works here and fails on the CF; one that leaves #1 unclosed before a LOAD has
      it flushed and closed there, left open here).
      MEASURED 2026-12-01 (Joost: *"do you think doing a save load or merge closes all file descriptors?"*;
      [closeall_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/closeall_probe.py), [AE_closeall.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_closeall.out); per
      statement: OPEN #1 for output, the statement, `PRINT #1,"Z"`, CLOSE, then F.TXT's LOF -- 4 = #1 survived, 1 = it
      was closed empty first; the screen read after each statement, and a garbled typed line voids the row -- the
      first run typed every 4 s and lost keys during disk statements, rerun at 12 s, no row voided):
        CF-3300: SAVE, SAVE ,A, BSAVE, BLOAD keep #1; LOAD "P.BAS" (tokenised), LOAD "A.BAS" (ASCII) and MERGE
        CLOSE it ("File not OPEN" at the next PRINT #1); RUN closes it (the control).
        zerobas: keeps #1 through every one of them except RUN.
      🔮 scored: LOAD closes / SAVE, BSAVE, BLOAD keep -- HIT; MERGE keeps -- MISS (it closes on the CF).
      A FAILED LOAD is different: D-BADCLUSTER's `LOAD "BAD.BAS"` (Disk offline on the CF-3300) left #1 open there --
      the close comes after the file is found and read, not before (not separated further).
      Where it lands: D-COPYSLOW 2.4b-5 routes LOAD / MERGE through channel #0 (Joost 2026-12-01, "Channel #0,
      measure FDC"), the place a close-all before the load would sit (evidence/copyslow_fcb0_plan.md).
      🤖 **AUTONOMOUS** — the fix is the reference's measured behaviour; it needs only the order question above (close
      before or after the read) settled by a run with a failing ASCII LOAD / MERGE as well.
      ✅ **2026-12-24**: LOAD closes the files when it clears the program, after its own file is found; MERGE at the first line it stores, as a
        typed line does. NEW and DELETE left them open too, and a file open for output lost its data. Gate: `make devcart-acceptance`.
