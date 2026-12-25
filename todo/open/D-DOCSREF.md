- [ ] **D-DOCSREF — Split docs into reference (current behaviour) and history; reference pages stay terse**
      🎚️ OTHER — efficiency: D-TIGHTEN rank 3.
      🔁 **STANDING** — 🧭 JOOST 2026-12-08: "do the remainder gradually as we touch them"; D-FOREIGNBASIC is the focus, to land by 2026-12-13.
        Not picked by the loop: a spec is split or archived when its feature is worked on. Filed on Joost's go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 861 committed docs/*.md, about 235,000 lines; 351 spec pages. Many
      specs describe finished work and carry the same slice-by-slice history the comments had.
      Plan: mark each page reference or history; a reference page says what the code does now, terse, each fact
      once, evidence cited in a few words; a history page moves to an archive nothing reads by default. Start
      with the pages most often cited by source comments and items.
      Slice 1 (2026-12-08): docs/archive/ is the archive, with a README saying what it holds. First pages: the
      three lean-retire specs (S1-S3, landed 2026-07-29), cited 186 times from code and docs; every citation
      repointed, the relative links inside them fixed, the broken-link count of every touched page unchanged,
      the ROMs byte-identical. The current fact they carried for the unit tests -- `rom_base` has no default --
      is now in tests/README.md, whose first example had omitted it (it would raise a TypeError). Next, by
      citation count: docs/spec-basic-mathpack-slice2.md, docs/spec-diskcode-eviction.md (disk/docs),
      docs/archive/spec-basic-nodisk.md. Found on the way: about 3,300 relative links in docs/TODO-done.md are written
      from the repository root and resolve from nowhere.
      ⏸️ 2026-12-08: the next three are not history pages. Code cites them by section (mathpack-slice2 §11-§15,
      diskcode-eviction §6.2-§6.6, nodisk §5 / §9 / §13), and those sections hold the current contracts. So each
      one is a split: a new terse reference page plus the archived history. That is the prose tightening Joost is
      judging in the kernel.asm comment-pass test (D-TIGHTEN rank 2), so these wait for his verdict. A page that is
      pure history (no section cited for a current fact) can still move as slice 1 did.
      🧭 JOOST 2026-12-08: "go" on the comment-pass test, so the splits go ahead in the same style.
      📝 Slice 2 (2026-12-08): docs/spec-basic-mathpack-slice2.md (1,506 lines) is split. docs/mathpack.md (324
        lines) states the current design of ATN, EXP, LOG, `^`, SIN/COS/TAN and RND, each fact checked against the
        code; the old page is in docs/archive/. Code citing a current contract points at the new page; history
        citations (sign-offs, outcomes, the RND constants' recovery) and the sub/fp_*.asm headers, whose bare §
        numbers are the old page's, point at the archive. Thirteen places where the old page and the code had parted
        were settled by the code (the reduction, the table-driven stubs, the `^` climber, RND_SEED at RNDX+1, the
        MW_HOST save ...); fp_rnd.asm's RND_SEED note now matches. Broken-link counts unchanged, ROMs byte-identical.
        Next by citation count: docs/spec-diskcode-eviction.md (disk/docs), docs/spec-basic-nodisk.md.
      📝 Slice 3 (2026-12-08): disk/docs/spec-diskcode-eviction.md (4,937 lines) is split. docs/disk/disk-code-home.md
        (154 lines) states which ROM runs which disk work and how main hands over, checked against the code, and
        links to expansion-protocol.md §8 for the reference's side; the log is in docs/archive/. Current-contract
        citations in disk/, basic/, tools/ and tests/ point at the new page, the rest at the archive. Stale comments
        found on the way now match the code: chan_gate no longer saves and re-stages a channel (the buffers hold no
        channel data between crossings; RND_HSEC tags a held PUT sector), there is one FAT engine and it is
        disk.rom's, H_CHIN's ops are 0/1/2/6/8, hk_files tells FILES from LFILES by A, a LOAD too big answers out of
        memory; tests/msxtest.py's buffer-pointer seeding was dead (DBUF_PTR is gone) and is removed. Broken-link
        counts unchanged, ROMs byte-identical.
        Next by citation count: docs/spec-basic-nodisk.md.
      📝 Slice 4 (2026-12-08): docs/spec-basic-nodisk.md archived whole. Its current facts (the hooks, the verbs in
        disk.rom, the routes to main) are docs/disk/disk-code-home.md's now, and the code citing them points there;
        the CF-3300's 35-cell hook census stays in the archive as evidence (§5.2). No new page.
      📝 Slice 5 (2026-12-08): docs/spec-basic-trapsvc.md archived; docs/control-stack.md is the reference page
        (the pool and its cells, frame layouts, NEXT/RETURN/RESUME, trap abandonment, limits, CTLLIM, gates). Current
        citations point at its sections, history at the archive. Four comments it contradicted were fixed: the trap
        record sits below its GOSUB frame (TSP + TRAP_FRAME == GSP), ret_frame pops GOSUB_FRAME not 6, MAXFILES ends
        in clr_wipe so CTLTOP has no staleness window, and the unused FN_STK_FLOOR constant is gone. ROMs
        byte-identical, no new broken links.
      📝 Slice 6 (2026-12-08): docs/spec-traps-t3-key.md archived whole; no new page. Its current facts are
        docs/concepts/interrupts-and-traps.md's (one added: an empty key text still fires, an empty ON KEY slot
        clears the handler and the key stays swallowed) and docs/keywords/BLOAD.md's (the BLOAD tenant); 18 code
        sites point there, 6 funding-history sites at the archive. Fixed on the way: the sysvars block for the
        removed $FFCF hook, subrom-boot's claim that the low region holds a KEY hook, a sub2/ path, and
        promote_scout's dead zkey_isr seed (output identical). Filed D-RETIREDNAMES for the rest.
      📝 Slice 7 (2026-12-08): docs/spec-basic-float-core.md archived whole; no new page. Code citing its
        contracts points at docs/concepts/numbers.md, docs/concepts/variables.md, docs/mathpack.md and
        docs/keywords/DEFINT.md; decisions and budgets at the archive. numbers.md gained the exact integer-
        conversion bounds (from domain_convert_core's header; both edges pinned by basic_probe_float_arith.py),
        the `-32768\-1` promotion, the exponent pre-check for `/`, and single-store carry renormalisation.
        Stale comments fixed: float-arith's FPERR 0/1/2 header, float.asm's references to sections that do not
        exist, g6_smoke's "documented deviation" for a truncation that matches the reference.
      📝 Slice 8 (2026-12-08): docs/spec-basic-graphics-g5.md (PAINT) archived whole; no new page. PAINT.md
        "Where it lives" now states the tenant hand-off and the work list below SP; the code's measurement notes
        cite the archive as their record. The spec had parted from the code in five places (cell addresses, the
        fixed span table, SCREEN 2 only, the walk rule, the check order); the code won. Fixed on the way: the
        GFX_OP/GFX_C/PAINT comments in sysvars.inc, ex_paint's "SCREEN-2 precheck" header, two doubled headers
        in sub/graphics.asm, test_graphics' dead routine name; the two open items that still called the span
        stack a fixed 360 B table carry a closing note.
      📝 Slice 9 (2026-12-08): docs/spec-basic-arrays.md archived whole; no new page. Its 61 citing sites include
        19 bare "spec §N" in basic/arrays.asm, sub/arrays.asm, overflow/equates.inc and tests/test_arrays.py; current
        facts now point at DIM.md, variables.md, errors.md and the engine headers, measurement records at the
        archive. The spec had parted from the code in six places (descriptor stride, no dimension cap, the
        ceiling, no stored ARYEND, arrays that move, string arrays); the code won. Fixed on the way: sub/arrays.asm's
        param-block address and HIMEM claim, sysvars' array-area start and ceiling, interp's err_subscript
        location, test_arrays' ARY_IDX and MAXDIM.
        Next by code citations: docs/spec-basic-input-devices.md (18), docs/spec-basic-graphics-g6.md (17).
        docs/spec-method.md is the live method page, not history.
