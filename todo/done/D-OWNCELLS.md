- [x] **D-OWNCELLS — zerobas keeps some of its state in bytes MSX1 leaves undefined; references read 0**
      (Filed 2026-11-25 from D-BOOTCELLS step 3.)
      🎚️ TIER 4 — RAM usage (VG-8020): no program run differs today; a PEEK of those bytes, or a cartridge that uses
      the MSX1 RS-232C queue ($FAF5 up) or the MSX2-named cells there, sees or clobbers zerobas's state.
      🤖 **AUTONOMOUS** — Joost 2026-12-08: a divergence nobody has ruled on follows the rule (closest to the
      reference, efficiently). His goal of 2026-11-25 stands: "eventually we need to either avoid needing them or use
      the same location or mechanism as the references"; take whichever route is closer for each cell, cheapest first.
      🧭 JOOST 2026-12-24: a private RAM cell is a red flag; first measure which published cell the reference uses. `$FBCA`-`$FBCC` (FSTPOS,
      CURSAV) approved for BASIC on every generation.
      ✅ DONE 2026-12-24: 11 cells gone from $F7AB and $FAF5-$FB02. The line editor starts at the published FSTPOS and the cursor saves its
      character in the published CURSAV, as measured on the references (evidence/linecells_probe.out); the write cursor is on the stack; our
      overflow ROM's slot is the build constant OVF_SLOT; the text ceiling is worked out from H.PHYD.
      ✅ LISTED 2026-12-24: evidence/owncells.md@a5bdd1314, every cell read in the source: 12 cells (18 bytes) in addresses MSX1 leaves undefined, 62 (207
      bytes) in published cells of something else where the value stays visible, 223 in scratch areas used in our own way, 136 as published.
      Two were bugs, repaired: DRAW set the disk error code, and OPEN"CRT:" wrote in the key buffer (idioms-acceptance w44, w45).
      ✅ DONE 2026-12-24: ERRMARK and DISKOP_OP, the kana lock's cells on a Japanese machine. Only our tests read ERRMARK; they read ERRFLG now.
      DISKOP_OP chose between routines of which one was left: OPEN's file header, which is now part of OPEN (sub/filestmt.asm).
      ✅ DONE 2026-12-24: the run state (CURLINE, DIRECTF, ENDFLAG, CONTVALID, CONTLINE, ERRRESUME). CURLIN, OLDLIN, OLDTXT, ERRLIN and ERRTXT
      hold what the references hold there, step by step (evidence/runcells_probe.out); a trap pending at the program's end fires now.
      ✅ DONE 2026-12-24: the file state (FCH_MODES, FCH_ACTIVE, PRDEST, PRDEV, 19 bytes). The file's block holds its mode and device, PTRFIL names
      the block in use, PRTFLG is the printer (evidence/filecells_probe.out, filecells-acceptance). Repaired with it: PRINT#1,INPUT$(1,#2) (was
      error 61), and a TAB to the printer goes out as spaces.
      ✅ DONE 2026-12-24: the tape's state (CAS_BUFP, CAL_CNT, CAL_NEEDFILL, CAL_SAVE, CAS_WCNT, SEQ_EOF, 7 bytes). The position is byte 6 of the
      file's block and the byte given back is in the published CASPRV; OPEN reads the header only, a block is read when it is asked for
      (evidence/tapecells_probe.out, tapecells-acceptance). Repaired with it: LINE INPUT# from tape keeps a lone LF; zero bytes are dropped.
      ✅ DONE 2026-12-24: the control stack (CSP, GSP, FSP, TSP, TRAPSVC, 9 bytes). FOR and GOSUB frames are on the machine stack with the
      references' tokens, SAVSTK is the newest, a trap's GOSUB frame names its entry (evidence/frames_probe.out, frames-acceptance: 35 points
      of seven programs equal to three references). A finished loop's frame goes at once, also in the middle of a line, and CLEAR empties the
      stack at once; before, both waited for the next line.
      ✅ DONE 2026-12-24: SUBSLOT_OK. The start-up looks once for our overflow ROM and stops with "Overflow ROM missing" without it; a call
      into it no longer tests anything (main ROM +103 bytes).
      ✅ DONE 2026-12-24: the left operand's cells (LHS_FACTYP, LHS_FAC, FP_LHSVAL, FP_OPMODE, PLF_RA, 14 bytes). The left operand waits on
      the machine stack under its type and goes from there to DAC, the right one to ARG, as on three references, which agree in 19 expressions
      (evidence/operands_probe.out). 9000 random expressions give the same bytes, type and error as before; main ROM +127 bytes.
      LEFT: the references put the operator's number in $F664 and a byte of the product in $F7F5; ours writes neither.
      ✅ DONE 2026-12-24: GFX_DTX / GFX_DTY (4 bytes). DRAW keeps its target in registers and on the stack; ENDPRG is the fixed empty line and
      SAVTXT points at it at the prompt (evidence/drawcells_probe.out@a5bdd1314; SAVTXT equals the VG-8020 in all 148 steps of runcells_probe).
      ✅ DONE 2026-12-24: RL_AUTO (1 byte). AUTO is a state of the prompt in AUTFLG / AUTLIN / AUTINC, as on three references
      (evidence/autocells_probe.out, all steps alike): `AUTO n,` keeps the last increment, a refused line does not end AUTO, every
      numbered line sets AUTLIN, RENUM leaves both cells alone. A typed RUN is crunched like any other line.
      ✅ DONE 2026-12-25: RL_LAST, RL_KEY (2 bytes) and six cells of a `DEF FN` call. BASIC reads its lines through the BIOS (evidence/linein_probe.out), so
      H.PINL, H.QINL and H.INLI are called; an argument of a call waits on the stack.
      ✅ DONE 2026-12-24: ARL_GETBYTE, FCH_MODE (3 bytes). The reader looks at the device in the block PTRFIL names (evidence/filecells_probe.out,
      evidence/tapecells_probe.out); OPEN's mode waits on the stack.
      ✅ DONE 2026-12-28: `VARTYPE` (`$F87C`, the published `NLONLY`). Reading a name puts its type in `VALTYP`, as on the originals; the type of a value in hand waits
      on the stack where a name follows it (`READ`, `INPUT`, the arguments of a `DEF FN`). statesweep compares `NLONLY` now.
      ✅ DONE 2026-12-28: `STRPTR` (`$FD0E`). The string in hand is `DAC+2` with `VALTYP` 3, as the originals hand it to `USR`, to the disk ROM's
      functions and to extensions, so ours no longer copies it there and back.
      ✅ DONE 2026-12-28: `TGT_ADDR` (`$F667`). On six originals `LET` and `FOR` leave the target's address in `TEMP`, `NEXT` and `CLEAR` their place in the
      program, and a reset of the variables the byte in front of it; `READ`, `INPUT` and `MID$` keep the target on the stack (evidence/target_probe.out).
      Ours does the same, and statesweep compares `TEMP`. Repaired with it: `FRE(0)` in the length of a `MID$(...)=` (4 bytes off).
      ✅ DONE 2026-12-28: `FPD_N`, the division's counter, is the published `DECCNT`.
      ✅ **CLOSED 2026-12-28**: BASIC keeps no state in a private cell any more. What is left has its own item or its own reason: `DISKOP_ERR` (`$FC9A`) is the
      disk ROM's, D-RTYCNTERR; `ZB_HOST` (`$FD0A`) is in the word of SLTWRK that belongs to the main ROM's own slot and page; what the
      originals leave in a cell and ours does not is D-LEFTCELLS. The working memory inside `BUF`, `FBUFFR` and `HOLD8` lasts no longer than one statement;
      the tape speed in `WINWID` is C-BIOS's own choice.
