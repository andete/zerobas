# D-FOREIGNBASIC — history (moved verbatim from todo/done/D-FOREIGNBASIC.md on 2026-12-04, when the item was compacted)

- [ ] 🧭 **THE DISK ROM PAIRED WITH A FOREIGN BASIC -- a goal, at LOWER priority (Joost 2026-11-26: "this is a goal,
      but definitely lower priority now") (D-FOREIGNBASIC).**
      🎚️ TIER 1 — RE-TIERED (Joost 2026-12-03): the NEXT BIG TARGET, first of two (the second: D-MSX2STAGE) --
      "bring the disk rom basic abi to a finish so the disk rom extension can also run disk basic with e.g. a vg8020".
      🧭 **JOOST 2026-12-03:** this target FIRST, then D-MSX2STAGE; **the disk ROM STAYS 16 KB** -- room comes from
      carves, never a bigger or banked ROM. This lifts the 2026-11-27 "disk basic with zerobas only, for now".
      (Was: TIER 6, "a goal, at lower priority", 2026-11-26.)
      🤖 **AUTONOMOUS** — the first steps are measurements and a small guard; the large step needs a ruling.
      WHAT IS KNOWN (2026-11-26): every Disk BASIC handler in the disk ROM (hook_tab: DSKF, MKI$/MKS$/MKD$, CVI/CVS/CVD,
      NAME, KILL, FILES, LSET/RSET, FIELD, DSKO$/DSKI$, COPY, the error messages, CALL FORMAT) speaks zerobas BASIC's
      PRIVATE calling convention -- values crossing in work-area cells (STRSCR+1 ...), and hk_mkfloat / hk_cv CALLing
      six routines of zerobas's main ROM by address (disk/basic-resident-abi.inc). The hooks are the STANDARD cells, and
      install_basic_hooks claims them with no check of which BASIC is there. Microsoft's BASIC calls the same hooks
      with ITS convention, so on a VG-8020 these handlers would misbehave (by reading).
      MEASURED: a VG-8020 with zerobas's disk ROM in slot 1 (composed from openMSX's VG-8020 config + the zerobas-disk
      extension) never reaches a usable prompt -- it sits at "Enter date (M-D-Y):" and answers every line, a valid
      `1-1-84` included, "Invalid date" (by hand, 2026-11-26).
      STEPS: (1) why the date prompt never accepts on that host; (2) a guard -- INIT tells zerobas's BASIC from a
      foreign one and, on a foreign one, installs NO Disk BASIC hooks: MSX-DOS only (small; needs disk-ROM room);
      (3) Disk BASIC on BOTH BASICs -- 🧭 JOOST 2026-11-26: "The disk rom can still assume presence of _a_ basic." So
      not two handler sets: ONE set written against the interface both BASICs present, MICROSOFT'S -- each hook called
      with its convention, the published cells (DAC, VALTYP, FBUFFR ...; zerobas uses these already), and the published
      entry points. zerobas, faithful to MS-BASIC anyway, moves toward that interface where it differs: today it calls
      the hooks with a PRIVATE convention (STRSCR+1 ...) and does NOT serve the published Math-Pack entries at their
      standard addresses (checked 2026-11-26) -- which is why hk_mkfloat / hk_cv call zerobas-private routines.
      STEPS: (a) MEASURE each Disk BASIC hook's entry convention on the VG-8020 (registers / RAM at the hook, black box);
      (b) zerobas BASIC calls the hooks that way; (c) the few routines the handlers need (float conversion ...):
      served by zerobas at the published addresses (main-ROM room, also tight) or done inside the disk ROM. Size only
      after (a); plausibly hundreds of bytes over both ROMs, not kilobytes.
      🎯 THE GOAL (Joost 2026-11-26): "Given that a real disk rom manages to work this way, ideally we should be able to as
      well." -- zerobas's disk ROM should depend on exactly what a REAL disk ROM depends on: MS-BASIC's published
      interface PLUS the fixed internal addresses a real disk ROM relies on (MSX1 MS-BASIC is identical across machines;
      one met already: the routine at $7D2F the disk ROM calls from H.RUNC, docs/concepts/disk-rom-host.md item 4, which
      zerobas serves). The same interface makes the reverse work -- zerobas BASIC hosting a STOCK disk ROM (MSX-DOS
      sessions already do). ⚠️ CLEAN ROOM: those addresses are learned only at the boundary (registers, RAM, slot / port
      traffic, which hook fires in what state), never by tracing a reference ROM's code or recording its PC -- the way
      the host contract (D-DISKROMHOST) mapped $7D2F.
      🧭 JOOST 2026-11-27: "we'll only do disk basic with zerobas for now, which is fine. The more broad compatibility
      can be a later step." Disk BASIC = a zerobas BASIC host only, for now. The same day C-BIOS integration step 1
      added zerobas BASIC's host marker (ZB_HOST, $FD09 -- slot 0's own SLTWRK entry -- "ZB", written before the scan;
      Joost chose the marker cell): H_FORM's handler refuses without it (D-BIOSFORMAT). A first step here, when this
      item comes up: skip installing the Disk BASIC hooks when the marker is absent, so a foreign BASIC host gets
      plain MSX-DOS instead of the VG-8020's date-prompt hang.
      🧭 **JOOST 2026-12-02, asked whether the VG-8020 steps (the date-prompt hang + the no-hooks guard) should move ahead
        of D-DISKCONTRACT's remaining gaps: "not necc. these gaps we've fixed today are very good"** -- this item keeps
        its tier and place; D-DISKCONTRACT goes on first. (Status told him: MSX-DOS boots on a VG-8020 with our disk ROM
        as a cartridge -- D-DISKROMHOST step 2, not re-measured since; BASIC there hangs at the date prompt; Disk BASIC
        under MS-BASIC needs this item's interface work.)
      📏 **BASELINE (2026-12-03), black box, the screen only** ([`xfbvg.py`](https://github.com/andete/zerobas/blob/58b6870acace/scratchpad/xfbvg.py); `--disk` = an image
        written by tools/make_test_dsk.py, no system files): the same lines -- `PRINT 1`, `PRINT FRE(0)`, `FILES`,
        `PRINT DSKF(0)` -- on the Philips VG-8020 with a STOCK disk interface (openMSX's Philips_NMS_1200 extension) and
        with zerobas's (`-ext zerobas-disk`, build/disk.rom in slot 1):
          REFERENCE ([`AE_fb_vgref1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fb_vgref1.out)): the NMS 1200 asks "Enter date (M-D-Y):" at the BASIC boot (no clock; a
            bare RETURN passes -- the earlier "Invalid date" was BASIC lines typed AT that prompt, 2026-11-26's note
            likely too), then "23432 Bytes free" / "Disk BASIC version 1.0"; FILES lists the six files; DSKF(0) 706.
          ZEROBAS ([`AE_fb_vg1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fb_vg1.out)): no date prompt (the CF-3300 has none either), "23430 Bytes free", NO "Disk BASIC
            version" line; FILES -> "Type mismatch"; DSKF(0) -> "Illegal function call". From the MSX-DOS disk with
            MSXDOS.SYS deleted ([`AE_fb_vg1dos.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fb_vg1dos.out)): "Type mismatch in 0" at the boot, FILES / DSKF "Illegal function call".
          (Predicted "FILES Illegal function call": missed -- Type mismatch on the plain disk.) MSX-DOS itself works on
          this host: D-P1NONEXP's COPY ran there byte-identical.
        ➡️ NEXT: per Disk BASIC hook, its entry state on the reference (registers, the text pointer and the cells it
          names -- NO stack word that is a ROM address: that is a reference PC), against what our handler assumes.
      📏 **HOOK ENTRY, MS-BASIC vs zerobas (2026-12-03)** -- evidence/xfbhook.py@3934b4f4d: a cartridge of OUR OWN claims the 26
        hooks hook_tab claims, each entry logs the registers, VALTYP, DAC and (HL..+7) when HL is RAM, then RETURNS
        (no stack word read, no ROM byte read). The same nine lines on both hosts:
          VG-8020, no disk ([`AE_fbhook1.out`](../../evidence/AE_fbhook1.out)): STATEMENT hooks (FILE, KILL, NAME, COPY): HL = the text pointer past
            the keyword (KBUF, $F420 / $F421), A = its next character (CHRGTR's). FUNCTION hooks (DSKF, MKI, CVI):
            the argument EVALUATED -- VALTYP 2 with the integer in DAC+2, or 3 with the string descriptor's address
            there. A plain return -> "Illegal function call", which BASIC prints through H.ERRP (it fires each
            time). OPEN -> H.FOPEN, and the screen stops after it. H.RUNC fired ONCE, at the cold start -- not per
            typed line (predicted per line: missed).
          zerobas, REPACK_NODISK ([`AE_fbhook1_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbhook1_zb.out)): EVERY hook entered with HL = the hook's own cell and A = a
            token / selector; DAC empty, VALTYP 2 throughout; no H.ERRP; OPEN reaches no hook. (The "ZB" prompt
            is zerobas's own, basic/repl.asm -- not RAM damage, as first suspected; the log moved to $9FE0..$A7FF
            anyway, below both hosts' strings and stack, and the records came out the same.)
        ➡️ So the gap is the whole convention, as the item said: zerobas must call the hooks MS-BASIC's way (text pointer
          / evaluated DAC), and the handlers must answer that way -- including how a handled statement goes back to
          BASIC without the "Illegal function call" a plain return gets.
      📏 **HOW A STATEMENT HOOK FINISHES on the VG-8020 (2026-12-03)** -- xfbhook.py `--finish N`: our H.FILE handler,
        entered through the hook's CALLF, DROPS N stack words from its entry SP (never reading them), puts page 1 back
        on BASIC's slot (`in a,($A8) / and $F3 / out`), HL := its entry HL (the statement's end), EI, `jp $4601`
        (NEWSTT, MSX2 TH ch.2). Direct mode is blind to it -- every N from 0 to 8 shows a clean "Ok", the prompt
        resets the stack ([`AE_fbfin_all.out`](../../evidence/AE_fbfin_all.out)) -- but only **N = 5** enters the second FILES with the first one's SP
        (F094 both), and in a program `10 FOR I=1 TO 3:FILES:PRINT I;:NEXT:PRINT "END"` N = 5 prints 1 2 3 END
        where N = 4 and N = 6 stop at "NEXT without FOR" ([`AE_fbfin_loop.out`](../../evidence/AE_fbfin_loop.out); predicted: hit). So a handled
        statement leaves by: SP := entry SP + 10, page 1 := BASIC, HL := past the statement, EI, NEWSTT.
        (On a host whose BASIC slot is expanded, page 1 goes back by ENASLT / the slot tables, not one OUT.)
      📏 **A FUNCTION HOOK (2026-12-03)** -- H.DSKF's handler: VALTYP := 2, DAC+2 := 777, drop N words, page 1 :=
        BASIC, EI, a plain `ret`: only **N = 4** answers -- `PRINT DSKF(0)` 777, `PRINT DSKF(0)+1` 778, both DSKF
        entries at SP F08A, no H.ERRP; N 0..3 "Illegal function call", 5 hangs, 6 prints 777 then "Syntax error"
        ([`AE_fbdskf_all.out`](../../evidence/AE_fbdskf_all.out); predicted "some N in 1..4": hit). The statement exit's 5th word is the one this
        `ret` consumes.
      📏 **AN ERROR FROM A HANDLER (2026-12-03)** -- H.KILL's handler: drop 5, page 1 := BASIC, E := 53, `jp $406F`
        (BASIC's error entry, MSX2 TH): "File not found" in direct mode; under `ON ERROR GOTO` ERR 53 ERL 10, and
        RESUME goes on ([`AE_fbkill_err.out`](../../evidence/AE_fbkill_err.out); predicted: hit).
      🧭 **THE THREE EXITS, MEASURED** -- a Disk BASIC handler under MS-BASIC, entered through its hook's CALLF, leaves
        by (a) a statement: SP := entry + 10, page 1 := BASIC, HL := past it, EI, NEWSTT $4601; (b) a function: the
        result in DAC / VALTYP, SP := entry + 8, page 1 := BASIC, EI, `ret`; (c) an error: page 1 := BASIC, E :=
        the code, `jp $406F`. (The string side follows.)
      📏 **A STRING RESULT (2026-12-03)** -- H.MKI's handler allocates with the PUBLISHED cells only: FRETOP ($F69B) -= 2,
        the bytes there, a descriptor (len, address) at (TEMPPT) ($F678), TEMPPT += 3, DAC+2 := that descriptor,
        VALTYP := 3, then exit (b): `A$=MKI$(258)` -> LEN 2, ASC 2, 1; `FOR I=1 TO 2000:B$=MKI$(I)+"X":NEXT` runs,
        FRE("") 197 of 200 ([`AE_fbmki_str.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbmki_str.out); predicted: hit). BUT with no concatenation to collect the garbage --
        `B$=MKI$(I)` alone, 2000 times -- the allocations run off the bottom of the string space: "Syntax error in
        10" ([`AE_fbmki_nogc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbmki_nogc.out); predicted: hit). So a handler that makes a string must check FRETOP against
        STKTOP and, when short, have BASIC COLLECT -- and no collector entry is published. Candidate (published
        interface only): CALBAS ($0159) into FRMEVL ($4C64) on a tokenised `FRE("")` in RAM -- FRE("") collects;
        then retry, and "Out of string space" (14) if still short.
        📏 MEASURED (2026-12-03, xfbhook.py `--gc`): FRE("")'s tokens read from a typed line in RAM ($8001: FF 8F 28 22
        22 29 00; STKTOP $F0A0, FRETOP $F168 there). The MKI$-only loop now finishes, `2 198`; after `CLEAR 4` two
        2-byte strings fit and the third answers "Out of string space", A$ / B$ intact ([`AE_fbmki_gc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbmki_gc.out);
        predicted: hit on all three). So a string-making handler needs only PUBLISHED entries: CALBAS, FRMEVL, ERROR
        and the string cells.
      📏 **A STRING ARGUMENT (2026-12-03)** -- H.CVI's handler reads its argument through DAC+2 (a descriptor: length,
        address) and answers the first two bytes as an integer, exit (b): `PRINT CVI("AB")` 16961 either way; but
        `A$="AB":FOR I=1 TO 500:X=CVI(A$+""):NEXT` dies "String formula too complex in 10" unless the handler first
        frees the temporary -- CALBAS into FRESTR ($67D0, MSX2 TH) -- and then runs to `16961 200`
        ([`AE_fbcvi_plain.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbcvi_plain.out), [`AE_fbcvi_frestr.out`](../../evidence/AE_fbcvi_frestr.out); predicted: hit). A string argument is the HANDLER's to free.
      📏 **FILES: IT STARTS AT H.PARD (2026-12-03)** -- `OPEN "A" FOR OUTPUT AS 1` with no device went to the cassette
        (it answered Ok, and the line typed during it was lost -- not a hang); its H.NULO ($FE5D, our H_FOPEN) entry is
        a file-buffer one ([`AE_fbopen1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbopen1.out)). zerobas's disk ROM claims 26 hooks, the CF-3300 35: the other ten are
        H.TIMI, H.GETP, H.NOFO, H.BINS, H.BINL, H.LOC, H.LOF, H.EOF, H.BAKU, H.PARD, H.NODE (docs/archive/spec-basic-nodisk.md
        5.2.2). With those claimed too ([`AE_fbopen2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbopen2.out)): `OPEN "A:X" ...` and `BLOAD "A:X"` both enter **H.PARD**
        first -- HL = the name's text (`A:X"`), A = 3, its length -- and a plain return is "Bad file name" (56);
        LOF(1) / EOF(1) answer "File not OPEN" before any hook (predicted "PARD first, HL on the name": hit).
      📏 **H.PARD's ANSWER (2026-12-03)** -- xfbhook.py `--set A,HLADD,CY` on H.PARD, 12 runs of `OPEN "A:X" FOR OUTPUT
        AS 1` ([`AE_fbpard_sweep.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbpard_sweep.out)): HL decides -- HL left on the name is "Bad file name" whatever A and the
        carry; HL past "A:" goes on to H.NODE, H.NOFO, H.NULO and "Ok", for A 0 / 1 / 8 and either carry (predicted
        "HL past A:, carry clear": half -- the carry did not matter here). Whether that "Ok" opened a DISK channel or
        fell back to the default device is not shown yet: H.NODE / H.NOFO returned plainly.
        THE "Ok" WAS NOT A DISK CHANNEL: after a plain H.PARD return H.NODE is entered with A $FF and H.NULO with A
        $FF (the default device); `PRINT #1` / CLOSE reach no disk hook ([`AE_fbpard_chan.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbpard_chan.out)). A plain return is
        "not mine"; A is ignored.
      📏 **H.PARD's EXIT (2026-12-03)** -- a function-style exit: drop N words, page 1 := BASIC, HL := past "A:", A :=
        1, `ret` -- N 0..6 ([`AE_fbpard_fin.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbpard_fin.out)): only **N = 4** skips H.NODE and goes on to H.NOFO and H.NULO
        entered with **A = 1**, our device (predicted "one N skips H.NODE": hit). The OPEN then answers "Internal
        error": H.NOFO / H.NULO returned plainly, so nothing opened device 1 -- the disk device's open / output /
        close is that next chain. So far every exit that HANDLES a hook is the same shape: drop 4 (+1 for NEWSTT),
        page 1 := BASIC, the answer in registers / DAC.
      📏 **THE FILE BLOCK AND H.GETP (2026-12-03)** -- H.NOFO enters with A = the device, BC = 2, DE = 1, HL past the
        statement; H.NULO with A = the device, D = it, E = the mode (2 OUTPUT), HL = the file block ($F277 for #1).
        Opening BASIC's own devices and dumping the block ([`AE_fbblock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbblock.out)): +0 = the mode (2), +4 = the device
        (CRT: $FD, LPT: $FE); unopened it is 00 ff ff 00 00 ... (CRT: / LPT: go through H.PARD / H.NOFO / H.NULO
        too, returning plainly). For device 1 BASIC writes neither: H.NULO's handler must -- with +0 := E, +4 := D
        and an exit at N 0, 2 or 3 (not separated yet) the OPEN answers Ok and the block reads 02 ff ff 00 01; then
        PRINT #1 AND CLOSE both enter **H.GETP** (A = 1, HL = block+4, DE = 4) and a plain return is "Internal
        error" ([`AE_fbnulo_fin.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbnulo_fin.out), [`AE_fbnulo_blk.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbnulo_blk.out); predicted "PRINT #1 reaches H.FILO": MISSED -- H.GETP
        first). HYPOTHESIS, untested: H.GETP is "device 1's dispatch" -- BASIC wants back the routines it then
        calls for a disk channel (MS-BASIC's per-device table).
      📏 **H.GETP IS NOT A TABLE (2026-12-03)** -- answered with HL = a RAM table of 16 entries, each a stub that logs
        its index, by a plain return and by drop 4: BASIC called NONE of them -- "Internal error" / "Syntax error"
        as before ([`AE_fbgetp.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbgetp.out); the table hypothesis: REFUTED). The MSX2 TH hook table names it "GETPTR (get file
        pointer)", H.SETF "SETFIL (set file pointer)", H.FILO "file output", H.INDS "disk input" -- ⚠️ from a
        fetch that returned that part of th-ap.txt as a SUMMARY, not text: read the table itself before relying on a
        name. The TH gives no parameters for any hook; PTRFIL ($F864, "address of file data of currently accessing
        file") and FILTAB ($F860) are the published cells nearest to "file pointer".
        HL = the block ($F277) by a near-plain return or drop 4 does not do it either: PRINT #1 / CLOSE answer as
        before ([`AE_fbgetp_ptr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbgetp_ptr.out); predicted "one of the two reaches H.FILO": MISSED).
      🧭 **SPLIT (2026-12-03):** the hooks that are NOT file channels are mapped end to end -- statements (FILES,
        KILL, NAME, COPY, DSKO$ ...), functions (DSKF, MKI$ / MKS$ / MKD$, CVI / CVS / CVD, DSKI$), errors, string
        results and arguments -- and their design can start: one handler set on the measured exits, and zerobas BASIC
        calling those hooks the same way. The CHANNEL chain (OPEN / PRINT # / INPUT # / CLOSE / EOF / LOC / LOF / GET
        / PUT, and BLOAD / BSAVE through H.BINL / H.BINS) is its own measurement thread from H.GETP on: a plain
        return there is "Internal error", and neither a table nor the block in HL answers it.
      🔴 **THE DROP COUNTS ARE THE BIOS'S, NOT BASIC'S (2026-12-03)** -- xfbhook.py `--frame`: H.FILE := `jp` a RAM stub
        that records SP and then does the hook's RST 30h (CALLF) itself; the handler's SP minus the stub's is the
        BIOS's CALLF frame. VG-8020 (Microsoft BIOS): $F09A -> $F094, **3 words**; C-BIOS (REPACK_NODISK): $F096 ->
        $F08C, **5 words** ([`AE_fbframe_vg.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbframe_vg.out), [`AE_fbframe_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbframe_zb.out)). So "drop 4 / drop 5" is 3 CALLF words + 1 / 2 of
        BASIC's: one handler set cannot hard-code it for both hosts. ➡️ A design question before any handler is
        written: (a) C-BIOS's CALLF frame made the references' 3 words (measurable black box, as here: a C-BIOS fix,
        staged in the repack), or (b) the handlers find BASIC's frame another way. 🧭 **JOOST 2026-12-03: (a) -- "Fix C-BIOS's
        CALLF"**: D-CALSLTSTACK, which this item's handlers wait for.
        ⚠️ CORRECTED (2026-12-03, D-CALSLTSTACK): the references' frame is 3 words for a NON-expanded target and 7 for
        an expanded one (the CF-3300's 3-1 disk ROM); the VG-8020 rows above are the cartridge case. A disk ROM knows
        its own slot. And STATEMENT handlers can leave by SP := (SAVSTK), NEWSTT -- no count at all (measured on the
        VG-8020); FUNCTION handlers still count. (The probe's end callback hit a Tcl
        error on zerobas's screen dump -- "can't read u" -- which is why some zerobas runs timed out; caught now.) Then the design: one handler set on this
          convention, and zerobas BASIC calling its hooks this way.
      🧭 **PLAN (2026-12-03), after D-CALSLTSTACK (C-BIOS's frame = the references', pushed 0e4731ec):** every exit now has a
        BIOS-independent shape -- statements: SP := (SAVSTK), NEWSTT; functions: drop 3 / 7 (this ROM's own slot: not
        expanded / expanded) + BASIC's 1, `ret`; errors: E, ERROR; strings: the published cells + FRMEVL on FRE("").
        What is left is zerobas's half, in this order, each slice measured on BOTH hosts (VG-8020 + the extension,
        REPACK_DISK):
        (1) zerobas serves the entries the handlers call, at their published addresses (D-BASICPUB's "as needed" is
            now needed): NEWSTT $4601, ERROR $406F, FRMEVL $4C64, FRESTR $67D0 (and CHRGTR $4666 if a handler parses).
            Today: READYR $409B is pinned already; $4601 is inside var_name_key, $406F inside init, $4C64 inside
            eff_chain, $67D0 cas_ascii_setup's first byte, $4666 inside vst_suffix -- each a 3-byte veneer pinned
            there (the code around it split), and a wrapper where zerobas's routine takes other registers.
            Main page-1 bytes: priced before building (make basic-reloc).
        (2) ONE hook end to end -- H.DSKF (a function: DAC in, DAC out): zerobas calls it with the argument evaluated
            in DAC / VALTYP, as MS-BASIC; the disk ROM's handler answers by the function exit. DSKF(0) on both hosts.
        (3) the statements (FILES / KILL / NAME / COPY / DSKO$ ...) by SAVSTK + NEWSTT; then MKI$ / CVI and the rest;
            then the error route (H.ERRP) and the disk messages.
        (4) the channel chain (H.PARD .. H.GETP ..), still unmeasured past H.GETP.
        The disk ROM stays 16 KB (Joost): each handler's rewrite is priced against its current body.
      📏 **SAVSTK AT A HOOK, BOTH HOSTS (2026-12-03)** -- xfbhook.py now logs SAVSTK ($F6B1) where it logged IY (a CALLF
        target's IY is the BIOS's): at H.FILE, direct mode and inside a program, SAVSTK is $F09E / $F085 on the
        VG-8020 AND on zerobas -- the anchor already agrees (D-WSZERO S8's re-homing) -- but the handler's SP is
        $F094 / $F07B on the VG-8020 and $F090 / $F077 on zerobas: zerobas's hook call site is 2 words deeper
        ([`AE_fbsavstk_both.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsavstk_both.out)). The SAVSTK exit does not care; a FUNCTION hook's count does, so zerobas must
        call the function hooks at MS-BASIC's depth.
        ⚠️ FOR STEP (1): zerobas's exec_stmt ends a line by `ret z` to its line driver (basic/interp.asm es_disp);
        MS-BASIC's NEWSTT goes on to the next line itself. So $4601 cannot be `jp exec_stmt` with SP = SAVSTK: it
        needs the run loop's own continuation (next line in a program, the prompt in direct mode) without a return
        word -- read run_prog / dispatch_line first.
      ✅ **STEP 1a DONE (2026-12-03): NEWSTT at $4601** (basic/vars.asm, pinned in front of var_name_key; evidence/
        newstt_edit.py): `call exec_stmt` -- a ':' goes on, the line's end `ret`s back here -- then `jp rp_ran`
        (basic/program.asm, just after rp_run's own `call exec`; direct and run mode both pass there with SP =
        SAVSTK). 14 B of the pad before $475A (174 -> 160). MEASURED (xfbhook.py `--newstt-text`: H.FILE's handler
        SP := (SAVSTK), HL := a tokenised `:PRINT "Q"` + a 0000 line link in RAM, `jp $4601`): Q and the prompt, and
        the next line runs, on the VG-8020 AND zerobas ([`AE_newstt_both.out`](../../evidence/AE_newstt_both.out); predicted: hit). Learned: MS-BASIC's
        NEWSTT follows the line LINK after a line's end byte (random bytes there: "Syntax error in 0"); zerobas's
        uses CURLINE -- the same for any HL inside BASIC's own text, which is all a handler passes. The same test
        through H.FILE's real entry HL is "Syntax error" on zerobas ([`AE_fbsavstk_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fbsavstk_zb.out)): zerobas still enters H.FILE
        with HL = the hook cell -- step 3's call-site change. (The probe now reads SCREEN 0's name table from VRAM:
        openMSX's get_screen threw "can't read u" on zerobas's machine.)
      ✅ **STEP 1b DONE (2026-12-03): ERROR at $406F** (basic/interp.asm; [`error_edit.py`](https://github.com/andete/zerobas/blob/c3ea4ac7e403/scratchpad/error_edit.py)): init jumps over the pinned
        `jp zb_error` at the boundary before `call init_ext_roms`; zb_error (`ld a,e / jp raise_error`: MS-BASIC's code
        comes in E, raise_error takes A) and init's TXTCEIL choice (init_ceil, moved out for the room) sit in the $6CF3
        pin's pad (basic/files.asm; 283 -> 254 B). MEASURED on zerobas -- H.KILL's handler: page 1 := BASIC, E := 53,
        `jp $406F`: "File not found" in direct mode, ON ERROR `53 10`, RESUME to BACK, as the VG-8020
        ([`AE_fbkill_err_zb.out`](../../evidence/AE_fbkill_err_zb.out), [`AE_fbkill_err.out`](../../evidence/AE_fbkill_err.out); predicted: hit).
      🧭 **JOOST 2026-12-03 -- MATCH THE REFERENCE AT THE INTERFACE:** asked how zerobas's private value conventions meet
        the handlers ("We need to match the reference obviously?"), then, for floats, chose "BCD at the interface".
        So: VALTYP at $F663 with the reference's codes (2 integer / 3 string / 4 single / 8 double) -- reversing D-REHOME's
        REJECT for VALTYP (sysvars.inc) --; a string result as DAC+2 -> a [len][address] descriptor, the reference's
        (D-STRPTRDAC); a number in DAC in the reference's BCD wherever outside code can see it -- hook calls (MKS$ /
        CVS ...), USR, the published entry points (FRMEVL ...) -- with zerobas's binary float core unchanged inside.
        FRMEVL ($4C64, step 1c) needs all three: an instruction starts exactly at $4C64 and the 5 B pad before $4EF8 is
        exactly a `jr` + the pinned `jp`.
      ✅ **STEP 1c DONE (2026-12-03): FRMEVL at $4C64** (basic/expr.asm: eff_chain `jr`s over the pinned `jp zb_frmevl`, the
        $4EF8 region's 5 B exactly; zb_frmevl in the $6CF3 pad, basic/files.asm, 254 -> 179 B; [`frmevl_edit.py`](https://github.com/andete/zerobas/blob/02568ee82635/scratchpad/frmevl_edit.py)):
        HL = the text in, HL past the expression out, the value in DAC / VALTYP in the reference's shapes (Joost's
        interface ruling) -- USR's D-ADDR29 marshalling: a whole-expression string -> DAC+2 = its descriptor, VALTYP 3;
        otherwise ev_logic with FACTYP reset to 2 first (as eval), an integer at DAC+2 with DAC+0..1 = 0, a float the
        whole DAC (zerobas's FAC is DAC and already BCD -- my "binary floats" in the question to Joost was WRONG).
        MEASURED (xfbhook.py `--frmevl-text`, a handler CALBAS-ing $4C64 on RAM text): `3*4` VALTYP 2, DAC 00 00 0C 00,
        HL at the end; `"AB"+"C"` VALTYP 3, DAC+2 = $F67A; `1.5` VALTYP 4, DAC 41 15 00 00 -- byte for byte the
        VG-8020's ([`AE_frmevl_both.out`](../../evidence/AE_frmevl_both.out); predicted: hit, but the integer missed on the first build: ev_logic writes
        FACTYP only for a non-integer, so a stale 8 stood -- set_factyp2 first).
      ✅ **STEP 1d DONE (2026-12-03): FRESTR at $67D0** (basic/cload.asm: pinned `jp zb_frestr` in front of cas_ascii_setup,
        which started exactly there; zb_frestr in the $6CF3 pad, basic/files.asm, 179 -> 146 B; [`frestr_edit.py`](https://github.com/andete/zerobas/blob/9f161b336f44/scratchpad/frestr_edit.py)):
        VALTYP must be 3 (else Type mismatch); DAC+2's descriptor, if it is the top of the published TEMPST stack, is
        popped; HL := the descriptor. MEASURED (xfbhook.py `--frestr-after`: FRMEVL on `"AB"+"C"`, then CALBAS $67D0):
        TEMPPT $F67D -> $F67A and HL $F67A on BOTH hosts ([`AE_frestr_both.out`](../../evidence/AE_frestr_both.out); predicted: hit).
        ➡️ STEP 1 IS COMPLETE: NEWSTT, ERROR, FRMEVL, FRESTR are served at their published addresses. Next: step 2 --
          H.DSKF end to end (zerobas calls it with the argument in DAC / VALTYP; the disk ROM answers by the function
          exit), on both hosts.
      🧭 **STEP 2 DESIGN (2026-12-03), H.DSKF -- to measure as it is built:**
        zerobas (basic/expr.asm ev_ff_dskf): a deferred argument error (FPERR) answers 0 WITHOUT calling the hook (the
        check moves out of hk_dskf: FPERR is zerobas's private cell, junk on an MS host); else DAC := 0 / DAC+2 := the
        drive, VALTYP 2, `call dskf_hook` (= `call H_DSKF / jp` Illegal function call -- MS-BASIC's shape, so the
        handler's drop of the CALLF frame + 1 lands back after `call dskf_hook`), then DE := DAC+2. IX / IY guarded.
        disk ROM (hk_dskf): the drive from DAC+2; 5 / 62 as now but by the ERROR exit; the count to DAC+2, DAC+0..1 :=
        0, VALTYP 2; the FUNCTION exit. Leaving page 1 needs code in RAM: the published RDPRIM ($F380, page 3 on both
        BIOSes: `out ($A8),a / ld e,(hl) / ld a,d / out ($A8),a / ret`) is that code -- with the stack's top already
        the continuation and A = D = the primary-slot value with BASIC (slot 0) in page 1:
          function:  SP += 2 x (frame + 1) (frame 3, 7 if this ROM's slot is expanded), `jp $F380`;
          statement: SP := (SAVSTK), push $4601, HL = past the statement, `jp $F380` (HL kept; its read harmless);
          error:     push $406F, HL -> a page-3 cell holding the code, `jp $F380` -- RDPRIM's own `ld e,(hl)` IS E.
        No new RAM. (A host whose slot 0 is expanded needs the secondary too -- not an MSX1 target.)
      ✅ **STEP 2 DONE (2026-12-03): H.DSKF END TO END, ONE HANDLER ON BOTH BASICs** ([`dskf2_edit.py`](https://github.com/andete/zerobas/blob/9f161b336f44/scratchpad/dskf2_edit.py); room:
        [`carve_fb2.py`](https://github.com/andete/zerobas/blob/9f161b336f44/scratchpad/carve_fb2.py), 27 B from five carves re-read against their code): hk_dskf takes the drive from DAC+2,
        answers 5 / 62 through hk_err_exit (8 B: E := A, CALBAS into ERROR $406F -- simpler than the RDPRIM route the
        design had for errors, since ERROR resets the stack) and leaves by hk_fn_exit (21 B, in front of $4E4B: drop 3 /
        7 + 1 words by HOOK_SLOT, then RDPRIM $F380 with A = D = page 1 on slot 0). zerobas: ev_ff_dskf is a `jp` to
        ev_dskf_body (basic/files.asm, the $6CF3 pad, 146 -> 101 B -- it no longer fitted in front of the $67D0 pin;
        two `jr`s across that pin became `jp`): FPERR -> 0 with no hook; else DAC / VALTYP, `call dskf_hook` (= `call
        H_DSKF / jp gb_illegal`), DE := DAC+2.
        MEASURED, the same lines on both hosts ([`AE_dskf2_both.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dskf2_both.out); [`xfbvg.py`](https://github.com/andete/zerobas/blob/58b6870acace/scratchpad/xfbvg.py) now reads the screen from VRAM too):
          VG-8020 + our disk ROM as a cartridge: `DSKF(0)+1` 707, `X=DSKF(0):PRINT X` 706 (the NMS 1200's 706; this
            morning "Illegal function call"), DSKF(-1) "Illegal function call", DSKF(9) **"Unprintable error"** -- the
            code is 62, but MS-BASIC has no text for it: a disk ROM prints it through H.ERRP (step 3);
          zerobas REPACK_DISK: 706 / 707 / Bad drive name / Illegal function call / 706, as before the change.
        (Predicted: hit, but for DSKF(9) on the VG-8020 -- I expected "Bad drive name" and forgot H.ERRP.) The disk
        ROM's date question on a non-booting disk (D-STEP7DATE, as both references) needs a RETURN first in these runs.
      📏 **H.ERRP's ANSWER (2026-12-03)** -- MS-BASIC enters H.ERRP with E = the error code (and HL = $3D75); after a plain
        return it prints the E-th 0-terminated string counted FROM 0 at HL: our handler, HL := $9E00 = "X0",0,"X1",0,
        "X2",0 in RAM, E := 1 -> `ERROR 62` prints X1; E := 2 -> X2; HL := a one-string table with E left at 62 prints
        nothing (it walks 62 strings into RAM) -- for ERROR 5 too, so HL is always the table ([`AE_fberrp.out`](../../evidence/AE_fberrp.out); predicted
        "HL = the text": MISSED, it is a TABLE + E). So a disk ROM answers a disk code by HL := its message, E := 0 --
        in RAM (page 1 is BASIC again when it prints). FBUFFR is NOT usable: the text put there prints as nothing,
        direct and `in 10` alike -- BASIC overwrites it first (predicted "intact": MISSED). What works: the handler
        PRINTS its own text (CHPUT $00A2 from the disk ROM) and returns E := 0, HL -> a 0 byte (an empty string):
        `ERROR 62` -> "Bad drive name", `10 ERROR 62` + RUN -> "Bad drive name in 10" ([`AE_fberrp.out`](../../evidence/AE_fberrp.out); predicted:
        hit). No message buffer -- one zero byte in a RAM cell the disk ROM owns. zerobas then calls H.ERRP the same
        way (E = the code) and prints the E-th string at HL after it.
        ➡️ STEP 3a PLAN (the error route): disk ROM hk_errp (kernel.asm; prints 66 / 68..70 through CHPUT) takes the code
          from E (MS-BASIC's), and after printing returns E := 0, HL -> a 0 byte (a disk-ROM RAM cell zeroed first, e.g.
          DISKOP_ERR); not ours: E / HL untouched (MS-BASIC prints from its own table). ~10 B more in a region with 2 left:
          a carve first. zerobas: the sub ROM's errmsg tenant calls H_ERRP with A = the code today and reads CF; it
          sets E := the code too and reads "E came back 0" as printed (its page 1 was 25 B on 2026-12-03).
      ✅ **STEP 3a DONE (2026-12-03): H.ERRP, MS-BASIC's way, on both BASICs** ([`errp_edit.py`](https://github.com/andete/zerobas/blob/4a6bb090e40f/scratchpad/errp_edit.py)): hk_errp takes the
        code from E; a code it hosts (66, 68..70) is printed through CHPUT, then E := 0 and HL := $FB23 (the second
        interface's drive count, 0 on both hosts with one interface: [`AE_fbdrvtbl.out`](../../evidence/AE_fbdrvtbl.out) -- Tcl wrote byte $87 as
        UTF-8 `c2 87` there); others return untouched. Room: hk_dskf no longer zeroes DAC+0..1 (VALTYP 2 reads DAC+2
        only), the not-ours exits are `ret nc` / `ret z`, and hke_pr's `scf` went (no caller of drv_select /
        dsl_prompt / fcb_drv reads that carry -- checked); the $75A5 pad 2 -> 4. zerobas: sub/errmsg.asm em_offer passes
        E = the code and reads "E came back 0" (sub page 1 25 -> 23 B).
        MEASURED ([`AE_errp_both.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_errp_both.out)): VG-8020 + our disk ROM -- `ERROR 69` "Disk I/O error", `10 ERROR 70` +
        RUN "Disk offline in 10", `ERROR 5` "Illegal function call"; zerobas the same. DSKF(9)'s 62 is still
        "Unprintable error" on the VG-8020: 60..65's texts are zerobas's (sub/errmsg.asm em_table), not the disk ROM's
        -- moving them was measured not to fit (90 B, D-NODISKERRTXT). ➡️ For a foreign BASIC the disk ROM must host
        60..65 too: room first.
      ✅ **STEP 3b (part): CHRGTR at $4666** ([`chrgtr_edit.py`](https://github.com/andete/zerobas/blob/2e97dbe5da7d/scratchpad/chrgtr_edit.py): vst_suffix `jr`s over the pinned `jp zb_chrgtr`,
        5 B of the $475A pad; zb_chrgtr in the $6CF3 pad, 101 -> 83 B): HL past blanks to the next byte, A = it, Z on ':'
        or the end byte, C on '0'..'9'. MEASURED (xfbhook.py `--chrgtr-text`: a handler CALBAS-ing $4666 three times on
        RAM text; [`AE_chrgtr_both.out`](../../evidence/AE_chrgtr_both.out)): ` A:` and `12 ` give the VG-8020's A, HL, Z and C on every step; F is
        the VG-8020's byte except a digit's N bit ($21 here, $23 there -- undocumented, and no handler reads it). One
        difference left on purpose: a NUMBER TOKEN ($11..) -- MS-BASIC's CHRGTR handles the constant itself (HL came
        back $46E6); a handler takes numbers through FRMEVL, never by walking a constant.
        ➡️ NEXT: the statement exit (SP := (SAVSTK), push $4601, `jp $F380` RDPRIM) as a shared disk-ROM routine, and
          ONE statement end to end -- KILL: zerobas calls H.KILL with HL = the text past KILL, A = CHRGTR's char; the
          handler parses the name with FRMEVL / FRESTR, kills, and leaves by the statement exit.
      📏 **STEP 3b's REAL COST (2026-12-03, by reading):** every file statement's handler gets its name through hk_fname2 ->
        fname_ev -> calbak into zerobas's fname_expr, then zerobas's pdfcb_resume / parse_disk_fcb (basic/pdfcb-body.inc,
        with build_83_name, bl_upcase, pdf_baddrive, pdf_badname -- all main-ROM) builds DISK_FCB_NAME. On an MS host none
        of that exists: the disk ROM needs its OWN name parser (a real disk ROM has one) -- ~80-100 B -- plus the
        statement exit (~14 B). The disk ROM has single bytes free. ➡️ NEXT: a carve round for ~120 B (moving whole
        routines between regions, as the 2026-12-03 reviews proposed: wh_pre / wrseq_flush / bdd_nr out of $75A5), then
        the parser (FRMEVL -> descriptor -> FRESTR -> 8.3 + drive, errors 56 / 62 through hk_err_exit) and KILL end to
        end; then NAME, FILES, COPY on the same parser.
      🧭 **JOOST 2026-12-03 -- SCOPE ("Verbs now, channels later"), after the disk-ROM budget (evidence/disk-rom-budget.md:
        the 16 KB is about full of necessary code; D-FOREIGNBASIC needs ~900-2000 B, most of it the file-channel chain):
        on a foreign BASIC this item delivers the statement / function verbs (FILES, KILL, NAME, COPY, DSKF, DSKI$ /
        DSKO$, MKx$ / CVx, FORMAT), the error texts and MSX-DOS. The channel chain is D-FOREIGNCHAN (measure and price
        first). The budget page also maps the shared .inc bodies (Joost: "code in a .inc ... only used from one
        place"): which are single-use, which two ROMs both carry.
      📏 **STEP 3b's ROOM, MEASURED (2026-12-03, after D-FOREIGNCHAN move 1 freed 136 + 88 B):** KILL end to end is written
        ([`fbkill_edit.py`](https://github.com/andete/zerobas/blob/af9029b45c59/scratchpad/fbkill_edit.py) -- NOT applied): fb_fname (FRMEVL / FRESTR, the string into SECTOR_BUF closed by a `"`)
        42 B, fb_parse (parse_disk_fcb's drive rule) 45 B, fb_83 (build_83_name ported line for line) 153 B, fb_stmt_end
        (SAVSTK, NEWSTT through hk_fn_exit's RDPRIM tail) 12 B = **252 B**; zerobas's ex_kill becomes `call zb_chrgtr /
        call H_KILL / jp gb_illegal` and hk_kill raises its own 53 / 64 / DISKOP_ERR. The disk ROM has **233 B** in runs
        (0x00 >= 8 B): $4BA5 132, $4692 40, $502E 32, $437E 20, $7598 13 (`toupper equ hkn_up`, the same 9 bytes --
        evidence/diskngram.py@75c35e018), and fb_83 alone is bigger than the biggest run. ➡️ NEXT, as one slice: (1) defragment --
        move dout_row_b + a0_ix -> $4692, dwr_secidx -> $502E, dout_slot0 -> $437E, fw_refuse -> $7598 (each checked for
        fall-through / jr reach first), which grows the $4C29 run to ~220 B; (2) fold fb_parse into fb_83's hole
        (fall-through, 56 raised once in fb_fname: ~8 B); (3) convert NAME, FILES and COPY to the same convention in the
        same slice -- hk_fname2 / fname_fcb / fname_ev and their DISKOP_STATUS tails go, ~40 B, which closes the gap.
        The diskngram pairs ranked above that (fwd_byte / fdc_rd_byte, fwd_blk / fdc_rd_blk: the FDC's per-byte
        loops) are NOT candidates -- a shared loop costs a branch per byte in a timed path.
      ✅ **(1) DEFRAGMENTED (2026-12-03, [`defrag_fb_edit.py`](https://github.com/andete/zerobas/blob/af9029b45c59/scratchpad/defrag_fb_edit.py)):** dout_row_b + a0_ix -> in front of $46BA,
        dwr_secidx -> $504E, dout_slot0 -> $4392, fw_refuse -> $75A5 (each ret / jp-ended, reached by call / jp only);
        the $4C29 run is 220 B (predicted 220: hit). Still ~24 B short for KILL alone (fb_* ~244 B with (2)): (3) stays
        the plan. The $7F80-$7FBF zero run is the dead FDC window, not room.
      ✅ **(1b) CARVED 62 B (2026-12-03, [`carve62.patch`](https://github.com/andete/zerobas/blob/91afb407d229/scratchpad/carve62.patch) -- a subagent's read-only search, every hunk re-read
        here):** set_c28 / set_c30 (the +28 / +30 cluster-cache stores at seven sites, 18 B), get_rr at four sites
        (12), set_first / set_hl_first at three (12), the DISKOP_ERR raise tail shared (dwr_seterr, 10), frnd_pass_len
        returning FAT_MBUF + within (7 net), three jp -> jr (3). The $4C29 run is 232 B -- exactly fb_fname + fb_parse
        (folded) + fb_83; fb_stmt_end (12) goes in front of $5C11 (13 B). Subject suites green, the memory-edge ones
        too (dimedge, deepexpr, stackpool, clearpool: the new call levels are inside disk handlers, not tenants).
        ➡️ NEXT: [`fbverbs_edit.py`](https://github.com/andete/zerobas/blob/91afb407d229/scratchpad/fbverbs_edit.py) -- KILL, NAME and COPY converted together (supersedes fbkill_edit.py).
      ✅ **STEP 3b DONE FOR KILL, NAME AND COPY (2026-12-03, [`fbverbs_edit.py`](https://github.com/andete/zerobas/blob/91afb407d229/scratchpad/fbverbs_edit.py)):** MS-BASIC's statement-hook
        convention on BOTH BASICs. zerobas's ex_kill / ex_name / ex_copy: `call zb_chrgtr / call H_xxx / jp gb_illegal`
        (unclaimed: Illegal function call, as before). The disk ROM: fb_fname (FRMEVL, FRESTR, the string into
        SECTOR_BUF, then parse_disk_fcb + build_83_name ported -- fb_parse / fb_83), hkn_done decoding the three verbs'
        0 / 1 / 2 / 3 / 4 itself (53 / the statement exit / DISKOP_ERR / 5 / 2, raised through ERROR), fb_stmt_end
        (SAVSTK, NEWSTT through hk_fn_exit's RDPRIM tail). hk_fname2 / fname_fcb are gone. 🔴 **zerobas's FRMEVL
        ($4C64) had two gaps the verbs found** (zb_frmevl): a string followed by anything but the end / ':' / ',' / ')'
        went the numeric way -- `"A" AS "B"`, `"A" TO "B"` were Type mismatch (now: an operator token $EE..$FC goes
        numeric, anything else ends the expression, as MS-BASIC's) -- and leading blanks were not skipped (the name
        after `AS ` / `TO `), and an EMPTY expression was not Missing operand (`KILL` alone: 24 on the CF-3300, 13 here -- the
        gate's kwsweep row t8killdeletefile24; MS-BASIC's FRMEVL raises 24 at the statement's end, so does zb_frmevl now).
        tests/test_hk_auto_name.py: NAME rows trap fb_fname / fb_stmt_end / hk_err_exit.
        MEASURED on the VG-8020 + this disk ROM as a cartridge (evidence/AE_fbverbs_vg.out@a5bdd1314; test720.dsk): `COPY ..
        TO ..:PRINT "C"` C, `NAME .. AS ..:PRINT "N"` N, `KILL ..:PRINT "K"` K, KILL again File not found, NAME
        without AS Syntax error, `KILL "A+B"` Bad file name, `KILL 5` Type mismatch, ON ERROR -> `53 10` and RESUME
        NEXT; zerobas the same (AE_fbverbs_ref.out), with texts where MS-BASIC has none: 62 / 65 print "Unprintable
        error" on the VG-8020 (60..65's texts: the step 3a note). Predicted: all of it -- MISSED twice before the hit
        (the FRMEVL end rule, then the blanks), each caught by the subject suites. ⚠️ Probe note: with xfbvg.py the
        first line after the date RETURN is lost; send two empty lines. And the MSX-DOS disk with MSXDOS.SYS removed
        (`--nodos`) boots the VG-8020 + this ROM to `Type mismatch in 0` with the hooks not installed -- with the
        09:01 ROM (9f161b33) too, so not this slice's; UNMEASURED on the CF-3300 -- to file if it reproduces there
        differently. ➡️ NEXT: FILES / LFILES (H.FILE), then DSKI$ / DSKO$, MKx$ / CVx, FORMAT.
      📏 **WHOSE ARE THE DISK ERROR TEXTS? MEASURED (2026-12-03, [`xerrtexts.py`](https://github.com/andete/zerobas/blob/e1ad28dd6a43/scratchpad/xerrtexts.py) -> evidence/AE_errtexts_vg.out;
        Joost: "And we're sure they belong there?"):** `ERROR n` for 50..71 on a VG-8020 with NO disk ROM prints its
        own texts for 50..59 (FIELD overflow .. File not OPEN) and "Unprintable error" for EVERY one of 60..71; with a
        reference disk interface (Philips NMS 1200) 60..71 print Bad FAT, Bad file mode, Bad drive name, Bad sector
        number, File still open, File already exists, Disk full, Too many files, Disk write protected, Disk I/O error,
        Disk offline, Rename across disk. So MS-BASIC's table ends at 59 and **60..71 are the DISK ROM's** (through
        H.ERRP) -- twelve texts, not step 3a's "60..65": ours hosts 66 / 68..70, zerobas's sub ROM (sub/errmsg.asm
        em_table) the other eight (60..65, 67, 71), which an MS host therefore lacks.
        ➡️ Consolidation, not a carve: move the eight into the disk ROM's hk_errp (~125 B there) and out of the sub ROM
        (the same bytes freed where room is scarcest); zerobas's em_offer already asks H.ERRP first. A diskless zerobas
        then prints "Unprintable error" for 60..71 as the diskless VG-8020 does -- check nodisk-acceptance's pinned
        divergences for these codes when doing it. Room: the disk ROM's runs are single bytes after step 3b; FILES'
        conversion and NAME / COPY's leftovers are the next sources.
      ✅ **STEP 3b: FILES / LFILES (2026-12-03, [`fbfiles_edit.py`](https://github.com/andete/zerobas/blob/cf7944b0b44b/scratchpad/fbfiles_edit.py)).** H.FILE is entered with HL = the text past
        the token, FILES with A = CHRGTR's byte and LFILES with A = 1 (evidence/AE_fbfiles_entry.out, the VG-8020);
        hk_files picks LFILES by A = 1 (it read the token back at FN_RESUME - 1), takes the pattern through fb_fstr
        (fb_fname's first half, split out) and hkf_pat on SECTOR_BUF (its name arm fb_parse, not a call-back), and ends
        through hkn_done. fname_ev went; f83_end moved to the $607B hole to pay for the split. Main: ex_files /
        ex_lfiles are CHRGTR + `call H_FILE`; verb_run, kill_status and ks_nz_diskerr went (no callers left).
        MEASURED on the VG-8020 + this disk ROM (evidence/AE_fbfiles_vg.out@a5bdd1314): `FILES:PRINT "F"` lists then F,
        `FILES "*.BAS"` the three, `FILES "A:"` everything, `FILES "NOPE"` File not found, `FILES ""` Bad file name;
        `LFILES` waits on the absent printer there exactly as with the NMS 1200 (the reference disk ROM).
        ➡️ NEXT: the error texts 60..71 into the disk ROM (the note above), DSKI$ / DSKO$, MKx$ / CVx, FORMAT.
      📏 **THE TEXTS' PRICE (2026-12-03, after FILES):** the twelve as prefix + suffix ("Bad " x4, "File " x2, "Disk " x5,
        two whole: Too many files, Rename across disk) are ~165 B with their index, against today's hk_errp table ~50 B
        ("Disk " + 66 / 68..70): **~115 B net**, as one table. The disk ROM's free bytes are ~200 B but in runs of 4..10 B
        (the largest: $4006 10 -- the header, not usable -- $77AF 9, $5FDD 8, $4364 8); so the move needs a defrag like
        step 3b's (whole call-entered routines into the small runs, growing one run to ~120 B) and/or a carve. The sub
        ROM's em_table loses the same eight texts (its page 1: the scarcest region).
      ✅ **THE TEXTS' ROOM (2026-12-03, [`fbroom.patch`](https://github.com/andete/zerobas/blob/96035b35c1f2/scratchpad/fbroom.patch) -- a read-only subagent's plan, its carves re-read here):**
        a 128 B run in front of $75A5 (it was 4 B): 56 B carved -- 9 aliases onto byte-identical tails, 4 tail jumps,
        dout_part (hk_chclose_e / hk_chclose's common partial-record write), 3 inline copies as calls, dwf_ch's
        page-local FCH_MODES lookup -- and 24 whole routines (each call / jp-entered, terminator before, terminator last,
        no `jr` across an edge) moved: 6 out of the region (rh_flush, cc_ctlc + cinl_echo + ce_out, wh_pre, img_inval,
        wa_patch, wr_reset) and 18 between other regions to make their holes. Every pin kept its address; 16 pinned
        `jp`s now name a moved target. Subject suites green (21: BDOS, console, DSKIO, FORMAT, CLOSE, COPY, ASCII, full /
        protected disks, messages); tests/test_bdosbasic.py now expects BDOS $0E at seldsk_set (seldsk_drv_body was a
        lone `jp` to it). Twelve texts + code ~200 B: the 128 B run plus the old hk_errp's ~75 B.
      📏 **THE TEXTS, PRICED EXACTLY (2026-12-03, after 96035b35):** suffixes 60..71 (FAT, file mode, drive name, sector
        number, still open, already exists, full, Too many files, write protected, I/O error, offline, Rename across disk)
        ~138 B with terminators; prefixes chosen BY RANGE ("Bad " 60..63, "File " 64..65, "Disk " 66 / 68..70; 67 and 71
        whole) ~17 B; the pick-and-print code ~50 B -- ~205 B, against the 128 B run in front of $75A5 plus the old
        hk_errp's ~79 B (code + the "Disk" table). The strings alone overflow the 128 B run by ~10 B and a table split
        across two holes costs more code than it saves. ➡️ NEXT: ~15-20 B more in the $607C..$75A5 region (a small
        carve or one more move out of it), then the texts; then the sub ROM drops em_table's 60..65 rows and texts and
        its diskless gate (a diskless zerobas then answers "Unprintable error" through H.ERRP's bare `ret` alone).
        (96035b35's message says "FULL if the day allows"; gate_wt's planned selection ran -- GREEN.)
      ✅ **THE ERROR TEXTS 60..71 ARE THE DISK ROM'S NOW (2026-12-03, [`errtexts_edit.py`](https://github.com/andete/zerobas/blob/e1ad28dd6a43/scratchpad/errtexts_edit.py)):** hk_errp in front of
        $75A5 hosts all twelve (a prefix by range, the suffix by index; the old 66 / 68..70 hk_errp left its site in the
        same region, which is what made it fit -- 0 B left). The sub
        ROM's em_table lost 60..65, their texts and D-NODISKERRTXT's diskless gate: sub page 1 23 -> 145 B. MEASURED
        (evidence/AE_errtexts_zb.out): zerobas DISK prints all twelve as the CF-3300 / NMS 1200 -- 67 "Too many
        files" and 71 "Rename across disk" are NEW (it printed "Unprintable error"); zerobas NODISK prints "Unprintable
        error" for all twelve, as the diskless VG-8020 (through H.ERRP's bare `ret` alone).
        ✅ **A DIRECT-MODE disk-ROM text HUNG MS-BASIC (since step 3a) -- FOUND AND FIXED (2026-12-03):** `ERROR 61` typed at
        the VG-8020's prompt printed the text and then no "Ok", no input (in a program "... in 10" and Ok followed); step
        3a's own reading shows it for `ERROR 69`, missed then. Separated with the test cartridge, one register at a time
        (evidence/AE_errphl.out): its exit hangs exactly when HL = $FB23 -- even with a 0 written there -- and not with
        HL at another RAM 0 ($F300, $9E00). WHY MS-BASIC cares about $FB23 is unknown (black box). hk_errp now returns
        HL = DISK_FCB_DRV (this ROM's claim) with a 0 written there; the `ei` added this morning went again to pay for it
        (the cartridge's exit has none and BASIC's keyboard works after it). MEASURED (evidence/AE_errtexts_vgzb.out@a5bdd1314):
        the VG-8020 + this disk ROM prints all twelve in direct mode, the next lines run.
      🧭 **JOOST 2026-12-03 -- MKI$ / MKS$ / MKD$ (and CVx) ON A FOREIGN BASIC: "leave for now, investigate further how
        the seam works on a real system later".** The question put: MS-BASIC publishes no string allocator (MSX2 TH ch. 2
        lists CHRGTR, FRMEVL, FRMQNT, GETBYT, FRESTR, PTRGET, NEWSTT, READYR), and "this should not add more
        duplication" (Joost) rules out a second allocator in the disk ROM. Options weighed: BASIC builds the string
        through FRMEVL on a generated `CHR$(..)+..` (no second allocator, slower), or direct string-space writes through
        FRETOP / TEMPPT (a second allocator: refused). ➡️ PARKED: first measure, black box, how a reference disk ROM's
        MKx$ meets MS-BASIC at that seam (H.MKI entered with VALTYP 2 / the value in DAC -- evidence/AE_fbhook1.out;
        what string state comes back, which work-area cells move). Next in this item meanwhile: DSKI$ / DSKO$, FORMAT.
      🔍 **THE DISK ROM'S BANNER LINE IS MISSING ON A FOREIGN BASIC (Joost 2026-12-03, after booting the VG-8020 + this disk
        ROM: "it doesn't tell that it is running disk basic like reference does").** A reference disk ROM prints its own
        line during BASIC's start, after "Bytes free": `Disk BASIC version 1.0` on the CF-3300 and the NMS 1200
        (evidence/AE_bfiles.out@a5bdd1314's screens). Ours prints `zerobas Disk BASIC` only because zerobas's main CALSLTs the
        private entry $7F7C after its banner (basic/interp.asm); MS-BASIC never calls it. 🧭 **JOOST: "Don't invent a
        way please, measure and comply only."** ➡️ MEASURE (black box, the VG-8020 + NMS 1200 and the CF-3300): WHEN the
        reference's line appears relative to BASIC's banner and which hook cell BASIC enters around it (a breakpoint on
        the RAM hook cells, a VRAM sample per step -- never a reference PC); then do exactly that, with the reference's
        TEXT (`Disk BASIC version 1.0`, replacing zerobas's own `zerobas Disk BASIC` -- D-DOSBASIC's choice yields to
        this ruling).
      📏 **MEASURED: HOW THE REFERENCE PRINTS ITS LINE (2026-12-03, evidence/xbanner.py@75c35e018; the VG-8020 + NMS 1200 --
        evidence/AE_banner_nms_all.out@a5bdd1314, AE_banner_nms_ret12.37.out, AE_banner_nms_ret12.71.out):** a breakpoint on every
        hook CELL logs each entry with A (H.CHPU's A is the character), in a window around the banner. BASIC prints its
        banner one character at a time through $FEE4 / $FEDF then H.CHPU; after "Bytes free" and its line break come
        H.KEYI ($FD9A) and H.TIMI ($FD9F) -- ONE interrupt -- and then `Disk BASIC version 1.0` + CR LF through H.CHPU
        ALONE (the BIOS's CHPUT, not BASIC's output path), and only then BASIC goes on ($FF48 .., H.RUNC $FECB, H.CLEA,
        H.LOPD, H.STKE). The same with RETURN pressed at 12.00, 12.37 and 12.71 s (a shifted interrupt phase): the line
        always follows the FIRST interrupt after BASIC's banner. So the reference disk ROM prints it from the interrupt
        hooks (H.KEYI / H.TIMI -- one interrupt calls both; not separated). NOT YET SEPARATED: what tells it that BASIC's
        banner is done (a work-area cell it watches? the first interrupt after BASIC enables them?) -- measure that
        next (black box: vary the state BASIC is in at the first interrupt), then comply.
        🧭 **TEXT (Joost 2026-12-03): "ZB Disk BASIC 1.0"** -- "it'd make the string smaller" (17 characters; the
        reference's 22, ours today 18). On both BASICs, printed where the reference prints its line.
      📏 **THE BANNER, CONTINUED (2026-12-03, Joost: "Keep measuring", then "There has to be an official way an extension
        cartridge can print its banner"):** on the VG-8020 + NMS 1200, H.KEYI is unclaimed ($C9) and H.TIMI claimed ($F7)
        throughout; the printing interrupt is the one with the SHALLOWEST SP ($DB7D, 26 B below SAVSTK $DB97 -- other
        interrupts $DB69..$DB75); it prints ONCE (not again while `10 GOTO 10` RUNs at statement level); and no work-area
        cell, hook cell or cell of the disk ROM's claim changes between the interrupts. Ruled out by pokes at an earlier
        interrupt: TTYPOS, the cursor (CSRX / CSRY), JIFFY (low byte +20, high byte +1). So the reference's condition is
        stateless and tied to WHERE BASIC was interrupted -- a reference PC, which the clean room forbids. (A dump that
        reached into the NMS 1200's own claimed RAM printed what looks like its RAM-resident code: deleted, unused, and the
        dump mode removed from evidence/xbanner.py@75c35e018.)
        🧭 **JOOST: use H.STKE** -- the published "run once BASIC is up" hook (MSX2 TH: a disk ROM's INIT sets H.STKE; the
        msx.org cartridge guide) -- which on the VG-8020 + NMS 1200 fires right AFTER the reference's line and before
        "Ok": the same screen order. 🔴 **BLOCKED ON A BOOT-ORDER DIVERGENCE (evidence/AE_banner_zbext.out@a5bdd1314):** with OUR
        disk ROM in the VG-8020 the hooks run RUNC (4.96 s), CLEA / LOPD (12.10 s), STKE (22.24 s) BEFORE BASIC's banner
        (and a ~10 s gap after the date RETURN); the reference runs RUNC / CLEA / LOPD / STKE AFTER the banner. An H.STKE
        banner would print before BASIC's own on a foreign BASIC. ➡️ FIRST measure and fix that order (our H.RUNC phase
        2 drives MS-BASIC's start-up differently -- docs/concepts/disk-rom-host.md), THEN the banner from H.STKE, once,
        the hook put back to RETs, text "ZB Disk BASIC 1.0"; zerobas's private $7F7C call from main goes.
      📏 **THE BOOT ORDER, MEASURED (2026-12-03, Joost: "measure the boot order"; evidence/xbanner.py@75c35e018's hook sweep now
        logs SP, FILTAB, both FCBs' first bytes and PPI port C -- a pointer below $8000 or one that wraps is NOT followed):**
        (1) 🟢 **THE 10 s GAP WAS OURS, AND IS FIXED.** After our last claim FCB #0 / #1 held $FF (the RAM's power-on fill)
        as their MODE byte; when H.RUNC returned, MS-BASIC's start-up closed both as open files -- H.GEND ($FEC6, A=2)
        twice, each ~5 s with interrupts off, the cassette motor on and its output toggling ($AA) -- before its banner
        (evidence/AE_bootgap_vg.out). The NMS 1200 leaves both mode bytes 0 at each claim (AE_bootgap_ref.out). Now
        layout_rebuild zeroes FCB #0's at every claim and hrunc_h's last claim FCB #1's -- NOT at INIT's claim, where
        FCB #1 lies on the boot-scan stack ($F08C; writing it hung the boot, the first attempt). After: RETURN at 12.10 s,
        CLEA / LOPD / STKE at once, "Bytes free" at 12.44 s (was 22.57 s), motor off (AE_bootfix_vg.out). Room: iw_fail
        (+ wz_out) to the $607B pad, ff_endmark / ff_notfound to the $4775 pad, FORMAT's `ld de,0` ([`fcbmode_edit.py`](https://github.com/andete/zerobas/blob/6ecf0d302546/scratchpad/fcbmode_edit.py)).
        (2) **H.STKE BEFORE THE BANNER IS MS-BASIC'S OWN ORDER:** a bare VG-8020 (no disk ROM, AE_bootorder_bare.out)
        runs RUNC / CLEA / LOPD / STKE right after the scan, THEN H.INIP and its banner -- ours now matches it. The
        REFERENCE is the odd one: its H.RUNC handler does not return into that sequence (no CLEA / LOPD after the date;
        H.RUNC entered at SP $EEB1, not $F09A); BASIC's banner follows the date, and RUNC / CLEA / LOPD / STKE come after
        it. Where it continues is inside BASIC -- not measurable clean-room. (3) Between BASIC's last "Bytes free" CR and
        the reference's line only H.KEYI / H.TIMI are entered (AE_bootgap_ref.out): no other hook precedes it.
        ➡️ So an H.STKE banner shows on zerobas (main calls H.STKE right after its banner) and NOT on an MS-BASIC host
        (it prints before BASIC's INITXT + banner). 🧭 **JOOST 2026-12-03: "Defer banner till later."**
        ⚠️ Two clean-room slips by the probe, scrubbed and guarded: a stale FILTAB pointer led into the reference disk
        ROM's page 1 ($5FEA, 10 bytes printed) and one wrapped past $FFFF into page 0 (5 bytes); neither used.
      📏 **THE HAND-OVER, MEASURED TO THE CLEAN-ROOM LINE (2026-12-03, Joost: "we're so close"; xbanner.py@75c35e018 modes BUF /
        BUFW / WAW / STKW / STKR -- stack watchpoints log address, time, SP, IFF ONLY, never the value, a PC):**
        (4) H.CHPU is not claimed by the reference (its cell stays $C9). (5) During its H.RUNC work (7.84 s, SP ~$C200,
        IFF 0) it writes `RUN"AUTOEXEC.BAS` to BUF+10 ($F568) -- cut to `RUN` when the file is missing -- and BASIC
        crunches it (H.CRUN HL=$F568) right after the reference's line (AE_banner_buf*.out). With OUR disk ROM on a
        VG-8020 AUTOEXEC.BAS does not run. (6) At 12.1228 s (IFF 0, the end of that work) the reference starts BASIC's
        stack at its top (STKTOP $DB99) and clears the screen itself: RST $18 (OUTDO, documented) with CHR$(12) at SP
        $DB97 (AE_banner_target_ref.out), back at 12.1448 s. At once a SECOND call from the stack top ($DB97, IFF 1):
        BASIC prints its banner and "Bytes free", and at 12.1774 s that word is POPPED (SP -> $DB99, the stack empty: a
        return); a new one is pushed and the line prints at SP $DB7D, IFF 0 (AE_banner_stkw_ref.out,
        AE_banner_stkr_ref.out). So the reference CALLS BASIC's banner as a subroutine (no CLEA / LOPD / STKE first) and
        it returns to the reference. 🧭 JOOST 2026-12-03 RULED that the ONE call target into the HOST's BASIC may be
        recorded (exactly one value, slot-0 page only, never bytes / stepping / a trace / the return address); the first
        aim caught the OUTDO call above ($0018, documented), not the banner call; re-aimed (Joost) at the 12.1448 push:
        **CALBAS ($0159, documented) with IX = $7D31** -- the HOST BASIC's banner + "Bytes free", which returns
        (AE_banner_target2_ref.out; VG-8020, $A8 = $F4: pages 0/1 in slot 0). SAME on a Japanese MSX1 BASIC (Joost:
        "check it on a second machine"): National CF-2000 + NMS 1200, same STKTOP $DB99, same two calls from $DB97,
        CALBAS IX = $7D31 ($A8 = $04; AE_banner_stk_cf2000.out, AE_banner_target_cf2000.out). And on an MSX2 (Joost:
        "check on the nms8250"): the NMS 8250 with its OWN disk ROM (MSX BASIC 2.1, no "Bytes free"): the same STKTOP
        $DB99, the same two calls from $DB97, CALBAS IX = $7D31 ($A8 = $FC), its line right after BASIC's banner
        (AE_banner_sp_nms8250.out, AE_banner_stk_nms8250.out, AE_banner_target_nms8250.out). Joost (2026-12-03):
        unofficially $7D31 is known as the routine that prints the version line -- consistent with what was measured
        (it prints BASIC's banner, + "Bytes free" on MSX1, and returns). THE HAND-BACK (Joost's second ruling, same
        terms, "yes"): after its line the reference's continuation is popped (12.1924 s, the stack empty); it calls ENASLT
        ($0024, documented) and then JUMPS (SP $DB99, IFF 0, $A8 = $F0) to **$4173** in the host's BASIC, which crunches
        and runs BUF+10 (AE_banner_handback_ref.out). The SAME on the CF-2000 + NMS 1200 and the NMS 8250's own disk ROM:
        ENASLT, then JP $4173 at SP $DB99, IFF 0 (AE_banner_handback_cf2000.out, AE_banner_handback_nms8250.out). With it every step of the hand-over is known:
        BUF+10 at H.RUNC; SP := STKTOP; OUTDO CHR$(12); CALBAS $7D31; our line; ENASLT slot 0 to page 1; JP $4173.
        The reverse case -- a reference disk ROM on OUR main ROM, where $7D31 lands mid-code -- is D-MAIN7D31.
        🧭 WHY IT MATTERS (Joost 2026-12-04): the hand-over is the only real way zerobas can show the user that a ZB disk
        ROM is in use on a foreign BASIC -- consistent with (2) / (3) above: an H.STKE line is wiped by BASIC's INITXT, and
        no other hook is entered between "Bytes free" and the reference's line. Ours: BASIC's
        first word ($DB95) is never popped after "Bytes free"; BASIC goes to H.READ at SP $DB93 (AE_banner_stkr_zb.out,
        AE_banner_stkrw_zb.out). Where the reference enters BASIC is a PC -- the clean-room line; not measured.
        ❌ A MISS, corrected: an earlier reading called $DB97 an "extra" word ours never has. It is BASIC's FIRST stack
        word; ours sits 2 B lower (FILTAB $DC61 vs $DC63 -- the same 2 B as 23432 vs 23430 Bytes free), so a watch on
        $DB97 could not see ours. Compare stacks from STKTOP, not by address.
      ✅ **THE HAND-OVER, STEP 1b DONE (2026-12-04; Joost: "let's implement the handover, one step at a time"):** hrunc_tail
        (disk/kernel.asm, in front of the $75A5 pin; [`handover_edit.py`](https://github.com/andete/zerobas/blob/58b6870acace/scratchpad/handover_edit.py), handover_crlf_edit.py,
        ho_cnsdfg_edit.py, ho_txttab_edit.py) does on a foreign BASIC what the references do -- program area, CURLIN,
        CNSDFG, SP := STKTOP, CHR$(12), CALBAS $7D31, CR LF, "zerobas Disk BASIC", then from BUF: ENASLT, JP $4173 with
        `RUN` at BUF+10. On zerobas's main (ZB_HOST = "ZB") it returns as before. Room: step 1a's run plus round 2
        ([`horoom2.patch`](https://github.com/andete/zerobas/blob/58b6870acace/scratchpad/horoom2.patch), 14 B: hrunc_h falls into hrunc_tail, fw_refuse falls into fren_refuse, fre_out = sh_no,
        fren_ioerr through fren_miss, frs_to's tail = frs_inc) plus 1 B from one ZB_HOST compare (zb_host_cmp) for
        hk_format_gate and hrunc_tail. The $75A5 run is now FULL (0 B).
        FOUND ON THE CF-2000 (16 KB): two cells the reference writes that a 64 KB machine hides -- CURLIN := $FFFF (else
        "Syntax error in 0") and the program area: both disk ROMs read the boot sector to $C000 = TXTTAB-1 there; the
        NMS 1200 writes 0, 0, 0 back during its hand-over (AE_1b_cf2000_c000w_*.out, AE_1b_cf2000_txt_*.out), ours
        RAN the boot sector ("Syntax error" before the first Ok). After: line for line as the NMS 1200, SCREEN 1 and the
        key row kept (AE_1b_cf2000type_after.out vs AE_1b_cf2000type_ref2.out); VG-8020 AE_1b_vgtype_after.out; zerobas
        AE_1b_zb_after.out. docs/concepts/disk-rom-host.md item 5.
        ➡️ NEXT: step 2 -- AUTOEXEC.BAS: `RUN"AUTOEXEC.BAS` at BUF+10 when the file is there (room: none left in the
        $75A5 run -- carve first); step 3 -- the line's text, "ZB Disk BASIC 1.0".
      ✅ **THE ACCEPTANCE SUITE (2026-12-04, step 1 of the agreed plan): `make foreignbasic-acceptance`**
        (probes/disk/foreignbasic_acceptance.py, the machines from tools/install-foreign-machines.py: the VG-8020 + our
        disk ROM against the VG-8020 + NMS 1200, whole screens, on fresh copies of disk/test720.dsk). 12 rows SAME,
        4 OPEN -- DSKI$, DSKO$, FORMAT (the menu: ours 4 choices, the NMS 1200's 2), MKI$/CVI -- and an OPEN row that
        starts to agree turns it red: "done" is OPEN empty. Its first run (evidence/AE_fbacc_first.out@a5bdd1314) found:
        🔴 A REGRESSION OF STEP 1b, FIXED: after the hand-over, every disk error (60..71) hung the VG-8020 after its
        text -- no Ok, direct and program mode (evidence/AE_fberr2_bisect.out: our ROM built at each commit since
        e1ad28dd6, only 58b6870ac's hangs). One byte at a time on our own image (AE_fberr2_variants.out): hk_errp's
        E := 0 is what hangs; E kept, it prints "Bad drive name in 10" and Ok. So H.ERRP is now MS-BASIC's convention
        only -- E the code, HL the text -- and zerobas's em_offer presets HL to "Unprintable error" and prints what HL
        holds after the hook (one mechanism; disk 1 B and sub 2 B smaller). Measured after: the suite PASS
        (AE_fbacc_second.out); zerobas DISK all twelve texts, NODISK "Unprintable error" (AE_errtexts_zb2.out);
        " in 10" on both (AE_fberr2_fixed.out).
        🎯 The 2026-12-03 commit's "in direct mode too" held then -- the hand-over came a day later. The step-1b
        commit's own readings typed no error: no row that could reach it -- the gap this suite closes.
      📏 **STEP 2, THE ONE MEASURING RUN (2026-12-04; Joost: "do step 2"; [`xstep2.py`](https://github.com/andete/zerobas/blob/0ff4c84aece7/scratchpad/xstep2.py), AE_step2_basic.out,
        AE_step2_basic2.out, AE_step2_format.out; xbiosfmt.py@75c35e018, AE_biosfmt_*.out):** the VG-8020 + NMS 1200, the CF-3300
        and zerobas DISK, screens and work-area cells.
        DSKI$ / DSKO$ (slice B's contract): `DSKI$(d,s)` reads the sector into the buffer at (&HF351) and returns an
        EMPTY string (LEN 0) on all three; (&HF351) = EB97 / EB95 / EB95. `DSKO$ d,s` writes that buffer (a pattern
        written at 700 reads back on all three). Errors alike on all three: `DSKI$(0)` / `DSKO$ 0` / `DSKO$ 0,700,1`
        "Syntax error", `DSKO$` "Missing operand", a string drive "Type mismatch", drive 2 the "Insert diskette for drive
        B:" swap prompt, sector -1 silent. Ours under the VG-8020: DSKI$ "Syntax error", DSKO$ HANGS (no Ok -- the suite's
        dsko row; evidence/AE_fbacc_open3.out@a5bdd1314). Two zerobas-wide findings filed: D-DSKISECT (sector 1440), D-SECBUF.
        FORMAT (slice C): the NMS 1200's menu has 2 choices ("Single / Double sided, 80 tracks"; DSKF 354 / 713), the
        CF-3300's 4 (DSKF 351 / 354 for 1 / 2) -- the menu is the DISK INTERFACE's, and ours is the CF-3300's under any
        BASIC. 🧭 RECOMMENDATION for slice C (not yet ruled): under a foreign BASIC our CALL FORMAT answers as under
        zerobas (the CF-3300's dialogue), so the suite's format row compares against the CF-3300's text, not the NMS
        1200's. The dialogue's wrong-key handling differs from both references: D-FMTKEYS. BIOS $0147 without BASIC:
        D-BIOSFORMAT's measured note (the same dialogue, track buffer $8000-$98FF, returns Cy 0).
        AUTOEXEC.BAS (slice A): with `10 PRINT "AUTO";FRE(0)` on the disk the NMS 1200 prints "AUTO 23413" under its
        "Disk BASIC version 1.0" line, then Ok; zerobas DISK "AUTO 23411"; ours under the VG-8020 nothing (open).
        Predicted and scored: DSKI$ "" with the sector at (&HF351) -- hit; sector 1440 "Disk I/O error" on the reference
        -- MISS (silent); drive 2 "Bad drive name" -- MISS (the swap prompt); `DSKI$(0)` Syntax error -- hit; -1 "Illegal
        function call" -- MISS (silent); string "Type mismatch" -- hit; FORMAT "Strike a key" then DSKF ~713 -- hit;
        BIOS $0147 from MSX-DOS: the same dialogue, Cy 0 -- hit; ours refuses -- hit. Apparatus: the CF-3300 boots SCREEN 1
        (rows now reset with `SCREEN 0:WIDTH 40`), a swap prompt eats the next line's first key (error rows now one
        line per boot), FORMAT's own key reads need the echo guard off.

## From TODO.md (moved verbatim on 2026-12-05)

<!-- TODO.md@12f23e9d:2522-2527 -->
† `zerobas-BASIC` reaches the disk through zerobas-disk's **private** `bdos_entry`
(published at SYSTEM vector `$F37D`), **not** the standard `$4010` DSKIO sector
interface — so a *foreign* disk ROM does not work under it, and zerobas-disk is not
reachable by real BASIC/DOS. Phase 1.5 (below) closes this by driving standard
DSKIO loader-side and installing the standard `HPHYD` hook provider-side.
