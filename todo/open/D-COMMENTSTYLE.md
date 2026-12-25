- [ ] **D-COMMENTSTYLE — Source comments say what the code does and why, in plain prose; no history**
      🎚️ OTHER — presentation of the documentation deliverable (an outside view: "the comments read like a lab
      notebook").
      ⏫ D-TIGHTEN rank 2 (Joost 2026-12-05: token efficiency first): besides the gradual rule, clean the biggest
        files first -- disk/kernel.asm (10,197 lines, 4,012 of them comment-only on 2026-12-05).
      🧭 **JOOST 2026-12-08: "go"** -- the kernel test is accepted; the comment pass runs on, biggest files first (basic/sysvars.inc next).
      🔁 **STANDING** — 🧭 JOOST 2026-12-08: "do the remainder gradually as we touch them"; D-FOREIGNBASIC is the focus, to land by 2026-12-13.
        Not picked by the loop: a file is cleaned when a task opens it.
      The RULE applies from now on to every comment written; the existing-code cleanup is GRADUAL
      (a file touched for another reason is brought in line); a whole-tree sweep only when Joost asks for one.
      🧭 **JOOST 2026-12-05:** "2 yes" to the rule: source comments state what the code does and why, in plain prose --
      no slice IDs, no dates, no emoji, no shouting capitals; the history of HOW a piece came to be lives in the item
      files, `todo/history/` and git. The timing question (gradual vs. sweep) went unanswered: gradual is the default.
      🧭 **JOOST 2026-12-05 (timing answered):** "low prio and should be picked up as we go" -- GRADUAL, confirmed; no
        sweep.
      🧭 **JOOST 2026-12-05 (after the cload.asm pilot):** "it looks okay", but still high in prose -- e.g. explaining how
        the VG-8020 does it and then saying zerobas does the same. Rule: say what the code does; the reference is a few
        words of evidence (`as the VG-8020 (probe.out)`), not a narrative; one fact is stated once.
      🧭 **JOOST 2026-12-05 (same pass):** a comment describes code in ITS OWN file. A block narrating another
        file's internals (cload.asm's do_tape_prog block, describing overflow/tapeprog.asm) goes; at most one contract line
        stays at the routine it concerns ("reached from overflow/tapeprog.asm through p1cb").
      🧭 **JOOST 2026-12-05 (same pass):** placement and size prose goes too -- why code sits in this page,
        byte costs, pins and pads. Keep only an invariant that breaks if the code moves or changes
        (e.g. "a `call` would push onto the block being relocated", "FCH_MODES must not straddle a page").
      ➡️ IF A SWEEP IS ORDERED: per directory, Sonnet drafts and this model reviews; every built ROM byte-identical
        before / after (the D-NOLINECITE method); a byte budget's reasoning stays (WHY a shared tail exists), its
        slice narrative goes.
      📝 basic/sysvars.inc (2026-12-08): 6,199 -> 3,512 lines, comment-only 4,886 -> 2,198; every ROM byte-identical,
        the RAM map identical. Six Sonnet drafters by range, reviewed here. This file has more comment text that tools
        read: `NOT-A-CELL`, `DISK-ONLY` and `BOOT-ONLY` at the head of a cell's own comment (tools/ram_map.py, exact
        case), widths on an equ line or its continuation lines (ram_map's selftest A10 needs HORNER_PTR's width on the
        continuation line), and `FREE-RAM $A..$B` claims (tools/check_ram_claims.py). docs/ram-map.md quotes the
        comments, so it is regenerated (`make ram-map-doc`). Still to do here: the `; --- ... ---` section headers
        kept their IDs and dates (the drafters were told to keep them verbatim).
      📝 sub/graphics.asm (2026-12-08): 4,532 -> 3,942 lines, comment-only 1,647 -> 1,059; every ROM byte-identical.
        Four Sonnet drafters by range, reviewed here; three stale claims rewritten to match the code (DRAW now
        reaches gfx_clamp_coords, the sprite bytes come through GFX_SDESC, a CIRCLE register range). Next by size:
        basic/program.asm, overflow/strheap.asm, basic/expr.asm.
      📝 basic/program.asm (2026-12-08): 3,661 -> 2,835 lines, comment-only 2,009 -> 1,189; every ROM byte-identical,
        `make unit-test` green. The `; main's NAME` alias note is read only in the resident-ABI file
        (tools/check_dead_code.py), so "main's" in prose elsewhere is ordinary text. Next: overflow/strheap.asm, basic/expr.asm.
      📝 overflow/strheap.asm (2026-12-08): 3,055 -> 2,714 lines, comment-only 1,018 -> 679; every ROM byte-identical,
        `make unit-test` green. Four stale headers now match the code (she_slice moves the kept bytes to the body's
        high end; heap_alloc saves IY; the outer DEF FN frames are walked; INSTR with an empty b$). Next: basic/expr.asm.
      📝 basic/expr.asm (2026-12-08): 2,938 -> 2,165 lines, comment-only 1,600 -> 830; every ROM byte-identical,
        `make unit-test` and the citation audit green. Three comments now match the code (the string/numeric
        target in the array path never allocates; arga_dig_iszero; ixsp advances before skipping). Next by size:
        basic/files.asm, basic/str-engine.asm, basic/float-arith.asm.
      📝 basic/files.asm (2026-12-08): 2,543 -> 1,773 lines, comment-only 1,445 -> 682; every ROM byte-identical,
        `make unit-test` and the citation audit green. ascii_read_lines no longer claims a cold-start default for
        ARL_GETBYTE (each caller sets it); a three-line orphan fragment in inp_str is gone. Next by size:
        basic/str-engine.asm, basic/float-arith.asm.
      📝 basic/str-engine.asm (2026-12-08): 2,534 -> 1,902 lines, comment-only 1,453 -> 827; every ROM
        byte-identical, `make unit-test` and the citation audit green. Five contracts now match the code
        (str_slice_done takes D = start; str_arg_open returns CF clear on a malformed call; evv_refuse defers the
        syntax case and raises overflow at once; str_temp_slice's clobbers; the cut-off gb_illegal comment).
        Next by size: basic/float-arith.asm.
      📝 basic/float-arith.asm (2026-12-08): 2,454 -> 2,127 lines, comment-only 950 -> 628; every ROM
        byte-identical, the nine z80flow directives verbatim, `make unit-test` and the citation audit green. The
        combine_pow header now says what the code does: the tenant gets n in DE and j in L, not MATH_N/MATH_J. Next by
        size: basic/interp.asm (2,279).
      📝 basic/interp.asm (2026-12-08): 2,279 -> 1,519 lines, comment-only 1,584 -> 827; every ROM
        byte-identical, the z80flow directive verbatim, `make unit-test` and the citation audit green. Next by size:
        disk/fat.asm (1,958), sub/playparse.asm (1,719).
      📝 disk/fat.asm (2026-12-08): 1,958 -> 1,665 lines, comment-only 763 -> 475; every ROM byte-identical,
        `make unit-test`, ram-map-check and the citation audit green. bdos_create_body's contract moved from an
        orphan block here to the routine in disk/driver.asm. A drafter that turns a plain comment into a
        `; --- name ---` header brings it under audit check 3: keep the original form unless a citation goes with it.
        Next by size: sub/playparse.asm (1,719).
      📝 sub/playparse.asm (2026-12-08): 1,719 -> 1,631 lines, comment-only 304 -> 217 (mostly code and short
        trailing comments); every ROM byte-identical, the z80flow directives verbatim, `make unit-test` and the
        citation audit green. pt_numeq no longer calls an array element an error (pqe_elem takes it). Next by
        size: sub/arrays.asm (1,545), basic/graphics.asm (1,456).
      📝 sub/arrays.asm (2026-12-08): 1,545 -> 1,258 lines, comment-only 732 -> 448; every ROM byte-identical,
        `make unit-test` and the citation audit green. The descriptor header now gives a string element's size as
        the code has it (3 B, [len][ptr]), not the old inline 1+STRMAX.
      📝 basic/graphics.asm (2026-12-08): 1,456 -> 1,043 lines, comment-only 835 -> 424; every ROM
        byte-identical, `make unit-test` and the citation audit green. ex_sprite's header now says SPRITE ON/OFF/STOP
        arms the trap in the TRAPS_T4 build and is a no-op only without it.
      📝 basic/arrays.asm (2026-12-08): 1,152 -> 798 lines, comment-only 856 -> 504; every ROM byte-identical,
        `make unit-test` and the citation audit green. vars_reset's caller list now includes new_prog_quiet.
      📝 basic/vars.asm (2026-12-08): 1,346 -> 931 lines, comment-only 848 -> 437; every ROM byte-identical,
        `make unit-test` and the citation audit green. Three comments now match the code: a DEFSTR letter yields 3
        (DEFTBL_STR), var_store_fac's full pool raises out of memory, and clear_vars's header lists what it resets
        and sits on clear_vars, not rnd_reset. Next by comment-only lines: overflow/overflow.asm, basic/main.asm, tape/tape.asm@b9fe47e1a.
      📝 overflow/overflow.asm (2026-12-08): 1,072 -> 653 lines, comment-only 785 -> 371; every ROM byte-identical,
        `make unit-test`, the citation audit and tools/check_ovf_walls.py green.
      📝 basic/main.asm (2026-12-08): 955 -> 613 lines, comment-only 631 -> 302; every ROM byte-identical,
        `make unit-test` and the citation audit green. Seven orphan headers went (bios_cls, bios_gicini, scan_k and
        others: no such label exists any more). Residual: tools/gen_cbios_abi.py still writes "basic/main.asm
        bios_cls / bios_gicini" into basic/cbios-abi.inc; those routines are gone.
      📝 tape/tape.asm@b9fe47e1a (2026-12-08): 1,199 -> 1,058 lines, comment-only 581 -> 441; every ROM byte-identical,
        `make unit-test` and the citation audit green. The first drafts dropped the provenance sentences (TH
        figures, the uPD7001 datasheet, "no reference ROM was read", the black-box sources); they went back in, and
        the brief now says: keep every statement of where a fact came from, in short form.
      📝 Evidence pointers restored (2026-12-08): the day's drafters had also dropped ~250 links to the specs and
        black-box characterisations across 17 files. A restore pass compared each file with its pre-pass version and
        put every evidence pointer back on the comment of the code it justifies (todo, review, rebalance and
        placement docs stay out); every cited path checked to exist, every ROM byte-identical. Thirteen long-file
        maxima rise by the restored lines (2-43 each). Rule for every later pass: count the doc pointers before
        and after (the pass's brief carried the provenance rule).
      📝 basic/missing.asm 854 -> 580, overflow/lineedit.asm 1,244 -> 1,079, basic/field.asm 842 -> 554, disk/init.asm
        777 -> 579 (2026-12-08); every ROM byte-identical, unit tests, citation audit, ram-map-check green; doc
        pointers counted before/after and the dropped evidence ones put back. loc_next's header had the carry
        backwards (CF=1 is the omitted argument). Next by comment-only lines: disk/equates.inc, disk/driver.asm,
        basic/kwtable.inc, basic/fat-prim-body.inc, disk/runtime.asm.
      📝 disk/driver.asm 1,078 -> 843, basic/fat-prim-body.inc 1,128 -> 924, disk/runtime.asm 1,070 -> 909
        (2026-12-08); all three off the long-file list; every ROM byte-identical, guards green. Several comments
        still named disk/kernel.asm for bodies that now live in kernel-date, kernel-console, kernel-dskfmt,
        kernel-basent and pageenv; corrected. A dropped §5.2 clause left the cpmver header without its citation
        and the audit refused it; put back. Next: disk/equates.inc and basic/kwtable.inc (tools read both).
      📝 disk/equates.inc 753 -> 649, basic/kwtable.inc 677 -> 418 (2026-12-08); every ROM byte-identical, the
        tools/ram_map.py readout identical but for line numbers, kwidx-check, hook-equate check and audit green;
        docs/ram-map.md regenerated (comment text only). The drafter renamed disk-tree headers, which the audit
        keys by exact text; restored. Residual: disk/fat.asm still says the engine loads its base from
        (DBUF_PTR)/(MBUF_PTR), names that no longer exist (FAT_DBUF / FAT_MBUF are equates now).
      📝 basic/strvar.asm 670 -> 499, basic/tokenise.inc 840 -> 704, basic/print.asm 803 -> 665,
        overflow/tkfloat.asm 863 -> 746 (2026-12-08); every ROM byte-identical, guards green; the dropped evidence
        pointers put back (print 4, tokenise 5). Corrected on the way: pchar's disk arm goes through H_CHOUT,
        print_comma_zone clobbers C too, and tkf_calc_and_round's header now matches its range check
        (dec_exp -64 gives lead 0; below -64 or above 63 overflows). Next by comment-only lines:
        basic/cload.asm, basic/deffn.asm, overflow/fp_sqrt.asm, basic/input.asm, basic/traps.asm.
      📝 basic/cload.asm 579 -> 537, basic/deffn.asm 548 -> 433, overflow/fp_sqrt.asm 673 -> 516, basic/input.asm
        668 -> 545, basic/traps.asm 682 -> 571 (2026-12-08); every ROM byte-identical, guards and deadcode green;
        dropped evidence pointers put back (deffn 2, cload 1). cload got a light pass only; a second one
        can wait. Next by comment-only lines: basic/fat.asm, sub/deffn.asm, disk/kernel-errtext.asm,
        overflow/fp_exp.asm, disk/kernel-basent.asm.
      📝 basic/fat.asm 411 -> 162, sub/deffn.asm 703 -> 649, disk/kernel-errtext.asm 938 -> 900, overflow/fp_exp.asm
        453 -> 329, disk/kernel-basent.asm 685 -> 662 (2026-12-08); every ROM byte-identical, guards and deadcode
        green; disk-tree headers unchanged. basic/fat.asm lost its history of the deleted shim layer; its
        header now names disk/kernel-hooks.asm as the file that includes the FAT bodies. Evidence put back:
        fp_exp's EXP(145.062)/EXP(145.063) threshold, fat.asm's "as both references".
      📝 overflow/equates.inc 273 -> 207, disk/kernel-dirsearch.asm 707 -> 663, overflow/loadsave.asm 815 -> 769,
        basic/ovfcall.asm 356 -> 266, basic/islands.asm 589 -> 489 (2026-12-08); every ROM byte-identical,
        guards green, the RAM-map readout unchanged, docs/ram-map.md regenerated (one comment). Corrected: OVF_PING's
        comment placed it at $F105, the equate is $FD0C in SLTWRK; DTA[15] is zeroed, not computed. A drafter
        doubled a `z80flow:` directive, which codecmp3 cannot see (it compares code): every pass now also
        diffs the directive lines.
      📝 overflow/fp_pow.asm 322 -> 186, basic/clear.asm 317 -> 183, disk/kernel-rdblk.asm 626 -> 614, basic/list.asm
        330 -> 245, basic/repl.asm 333 -> 287 (2026-12-08); every ROM byte-identical, guards green. Pointers
        put back: clear.asm's four spec-basic-* docs, list.asm's detok spec. kernel-rdblk named pu_deref_body
        at $28C1 (it is $2C7E now); the address is gone, since a build address in prose rots.
      📝 basic/printusing.asm 456 -> 376, basic/usr.asm 402 -> 326, disk/kernel-console.asm 682 -> 648,
        overflow/scrstmt.asm 446 -> 415, basic/save.asm 274 -> 215 (2026-12-08); every ROM byte-identical, guards green.
        The scrstmt drafter dropped 14 "on both references" / "measured" phrases and was sent back to restore
        them; save.asm's $D3 measurement and printusing's spec pointer put back by hand.
      📝 sub/circleparse.asm 489 -> 438, overflow/fp_rnd.asm 423 -> 335, sub/filestmt.asm 676 -> 637,
        disk/kernel-chanout.asm 687 -> 657, disk/kernel-filecmd.asm 633 -> 606 (2026-12-08); every ROM
        byte-identical, guards green. kernel-chanout and kernel-dirsearch still described a per-operation
        allocation-hint reset; there is no hint cell (allocation starts from the caller's last cluster), so
        the clause is gone from both. A drafter invented citation words under three kernel-filecmd headers
        whose header lines already carried them; removed, and the lfiles / lptverb pointers put back.
      📝 overflow/punum.asm 711 -> 670, disk/kernel-dskfmt.asm 763 -> 756, basic/catalias.asm 345 -> 287,
        disk/kernel-date.asm 691 -> 664, overflow/bload.asm 269 -> 208 (2026-12-08); every ROM byte-identical, guards
        green. Evidence put back by hand in four files (the 380-vs-5 seek count, `d.lead`'s known divergence,
        several "measured"). kernel-date's SDATE note says outright that the $5552 PC was measured on our own
        ROM: without "on ours" it read as a reference PC, which the clean-room rule forbids recording.
        tools/entry_table.py reads a `BDOS $NN` mention beside each pinned entry; the pass had shortened
        three to "GTIME ($2C) entry" and docs/tier-status.md lost GTIME's row; the mentions are back.
      📝 basic/float.asm 345 -> 276, overflow/fp_atan.asm 289 -> 228, basic/biosfnk.asm 325 -> 308, overflow/errmsg.asm
        278 -> 212, disk/kernel-wrblk.asm 698 -> 683 (2026-12-08); every ROM byte-identical, guards green, no
        generated doc moved. Put back: the measured 8.8x WRBLK ratio, the 2.2x-vs-1.8x PRINT timing, the BEEP
        acceptance pointer, errmsg's header (the drafter dropped it whole) and three of its evidence words.
        Corrected: errmsg's fallback list named 6, 9, 10, 14 and 16, which have table rows; biosfnk pointed at
        an item that is closed. The disk/fat.asm DBUF_PTR residual is fixed: getdpb's paragraph now says the
        boot sector is in FAT_MBUF, which dpb_fill reads; disk/disk.asm's buffer asserts lost their history.
      📝 overflow/pgmedit.asm 187 -> 155, basic/pu-render.inc 530 -> 486, overflow/readline.asm 437 -> 416,
        basic/play.asm 223 -> 172, overflow/fp_sin.asm 345 -> 320 (2026-12-08); every ROM byte-identical, guards
        green, no generated doc moved. Put back: PLAY's measured jiffy block points behind "not a bare halt".
        Corrected: rl_scrolled's comment said rl_botfix writes 1 to [bottom-1]; it writes $AF.
      📝 overflow/fp_log.asm 274 -> 242, disk/pageenv.asm 321 -> 292, disk/kernel-chanrand.asm 497 -> 488,
        basic/bload-body.inc 232 -> 200, basic/casmatch-body.inc 334 -> 299 (2026-12-08); every ROM
        byte-identical, guards green, no generated doc moved. Put back: casmatch's four "the reference"
        words, bload's CF-3300 wildcard measurement, pageenv's "measured", fp_log's leaf-call note and its
        own "clean-room" wording (the drafter had replaced it with an attestation sentence it made up).
      📝 overflow/printusing.asm 315 -> 301, basic/detok.inc 718 -> 707, sub/keystr.asm 308 -> 286,
        basic/vdpio.asm 163 -> 118, sub/fatprim.asm 155 -> 81 (2026-12-08); every ROM byte-identical, guards
        green, docs/ram-map.md regenerated (FNKSTR's note, comment text only). Put back: printusing's and
        detok's page-0 closure notes, fatprim's "a pointer into the reference's work area" at FCB +1..+8.
        Four comments linked to the assistant's private notes with `[[slug]]` (vdpio, pdfcb-body,
        sv-bsvcas, sv-savdisk); replaced with the fact or dropped. `git grep '\[\[[a-z0-9-]*\]\]'` over
        *.asm / *.inc is now empty.
      📝 overflow/frelive.asm 683 -> 677, overflow/save.asm 161 -> 130, basic/bload.asm 161 -> 134, overflow/deftype.asm
        196 -> 141, overflow/lineno.asm 160 -> 106 (2026-12-08); every ROM byte-identical, guards green, no
        generated doc moved. Put back: frelive's note on why fl_sbtyp-fl_sbtok-1 is written as label
        arithmetic (make deadcode sees the table's reader). The briefs' evidence count held this time: each
        drafter named the one or two evidence words it dropped, and each was development history.
      📝 basic/fcbname-body.inc 218 -> 193, basic/format.asm 144 -> 112, overflow/errtrap.asm 120 -> 95,
        probes/disk/bdosx3.asm 369 -> 358, basic/readdata-body.inc 215 -> 196 (2026-12-08); every ROM
        byte-identical, guards green. Put back: format's two "spec §4" pointers, errtrap's measured VG-8020
        output (`E 6 | A | B`) and its "says Ok". overflow/math-coeffs.inc is out of the pass: it is generated by
        tools/gen_math_coeffs.py, so its comments change there.
      📝 basic/sound.asm 102 -> 84, overflow/detok.asm 182 -> 168, probes/disk/bdosx.asm 198 -> 175,
        probes/disk/bdosx2.asm 204 -> 190, sub/lrsetst.asm 128 -> 90 (2026-12-08); every ROM byte-identical,
        guards green. Corrected: overflow/detok.asm said DETOKBUF is 512 B at $BE00 with DB_CUR at $F108 and
        needs no bound check; the buffer is a 94-byte window (DB_WINSZ) and DB_CUR is $F5F4. sound.asm
        dropped a `[memory: ...]` pointer to private notes. Residual for the docs pass: 12 files under docs/
        still carry 60 `[memory: ...]` pointers (`git grep -c "\[memory:" -- docs`).
      📝 basic/soundstmt.asm 112 -> 86, probes/disk/bdosx8.asm 168 -> 154, basic/fatiow-body.inc 145 -> 108,
        basic/sprtrap-body.inc 85 -> 67, basic/sv-bsvdisk.inc 131 -> 111 (2026-12-08); every ROM
        byte-identical, guards green. Corrected: fatiow-body's header said main reaches fat_io_close through
        a stub served by overflow/save.asm's t_fat_io_close; neither exists (the body is disk.rom's, through
        disk/kernel-hooks.asm). bdosx8 wrote 12 records and fills 14 regs slots, not 10 and 12. Put back:
        the CF-3300's "no claimed cell per byte" BSAVE observation.
      📝 probes/bios/spec/xdsk3.asm 447 -> 444, probes/bios/spec/xpcmply.asm 656 -> 653, sub/beep.asm 120 -> 89,
        basic/playsvc.asm 79 -> 77, probes/disk/bdosx6.asm 193 -> 181 (2026-12-08); every ROM byte-identical,
        guards green, the probes' `@` directives unchanged. Put back: playsvc's trace tool and its
        zerobas-against-the-VG-8020 comparison, xpcmply's pointers to its tracked siblings xpcmcmp.asm and
        xpcmstop.asm, bdosx6's BDOSX3 records 18-20 cross-check. Corrected: xdsk3 claimed cases 20-37;
        case 37 is gone, the list ends at 36.
      📝 The kernel pass (2026-12-07, six Sonnet agents in parallel, one or two files each, reviewed here) found two
        kinds of comment text that tools read and a pass must keep: a cell's width on its `equ` line (`(1 B)`,
        read by `make ram-map-check`) and a citation word under each `; --- name ---` header (tools/audit_citations.py
        check 3). Agents must also write their scratch files outside the repo and one directory per agent.
      📝 The drafting brief told agents that a probe or run-output name could go if the fact stayed. That was
        wrong: a tracked file name is the evidence (`as the VG-8020 (probe.out)`). 772 tracked names dropped by
        earlier batches are back as `; Evidence:` lines above the code they backed, in 94 files, code-identical.
        19 of them now sit in the file the code moved to in the kernel split. This commit also carries the
        xdsk4, screen, xlin6, trapstmt and casmatch pass with their names kept.
        The 15 long files whose ratchet this item had lowered over the wrongly shortened text get their max
        set to the restored length; each is still far under its max before the pass.
      📝 Probe headers: a round number is a citation key when a doc page names it (CHPUT.md's [X5 ...] is
        "round 5, XCHPUT5"; SCANR.md and SCANL.md say "from round 7"), so the round and its case ranges stay
        and only the date goes. Rounds no page cites (xgfx2, xvdpreg, xsnd1) go.
      📝 A pass label a doc cites is a citation key too: xva2 keeps "goldfish pass 1" (NWRVRM.md names cases 25-35
        by it) and "(NR-03)" (NRDVRM.md). sub/tapeprog said "below TXTMAX" where the code checks TXTCEIL; fixed.
      📝 Drafters on probe headers drop small facts inside long sentences (xrdslt lost "a second slot-register
        value everywhere", "the record's secondary byte shows it", the slot-ID OR rule) and turn statements into
        questions (bdosxl): diff every header, not just the counts.
      📝 Yield has fallen: the last 20 files (probe headers and case tables) lost 1-3 comment lines each, nearly all
        a date, an item ID or "BY HAND". The remaining ~330 are mostly the same kind. Next: list the dates and item
        IDs left in comments with one grep and fix them by hand per file, keeping drafters for files with real prose.
      📝 Date / item-ID sweep: 559 comment lines in the 309 files no pass had reached lose their dates and item IDs
        (five drafters on copies, every diff read here). Left on purpose: SDATE inputs and outputs (data), `; --- `
        header lines a tool reads, and round or pass labels docs cite ("tr6", "goldfish pass 1"). These files still
        carry history prose; a full pass over them is still owed, file by file, where the prose is long.
      📝 fat-delete-body said fdl_marked "ends in a `jp`"; it ends in `jr fdu_flush`, and a drafter's rewrite had
        the fall-through backwards. Now: it ends in an unconditional `jr`, so nothing falls into fat_free_chain.
        overflow/basic-resident-abi.inc and disk/basic-resident-abi.inc are generated: out of the pass.
      ✅ Stale design text, cassette ASCII load: the comments described a double buffer (CAL_BUF / CAL_BUF2,
        CAL_CURHI, CAL_XORHI) that no code defines; the loader serves the channel's one buffer (CAS_BUFP), as the
        VG-8020 (evidence/casbuf_probe.out), refilled on the draining byte. basic/cload.asm, basic/sysvars.inc,
        basic/casmatch-body.inc, overflow/bload.asm, overflow/casmatch.asm and overflow/equates.inc now say so, and
        CAL_NEEDFILL's comment lists its real states (0, 2, 3+, bit 7). docs/ keeps the design history.
      ✅ ROM sources: every basic/, sub/, disk/ and tape/ .asm/.inc file has had its full pass (generated files
        excepted). The last 27 files turned up comments that named code no longer there: fcb_upcase (gone, the
        name keeps its typed case), initext's overflow ROM layout, sv-tsb's failure label (sv_tape_err),
        fatfits' callee (fat_count_upto), tokpay-body's copies (one, in overflow/casmatch.asm). Each now says
        what the code does.
      ✅ docs/: the 62 `[memory: ...]` pointers in 12 pages are gone; they named private notes a reader cannot open.
        Left: the date/ID-swept probe files' history prose (see above), file by file where it is long.
      ✅ Tool-read comment text two passes had broken, found by `tools/check_selftests.py` (no gate runs it):
        overflow/overflow.asm's jp-table rows lost their `(OVF_IDX_X)` tags, which tools/pick_gates.py reads to map a
        tenant to its statement (36 rows back), and overflow/equates.inc's page-1 header was reworded to the string
        probes/lib/ovf_entry.py cuts the page-0 block at (original wording back). Every pass now runs the
        selftests with its guards.
      ✅ Source files (tools/, probes/, tests/, Makefile): 398 `[[slug]]` links to private notes are gone -- a link
        tacked onto a finished statement dropped, one that was part of a sentence turned into words. No code
        changed (an AST compare); five probe message strings lost a trailing pointer.
      📝 tools/, largest six (tier_table, ram_map, run_gates, kwforms, gen_resident_abi, check_dead_code): comment and
        docstring text cut by about a third; code and every non-docstring string unchanged (an AST compare,
        /tmp checker pycmp.py), selftests and generated docs unchanged. Three stale comments now match the code
        (tier_table's T2/T4/T6 sources; check_dead_code's bare § now name docs/spec-deadcode-gate.md; ram_map no
        longer names the retired CAL_BUF cells).
        Residual (code, not comment): tools/ram_map.py prints "the cassette buffers sit inside both of main's disk
        buffers" into docs/ram-map.md; the cassette load uses the channel's own buffer (CAS_BUFP). Check whether
        any cassette cell still overlaps a disk buffer before rewording the generated sentence.
      📝 tools/, 30 more (five batches of six, by emoji/ID count) and probes/lib omsx_repl, probe_refcache,
        latch_check, knife_guard, probe_signal plus tests/msxtest.py: same method and checks. Stale claims now
        match the code: check_perf_pins (PAINT's 2x is the figure when the pin was set), build_mainrom (the tape
        cap is ISLAND4_LO; island 4 itself is gone), check_ovf_walls (the overflow ROM's own __MEAS_OVF_P0/P1_END),
        latch_check (rows A-C deliver at CHSNS; row D is the positive control), omsx_repl (batching is safe;
        _isolation_ok no longer says otherwise). The tools left carry under 11 emoji/ID lines each.
      📝 tests/ (ten files), probes/lib probe_awake and omsx_preflight, and 18 probes (the largest by
        date/ID/emoji count): same method and checks. Stale claims now match the code: test_statements (FRE(0)'s
        tenant does not run there; SUBSLOT2 is unused), test_fpdiv_fast (the two exits return the same values),
        basic_probe_graphics (ARY_CUR and GFX_OP are separate cells), basic_probe_sysvarsweep (the honoured rows),
        kwsweep_rows_6 (the console form is str_inputd), basic_probe_arrays and basic/arrays.asm, missing.asm,
        cload.asm (every error string is now capitalised; FPERR 3 and 8 print the one "Illegal function call").
        Then clearpool, disk_bdos_acceptance, error_trap, kwsweep_rows_5, lptverb and kwtime (clearpool no longer
        says the array-element store swallows a full pool; error_trap's message-case notes match the ROM).
      ⏸️ 2026-12-08: the sweep's big files are done -- every .asm/.inc outside probes has had a pass, and the
        biggest tools, tests and probes. The rest (about 350 Python files, 1,500 ID/date/emoji comment lines, ~4
        each) shrinks 10-20% a file: that tail goes back to the gradual rule (a file touched for another reason is
        brought in line). Count with a grep for `D-[A-Z0-9]{3,}`, dates and emoji in `#` lines.
