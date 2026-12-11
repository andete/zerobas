- [ ] **D-FULLRED — Eight gates red in FULL since 79d936670 (12-08); CALL SYSTEM loses an open file's data**
      🎚️ TIER 1 — correctness: file data lost or wrong, for the disk ROM release.
      🤖 **AUTONOMOUS** — fix each, re-run its gate; FULL when all are done (Joost asks for FULL).
      📏 **MEASURED (2026-12-11)**, FULL on 8c847a42b's parent rev a2527265: 295/305
        (the gate log, not kept). Red on the parent 7ffac57d2's disk ROM too, so not D-MOTORTIMI's:
        1. callsystem dosfile: OPEN FOR OUTPUT, PRINT #1, CALL SYSTEM, then TYPE X.TXT shows nothing (the CF-3300
           shows HELLO): the open file is not flushed on the hand-over.
           ✅ FIXED (2026-12-11): MS-BASIC's $6C1C is close-all on both references (every open file written and
           closed, PTRFIL := 0, HL kept; scratchpad/AE_clsall.out); main's $6C1C did only the PTRFIL half. It now
           jumps to ms_clsall (basic/pubent-ptrget.inc, the bin with room), and CALL SYSTEM calls it through CALBAS
           before the hand-over. callsystem 12/12; bdos 40/40, dossession 25/25, foreignbasic, fmtdos green;
           diskbasic 34/35 (only 6 below).
        2. recbig p1e9 / f1e9: GET # with 1E9 reports 10144255 (the CF-3300 999999999): the record lands one byte off.
           ✅ FIXED (2026-12-11): ms_loc / ms_lof read 3 of the record's (and size's) 4 bytes; they read 4 now and
           u32_dbl converts DE:HL. recbig 25/25.
        3. bsavevar svar: ours `E 2 14 F`, the CF-3300 `E 2 14 N`.
           ✅ FIXED (2026-12-11), with 6: bsv_args refuses anything but the statement's end before the file is
           made (BSAVE and BLOAD). bsavevar 0 divergences, diskbasic 35/35.
        4. diskfull: BSAVE, SAVE, SAVE ,A and PRINT#+CLOSE on a full disk do not all leave the CF-3300's file.
        5. lof, tgtspc: tgtspc's disk rows cannot read zerobas's screen (f.ctl, f.spc).
        6. diskbasic OPTION(hygiene) NEG3: BSAVE"..",SX with a bad 4th token creates SV2.BIN (refused before create).
        7. nobasic: the reach instrument finds 2 transfer sites (< 40).
        8. loaddi: the harness mangled the delivery, nothing measured (perhaps noise).
        ram-atlas is red too, from D-MOTORTIMI's new cells ($F1BF..$F1C4): re-run and re-render.
      📏 Bisected 1, 2 and 3 (each candidate's disk / basic / sub / tools / Makefile, today's probes): green at
        eeaeb8add, red from 79d936670 (D-FOREIGNCHAN: the LOAD family in MS-BASIC's channel convention). 4..8 not
        bisected.
      🏁 DONE WHEN: every gate above is green and a FULL gate passes.
