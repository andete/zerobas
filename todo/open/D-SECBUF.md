- [ ] **D-SECBUF — SECBUF ($F34D, the MSX-DOS work area's sector-buffer pointer) IS 0 ON zerobas DISK; THE CF-3300 POINTS IT AT $EF95, THE NMS 1200 AT $EF97**
      🎚️ TIER 6 — no program known to read it yet; one that does writes a sector to $0000 here.
      🤖 **AUTONOMOUS** — measure first.
      📏 **SEEN (2026-12-04, D-FOREIGNBASIC step 2's run, scratchpad/AE_step2_basic2.out row bufptr -- first run
        scratchpad/AE_step2_basic.out):** `PEEK(&HF34D)+256*PEEK(&HF34E)` after boot: CF-3300 EF95, VG-8020 + NMS 1200
        EF97, zerobas DISK 0. The DSKI$ / DSKO$ pointer beside it ($F351, DSKBUF_PTR) agrees: EB95 / EB97 / EB95. Nothing
        in zerobas declares $F34D (basic/sysvars.inc names $F351 only).
      ➡️ **STEPS:** (1) what the CF-3300 keeps at $EF95.. -- which writes land there during FILES / LOAD / a BDOS call
        (addresses only); (2) who reads $F34D (a watchpoint on the cell, MSX-DOS 1 + COMMAND.COM + a DOS program); (3) set
        it in install_basic_hooks if a buffer of ours fits the use -- RAM atlas first.
