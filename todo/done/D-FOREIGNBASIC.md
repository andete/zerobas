- [x] **D-FOREIGNBASIC — The disk ROM under a foreign BASIC (e.g. a VG-8020): disk BASIC on MS-BASIC's ABI**
      🎚️ TIER 1 — RE-TIERED (Joost 2026-12-03): the NEXT BIG TARGET, first of two (the second: D-MSX2STAGE) --
      "bring the disk rom basic abi to a finish so the disk rom extension can also run disk basic with e.g. a vg8020".
      (Was: TIER 6, "a goal, at lower priority", 2026-11-26.)
      🤖 **AUTONOMOUS** — measured slices, one gate per slice.

      **GOAL + RULINGS (every one still in force):**
      - 🎯 Goal (Joost 2026-11-26): "Given that a real disk rom manages to work this way, ideally we should be able to as
        well." -- the disk ROM depends on exactly what a REAL disk ROM depends on: MS-BASIC's published interface plus
        the fixed internal addresses a real one relies on. ⚠️ CLEAN ROOM: learned only at the boundary (registers, RAM,
        slot / port traffic, which hook fires in what state), never by tracing a reference ROM's code or recording its PC.
      - 🧭 2026-11-26: ONE handler set on MS-BASIC's interface -- "The disk rom can still assume presence of _a_ basic."
        zerobas, faithful to MS-BASIC anyway, moves to that interface (hook convention, published cells and entries).
      - 🧭 2026-12-03: this target FIRST, then D-MSX2STAGE; **the disk ROM STAYS 16 KB** -- room from carves, never a
        bigger or banked ROM. This lifts 2026-11-27's "we'll only do disk basic with zerobas for now".
      - 🧭 2026-12-03: MATCH THE REFERENCE AT THE INTERFACE ("We need to match the reference obviously?"; floats: "BCD at
        the interface"): VALTYP at $F663 with the reference's codes (2 integer / 3 string / 4 single / 8 double); a string
        result as DAC+2 -> a [len][address] descriptor; BCD in DAC wherever outside code can see it (zerobas's float core
        unchanged inside).
      - 🧭 2026-12-03 SCOPE, "Verbs now, channels later": statements / functions (FILES, KILL, NAME, COPY, DSKF, DSKI$ /
        DSKO$, MKx$ / CVx, FORMAT), the error texts and MSX-DOS now; the channel chain (OPEN / PRINT # / CLOSE / BLOAD ..)
        is D-FOREIGNCHAN.
      - 🧭 2026-12-03, MKx$ / CVx on a foreign BASIC: "leave for now, investigate further how the seam works on a real
        system later" (no second string allocator in the disk ROM).
      - 🧭 2026-12-03, the banner: "Don't invent a way please, measure and comply only." Text: "ZB Disk BASIC 1.0".
        "Defer banner till later" (the H.STKE route is dead; the hand-over carries it).
      - 🧭 2026-12-03, the hand-over: two recorded call targets into the host's BASIC -- $7D31 (CALBAS) and the hand-back
        $4173 -- value only, slot-0 page only, never bytes / stepping / a trace / a return address. "Fix C-BIOS's CALLF"
        (D-CALSLTSTACK, done: C-BIOS's CALLF frame = the references').

      **DEFINITION OF DONE (owner, 2026-12-04):** boot finish -- AUTOEXEC.BAS (`RUN"AUTOEXEC.BAS` at BUF+10 when the file is
      there) and the line text "ZB Disk BASIC 1.0"; DSKI$ / DSKO$; FORMAT, taking D-BIOSFORMAT along; MKx$ / CVx last.
      Gate: `make foreignbasic-acceptance` (probes/disk/foreignbasic_acceptance.py: the VG-8020 + our disk ROM against
      the VG-8020 + NMS 1200, whole screens) -- done = its OPEN set empty (today OPEN: mki).

      ✅ **DONE (2026-12-09):** `make foreignbasic-acceptance`: 43 rows, OPEN empty, 0 wrong
        ([`foreignbasic_baku_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/foreignbasic_baku_run.out)). What remains of the interface is
        filed elsewhere: zerobas main driving the MS-BASIC channel chain (D-FOREIGNCHAN, D-IFACEVALID phase B), the
        motor-off timing (D-MOTORTIMI). Next target per Joost 2026-12-08: D-MSX2STAGE.

      **PLAN AND STATUS (agreed 2026-12-04):**
      1. The acceptance suite -- DONE.
      2. One measuring run -- DONE (evidence: the step-2 section of the history, [`AE_step2_basic.out`](../../evidence/AE_step2_basic.out)).
      3. The carve -- DONE: the post-LOAD walk is the sub ROM's lw_tenant (sub/loadwalk.asm); disk free 0 -> 151 B, 117 B
         in front of $75A5; sub page 1 147 -> 27 B ([`AE_carve4_walls.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_carve4_walls.out)). The dead-span / dead-alias sweeps found no
         other dead glue.
      4. NEXT -- slices: A AUTOEXEC + text; B DSKI$ / DSKO$; C FORMAT + D-BIOSFORMAT; then MKx$ / CVx.
         A's text DONE ("ZB Disk BASIC 1.0", both hosts; [`AE_sliceA_autoexec.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceA_autoexec.out)). 🧭 A's AUTOEXEC (Joost 2026-12-04,
         "Text now, AUTOEXEC later"): measured, `RUN"AUTOEXEC.BAS` at BUF+10 gives "Internal error" on the VG-8020 --
         LOAD of a file goes through BASIC's channel chain (H.GETP on, D-FOREIGNCHAN). BUF+10 stays `RUN` until a
         LOAD-only piece of D-FOREIGNCHAN lands; that piece comes before MKx$ / CVx.
         B DONE (2026-12-04): hk_dski / hk_dsko on MS-BASIC's hooks, both BASICs -- H.DSKI fires AT the token (the handler
         reads `(d,s)`), H.DSKO is a statement hook ([`AE_sliceB_hooks2.out`](../../evidence/AE_sliceB_hooks2.out)); every step-2 row alike on the VG-8020 + ours and
         zerobas, the references' too but sector 1440 (D-DSKISECT) ([`AE_sliceB_errs.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceB_errs.out)); the suite's dski / dsko SAME
         ([`AE_sliceB_acc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceB_acc.out)). Room: 6 tail merges (a Sonnet read-only search, re-read here) + 3 local bytes; the disk
         ROM is at 0 B free again. Known edge: a FLOAT argument of 5+ integer digits is Overflow (integers are not).
      5. Pre-flight static locally, one gate per slice.
         C DONE (2026-12-04): the format row's reference is the CF-3300 (the disk interface ours implements; the menu
         is the disk ROM's) -- this was the recommendation, never ruled: SAY SO if it is wrong. It found one real
         difference, zerobas-wide: the CF-3300 ends the drive echo with CR LF (a blank line before the menu), fixed
         ([`AE_sliceC_fmtrow2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceC_fmtrow2.out)). A whole FORMAT on the VG-8020 + ours: menu, format, DSKF 354, FILES empty, Ok --
         as the CF-3300 but the ruled wording and D-FMTKEYS's typed-ahead key ([`AE_sliceC_fmtfull.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceC_fmtfull.out)). D-BIOSFORMAT
         closed: H_FORM on a host that is not zerobas BASIC runs the dialogue, work area $8000 ([`AE_sliceC_biosfmt_nobasic.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceC_biosfmt_nobasic.out)).

      **THE MEASURED CONTRACT (what a handler relies on; full measurements in the history file):**
      - Entry: statement hooks HL = the text past the keyword, A = CHRGTR's char; function hooks get the argument
        EVALUATED in DAC / VALTYP ([`AE_fbhook1.out`](../../evidence/AE_fbhook1.out)). The same on zerobas now.
      - Exits (BIOS-independent after D-CALSLTSTACK; [`AE_fbfin_all.out`](../../evidence/AE_fbfin_all.out), [`AE_fbdskf_all.out`](../../evidence/AE_fbdskf_all.out)):
        statement: SP := (SAVSTK), NEWSTT $4601; function: drop the CALLF frame 3 words (7 if this ROM's slot is
        expanded) + BASIC's 1, `ret`, via RDPRIM $F380 (page 1 back on BASIC); error: E := the code, ERROR $406F
        ([`AE_fbkill_err.out`](../../evidence/AE_fbkill_err.out)).
      - A string result: the published cells (FRETOP, TEMPPT, DAC+2 descriptor, VALTYP 3), and FRMEVL on a tokenised
        `FRE("")` to make BASIC collect ([`AE_fbmki_gc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbmki_gc.out)). A string argument is the handler's to free through FRESTR $67D0
        ([`AE_fbcvi_frestr.out`](../../evidence/AE_fbcvi_frestr.out)).
      - H.ERRP: E = the code, kept; HL -> the text (a 0 byte after the handler printed it itself) -- NOT E := 0, which
        hangs the VG-8020 since the hand-over ([`AE_fberr2_bisect.out`](../../evidence/AE_fberr2_bisect.out), [`AE_fberr2_variants.out`](../../evidence/AE_fberr2_variants.out)). Texts 60..71 are the DISK ROM's
        ([`AE_errtexts_vg.out`](../../evidence/AE_errtexts_vg.out)).
      - The hand-over (measured to the clean-room line on the VG-8020, CF-2000 and NMS 8250: [`AE_banner_target2_ref.out`](../../evidence/AE_banner_target2_ref.out),
        [`AE_banner_handback_ref.out`](../../evidence/AE_banner_handback_ref.out)): `RUN"AUTOEXEC.BAS` at BUF+10 (cut to `RUN` when the file is missing);
        TXTTAB-1 / (TXTTAB) / (TXTTAB+1) := 0; CURLIN $FFFF; CNSDFG $FF; SP := STKTOP; OUTDO CHR$(12); CALBAS $7D31;
        CR LF + our line; ENASLT main ROM in page 1; JP $4173 with HL = BUF+9, DE $000C, BC $00F3, A 0.
      - zerobas serves at the published addresses: NEWSTT $4601, ERROR $406F, FRMEVL $4C64, FRESTR $67D0, CHRGTR $4666
        (each a pinned veneer; [`AE_newstt_both.out`](../../evidence/AE_newstt_both.out), [`AE_frmevl_both.out`](../../evidence/AE_frmevl_both.out), [`AE_frestr_both.out`](../../evidence/AE_frestr_both.out), [`AE_chrgtr_both.out`](../../evidence/AE_chrgtr_both.out)).
      - DSKI$ / DSKO$ (slice B's contract, [`AE_step2_basic.out`](../../evidence/AE_step2_basic.out)): `DSKI$(d,s)` reads the sector into the buffer at (&HF351)
        and returns "" (LEN 0); `DSKO$ d,s` writes that buffer. Errors alike on all three machines: `DSKI$(0)` /
        `DSKO$ 0` / `DSKO$ 0,700,1` "Syntax error", `DSKO$` "Missing operand", a string drive "Type mismatch", drive 2
        the "Insert diskette for drive B:" swap prompt, sector -1 silent.
      - FORMAT: the menu is the DISK INTERFACE's -- NMS 1200 2 choices, CF-3300 4 ([`AE_step2_format.out`](../../evidence/AE_step2_format.out)).
      - AUTOEXEC.BAS on the NMS 1200: "AUTO 23413" under its line, then Ok; zerobas DISK "AUTO 23411".

      **DONE (one line each):**
      - ✅ 2026-12-03 step 1a-1d: NEWSTT $4601, ERROR $406F, FRMEVL $4C64, FRESTR $67D0 served ([`AE_newstt_both.out`](../../evidence/AE_newstt_both.out), [`AE_frmevl_both.out`](../../evidence/AE_frmevl_both.out)).
      - ✅ 2026-12-03 step 2: H.DSKF end to end, one handler on both BASICs ([`AE_dskf2_both.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dskf2_both.out)).
      - ✅ 2026-12-03 step 3a: H.ERRP MS-BASIC's way ([`AE_errp_both.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_errp_both.out)).
      - ✅ 2026-12-03 step 3b: KILL / NAME / COPY (evidence/AE_fbverbs_vg.out@a5bdd1314), FILES / LFILES (evidence/AE_fbfiles_vg.out@a5bdd1314),
        CHRGTR $4666 ([`AE_chrgtr_both.out`](../../evidence/AE_chrgtr_both.out)).
      - ✅ 2026-12-03 error texts 60..71 are the disk ROM's (evidence/AE_errtexts_zb.out, evidence/AE_errtexts_vgzb.out@a5bdd1314).
      - ✅ 2026-12-03 the boot-order 10 s gap (our FCB mode bytes) fixed ([`AE_bootfix_vg.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bootfix_vg.out)).
      - ✅ 2026-12-04 hand-over step 1b (hrunc_tail; docs/concepts/disk-rom-host.md item 5): evidence/AE_1b_cf2000type_after.out@a5bdd1314,
        evidence/AE_1b_vgtype_after.out@a5bdd1314, evidence/AE_1b_zb_after.out@a5bdd1314.
      - ✅ 2026-12-04 the acceptance suite + the H.ERRP hang fix (evidence/AE_fbacc_first.out@a5bdd1314, evidence/AE_fbacc_second.out@a5bdd1314).
      - ✅ 2026-12-04 step 2, the one measuring run (evidence/AE_step2_basic.out, evidence/AE_step2_basic2.out@a5bdd1314,
        evidence/AE_step2_format.out; evidence/AE_biosfmt_*.out).

      **OPEN / KNOWN:**
      - AUTOEXEC.BAS
        does not run there yet (needs LOAD through the channel chain; ruling under plan step 4).
      - The channel chain (H.PARD .. H.GETP, stuck at "Internal error" past H.GETP) is D-FOREIGNCHAN.
      - MKx$ / CVx on a foreign BASIC: parked (ruling above).
      - The banner question (where / when the line prints) is resolved by the hand-over; the reverse case -- a reference
        disk ROM on OUR main ROM, where $7D31 lands mid-code -- is D-MAIN7D31.
      - Filed from step 2 (zerobas-wide): D-DSKISECT (sector 1440), D-FMTKEYS (the
        FORMAT dialogue's wrong-key handling differs from both references), D-SECBUF; D-BIOSFORMAT (closed by slice C).
      🧭 **JOOST 2026-12-05:** "I think call system should no longer be exclosed [sic]. It is part of the disk basic <->
      main basic ABI" -- so `CALL SYSTEM` belongs to this item's ABI: measure it with the disk ROM on the VG-8020
      (foreign BASIC) against the CF-3300, as the other ABI rows. Its known divergences on zerobas BASIC: D-SYSLATE,
      D-SYSBOOTERR.
      📏 **CALL SYSTEM MEASURED (2026-12-08)**: disk_probe_callsystem.py with `--zb-machine ZB_FOREIGN_VG_8020`
        ([`AE_fbsystem_vg.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsystem_vg.out)): 1 of 12 rows like the CF-3300 (f346data). Every CALL SYSTEM is
        Syntax error on the VG-8020 + ours. That is by design so far: stmt_hdl (disk/kernel-basent.asm, the header's
        STATEMENT entry) answers FORMAT only, because hk_system's body calls back into zerobas BASIC. The acceptance
        suite now has an OPEN `system` row (a data disk: the reference says Illegal function call;
        [`AE_fbsystem_acc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsystem_acc.out)). What it takes: (1) stmt_hdl matches SYSTEM and checks
        the tail; (2) $F346 = 0 -> E := 5, ERROR $406F (the measured error exit); (3) $F346 <> 0 -> close every
        file the host's way, then hk_system's hand-off, which is the disk ROM's own. (3)'s close-all is MS-BASIC's
        channel layer, so it waits on D-FOREIGNCHAN; (1) + (2) close the OPEN row. Room: the disk ROM is at 0 B free,
        so (1) + (2) need a carve first.
      ✅ **CALL SYSTEM UNDER A FOREIGN BASIC (2026-12-08)**, all three parts: (3) needs no close there, because no disk
        file can be open on another BASIC yet (OPEN is D-FOREIGNCHAN). stmt_hdl's other names go to sys_stmt
        (disk/kernel-sysstmt.asm, the $461D pad, 23 B), which matches SYSTEM in PROCNM and enters hk_system's tail
        check; hk_system skips the zerobas close-all on another BASIC (zb_host_cmp) and raises through hk_err_exit
        (ERROR $406F, served by both BASICs). 11 / 12 like the CF-3300 ([`AE_fbsystem_vg2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsystem_vg2.out)); the one left,
        dosfile, is OPEN (Internal error, D-FOREIGNCHAN). zerobas BASIC still 12 / 12 ([`AE_fbsystem_zb2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsystem_zb2.out)). The
        suite's `system` row is SAME and out of OPEN; the suite passes with mki the only OPEN row
        ([`AE_fbsystem_acc2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsystem_acc2.out)).
        Seen on the way: `OPEN "X.TXT" FOR OUTPUT AS 1` after A>BASIC is File already open (channels: D-FOREIGNCHAN).
      ✅ **A>BASIC UNDER A FOREIGN BASIC (2026-12-08)**: after a DOS boot then `BASIC`, every disk verb (FILES, DSKF,
        KILL, NAME) was Illegal function call, with H.DSKF / H.KILL / H.PHYD all RET
        ([`AE_fbdosverbs.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbdosverbs.out), [`AE_fbbasent.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbbasent.out)). basent_tramp restarted through the main
        ROM's `($4002)`, a cartridge INIT only on zerobas, so our INIT never ran again. Measured first: the VG-8020's
        reset keeps BASENT_REQ ($F33D) ([`AE_fbreset.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbreset.out)). Fixed: on a host that is not zerobas BASIC
        (zb_host_cmp), basent_body writes `rst 0` over the copy's `ld hl,($4002)`; the host BIOS reruns the INITs, ours
        sees the mark (date kept, no DOS boot). 4 / 4 like the CF-3300 ([`AE_fbdosverbs2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbdosverbs2.out); hooks 247, HIMEM
        56951: [`AE_fbbasent2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbbasent2.out)); the banner, our line, no date question. Room: fmt_word / hsy_name (13 B)
        moved to the $4E4B pad, 10 B used. Guard: the suite's `dosbasic` row (against the CF-3300 on the MSX-DOS disk;
        the VG-8020 + NMS 1200 shows a blank screen at A> there) ([`AE_fbdosbasic_acc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbdosbasic_acc.out)).
      🧭 JOOST 2026-12-08: AUTOEXEC.BAS comes through D-FOREIGNCHAN's conversion, LOAD as its first slice (that
        item, the same day).
      📜 History (every measurement, prediction and miss, verbatim): [todo/history/D-FOREIGNBASIC.md](../history/D-FOREIGNBASIC.md)
