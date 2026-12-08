; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — equates.inc
; ===========================================================================
; Clean-room: own design. Every constant here is a zerobas layout decision --
; our own entry-table bases, our own tenant indices, our own RAM cells -- fixed
; by docs/spec-basic-subrom.md. Nothing is derived from a disassembly or
; byte-copy of any reference ROM.
; ===========================================================================
; Shared constants for the built-in MSX2-style sub-ROM (docs/spec-basic-subrom.md).
; ===========================================================================

; The SUBROM_* bases and indices are defined once, in basic/sysvars.inc, which this build
; also includes; only SUBROM_IDX_PING is defined here. The notes below describe each tenant.
; --- Entry-table bases (the $4010-style fixed dispatch contract, §3c) -----
; One append-only `jp` table per page; a tenant is addressed by IX = base + 3*index.
; Page 0 tenants see main BASIC (slot-0 page 1) but not the BIOS and run under DI; page 1
; tenants see the BIOS but not main BASIC. Entry 0 of each is the round-trip PING.
; The page-0 table sits above the fixed $0038 IM1 vector so it cannot grow into it
; (docs/spec-rom-region-p0base.md). Keep the base in sync with the IFNDEF mirror in
; basic/sysvars.inc by hand: nothing cross-checks them, and a one-sided edit ships a main
; ROM dispatching into padding (spec §5.1).
; (SUBROM_ENTRY_BASE_P0: defined in basic/sysvars.inc)
; (SUBROM_ENTRY_BASE_P1: defined in basic/sysvars.inc)

; --- Page-0 tenant indices (append-only; IX = SUBROM_ENTRY_BASE_P0 + 3*index) --
; index 0 = the round-trip PING, kept as a standing discovery self-check.
; index 1 = the whole tokeniser (sub/tokenise.inc, with its in-slot callee tk_float in
; sub/tkfloat.asm); the main-ROM stub is basic/interp.asm `tokenise`. tk_float is no
; longer a dispatch target, only an internal `jp` from the co-located loop. Never
; renumber an existing entry: a main-ROM stub hard-codes only its index.
; index 2 = the detokeniser core (sub/detok.asm): the token->text walk, appending into
; DETOKBUF instead of streaming through pchar. The main-ROM stub is basic/list.asm
; `detok`; the resident side drains DETOKBUF via print_string (honouring PRDEST, so one
; core feeds both LIST->screen and ASCII-SAVE->disk). It shares the co-located sub
; kwtable with the tokeniser. docs/spec-basic-subrom-wave3-detok.md.
SUBROM_IDX_PING         equ     0
; (SUBROM_IDX_TOKENISE: defined in basic/sysvars.inc)
; (SUBROM_IDX_DETOK: defined in basic/sysvars.inc)
; index 3 = the interrupt self-test tenant (sub/sub.asm sub_int_selftest): checks that a
; page-0 tenant can run EI and have interrupts serviced through the sub-ROM's own $0038
; trampoline. It reads JIFFY, EIs, spins past one 50/60 Hz frame, DIs, and stores the JIFFY
; delta in SUB_INT_DELTA; the subrom-inttest gate asserts delta >= 1 (0 means the
; trampoline is absent or the tenant left interrupts off).
; docs/spec-basic-subrom-trampoline.md.
; (SUBROM_IDX_INTTEST: defined in basic/sysvars.inc)
; index 4 = the array engine tenant (sub/arrays.asm ary_engine; docs/spec-basic-arrays.md
; §10): a pure-RAM leaf doing ary_find/ary_alloc/ary_resolve (descriptor walk, offset
; arithmetic, bound/negative/wrong-ndim checks, DIM allocation) over the ARY_OP..ARY_ERR
; param block (basic/sysvars.inc §10.2). Main-ROM stub: basic/arrays.asm `ary_engine_call`.
; (SUBROM_IDX_ARY: defined in basic/sysvars.inc)
; index 5 = the string heap tenant (sub/strheap.asm strheap_engine;
; docs/spec-basic-arrays-slice4a-string-heap.md §9): a pure-RAM leaf doing heap_alloc
; (bump allocator on the downward frontier FRETOP) and GC (root enumeration over
; STRTAB/array elements/the temp-descriptor stack, then compaction) over the SH_OP..SH_ERR
; param block (basic/sysvars.inc). Main-ROM stubs: basic/str-engine.asm `call_strheap`
; plus one SH_* wrapper per op (op 0, ALLOC, has none). It is also called in-page (no
; CALSLT) by sub/arrays.asm's aeng_copy_str and by ary_alloc's GC-before-OOM retry,
; since both are co-resident in the same page-0 image.
; (SUBROM_IDX_STRHEAP: defined in basic/sysvars.inc)
; index 6/7 = the PRINT USING format scanners (sub/printusing.asm): pu_to_field (emit
; leading literals, identify the next field) and pu_emit_tail (emit trailing literals).
; Pure leaves over PU_* RAM + pchar; the value-render/deref paths stay resident. Both
; render literals into DETOKBUF (sub-local pchar re-bind); their main-ROM stubs
; (basic/printusing.asm) drain it via print_string, honouring PRDEST so PRINT# USING is
; unaffected. TOFIELD returns the no-field flag in A (0=field found, 1=none).
; docs/spec-evict-printusing.md.
; (SUBROM_IDX_PU_TOFIELD: defined in basic/sysvars.inc)
; (SUBROM_IDX_PU_TAIL: defined in basic/sysvars.inc)

; --- Page-1 tenant index kept in sync with basic/sysvars.inc (spec sync note) --
; index 10 = format_tenant (sub/format.asm), the CALL FORMAT body
; (docs/spec-evict-call-format.md). Page-1 tenants are reached sub-side by their label
; (sub_p1_table's `jp format_tenant`), not by index; only the main-ROM stub computes
; `IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FORMAT`. The index is defined here so the two
; files never drift on the value (spec §6).
; (SUBROM_IDX_FORMAT: defined in basic/sysvars.inc)
; index 11 = scan_stmt_end (sub/errtrap.asm), RESUME NEXT's statement-advance helper: a
; pure-leaf tenant (docs/subrom-tenant-playbook.md §3A) that walks only tokenised program
; RAM text and calls nothing in main. Args/result go through RAM (SSE_IN/SSE_OUT/SSE_EOL,
; basic/sysvars.inc).
; (SUBROM_IDX_SCANSTMT: defined in basic/sysvars.inc)
; index 12 = fatprim_tenant (sub/fatprim.asm): the FAT12 primitive/sector layer
; (docs/spec-evict-diskfile-cluster.md §11). One selector-dispatched entry covers all 15
; marshalled primitives (DISKOP_OP, basic/sysvars.inc, picks the routine). Only the
; main-ROM stubs compute `IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FATPRIM`.
; (SUBROM_IDX_FATPRIM: defined in basic/sysvars.inc)
; index 13 = dirverb_tenant (sub/dirverb.asm): the directory-verb I/O bodies
; (docs/spec-evict-diskfile-cluster.md §12). One selector-dispatched entry covers KILL's
; delete loop and NAME's dir-entry stamp (DISKOP_OP, basic/sysvars.inc, picks the body).
; Both call the fatprim primitives (fat_delete / read_sector / fatprim_write_sector)
; sub-locally, with no marshalling. Only the main-ROM heads compute
; `IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_DIRVERB`.
; (SUBROM_IDX_DIRVERB: defined in basic/sysvars.inc)
; index 14 = play_parse_tenant (sub/playparse.asm; docs/spec-basic-audio-play-slice2a.md):
; a pure RAM leaf that reads each voice's MML (ptr,len) from the VCBs + AUDIO_VMASK,
; parses it into the VOICxQ ring buffer (own-design PLAY_OP_* packets) and sets MUSICF
; last. Reached sub-side by label (sub_p1_table `jp play_parse_tenant`); only ex_play
; (basic/play.asm) computes IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_PLAY_PARSE.
; (SUBROM_IDX_PLAY_PARSE: defined in basic/sysvars.inc)
; index 15 = lineedit_tenant (sub/lineedit.asm); the full comment is in
; basic/sysvars.inc.
; (SUBROM_IDX_LINEEDIT: defined in basic/sysvars.inc)
; index 16 = casmatch_tenant (sub/casmatch.asm): the cassette name-match / data-skip
; engine (docs/spec-eviction-g5-space.md), i.e. cas_open_match + cas_skip_data
; (basic/cload.asm). A pure RAM+BIOS leaf (TAPION/TAPIN + CAS_WANT*/CAS_HDRNAME/
; CAS_HDRID/CAS_BUFP/CAL_CNT, all visible sub-side); the only marshalling is a CM_STATUS
; byte, since CF cannot ride back through subrom_call. Main-ROM stub: basic/cload.asm
; `cas_open_match`.
; (SUBROM_IDX_CASMATCH: defined in basic/sysvars.inc)

; index 17 = title_tenant: show_title + banner_text (basic/title.asm; see
; docs/spec-basic-input-devices.md §9.5). Page 1 because its only edges are INITXT/CHPUT
; (page-0 BIOS, invisible to a page-0 tenant). No marshalling. Main-ROM stub:
; basic/title.asm `show_title`.
; (SUBROM_IDX_TITLE: defined in basic/sysvars.inc)

; index 18 = fcbname_tenant: build_83_name (basic/bload.asm; see
; docs/spec-basic-interrupt-traps.md §10.4). Page 1 because a page-1 tenant cannot reach
; the resident upcase, so sub/fcbname.asm inlines a clone. Marshals HL/CF via
; BN_PTR/BN_STAT. Main-ROM stub: basic/bload.asm `build_83_name` (repack branch). Reached
; sub-side by label (sub_p1_table `jp fcbname_tenant`); only the stub computes
; IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FCBNAME.
; (SUBROM_IDX_FCBNAME: defined in basic/sysvars.inc)

; errmsg_tenant (sub/errmsg.asm; docs/spec-basic-msgsub.md): prints the fourteen ERR
; codes zerobas never raises -- 12/15/18/19 and 50/51/53/54/56/57/60/62/63/64 -- plus the
; out-of-table `Unprintable error` fallback for every other code main routes here. Page 1
; because CHPUT is page-0 BIOS, and the emitter is duplicated here because main's printer
; (print_string $4673 / print_msg $7717, main page 1) is switched out by a page-1 CALSLT.
; Nothing marshals: the sole input is ERRFLG, already in RAM. Reached sub-side by label
; (sub_p1_table `jp errmsg_tenant`); only basic/program.asm `pm_sub` computes
; IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_ERRMSG.
; (SUBROM_IDX_ERRMSG: defined in basic/sysvars.inc)

; --- Line-number scanner tenant (docs/spec-rom-region-evict-lineno.md) ---------
; index 23 = parseln_tenant (sub/lineno.asm): the ASCII line-number scanner dl_store runs
; once per typed/loaded numbered line. Its body calls nothing (no BIOS, no main low
; region, no main page 1), so it would be legal on either island; it sits on page 1
; (the page-0 table was then full to the $0038 vector, since lifted by moving the base
; to $0040, docs/spec-rom-region-p0base.md). Indices are an ABI and never renumber.
; HL rides in; BC/HL come back through PLN_NUM/PLN_PTR. Reached sub-side by label
; (sub_p1_table `jp parseln_tenant`); only basic/program.asm `parse_lineno` computes
; IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_PARSELN.
; (SUBROM_IDX_PARSELN: defined in basic/sysvars.inc)

; --- Boot-gate scratch (page-3 RAM, visible from either sub-ROM page) ------
; The PING tenants write a page-tag byte here so the boot-gate probe can confirm a
; CALSLT to each entry round-tripped through the correct page. An own-choice cell in
; slot 0's SLTWRK (basic/sysvars.inc lists its neighbours); the main ROM does not
; reference it.
SUB_PING                equ     $FD0C   ; PING page tag: $C0 (page 0) / $C1 (page 1) (1 B)
SUB_PING_P0             equ     $C0     ; written by the page-0 ping
SUB_PING_P1             equ     $C1     ; written by the page-1 ping

; --- Graphics tenant (page 0; docs/spec-basic-graphics-g1.md) ----
; index 8 = graphics_selftest / the SCREEN-2 geometry engine's page-0 island
; (sub/graphics.asm). Page 0 (EI-capable via the RAM interrupt trampoline) so a long draw
; keeps interrupts live and music keeps playing. Reached by
; IX = SUBROM_ENTRY_BASE_P0 + 3*8 = $0058; it ships only the VDP port I/O primitives and
; the interrupt-under-draw self-test.
; (SUBROM_IDX_GRAPHICS: defined in basic/sysvars.inc)

; --- Evicted page-0 tenants (docs/spec-eviction-g7-space.md) ------------
; index 9 = deftype_tenant (full comment in basic/sysvars.inc).
; index 10 = readdata_tenant (sub/readdata.asm): the READ/DATA value engine
; (read_one_value + data_seek + data_parse_int). Page-0 clean: tokenised program RAM +
; ASCII parsing only -- no eval, no float pack, no BIOS. In STRING mode (RDV_MODE) the
; item's raw ASCII span is copied into STRSCR (page-3 RAM, so still page-0 clean); the
; descriptor wrap stays main-side because strscr_desc is in the main low region
; (docs/spec-basic-readvar.md §4.1).
; (SUBROM_IDX_READVAL: defined in basic/sysvars.inc)

; --- BEEP tenant (page 0; docs/spec-basic-input-devices.md §7) ---
; index 11 = beep_tenant (sub/beep.asm): the BEEP body (direct PSG blip + the busy-wait).
; Page-0 clean: port I/O and a counted delay only -- no BIOS, no low region. Its `ei`
; across the delay relies on the sub-ROM's own page-0 $0038 trampoline.
; (SUBROM_IDX_BEEP: defined in basic/sysvars.inc)

; --- Retired page-0 row (docs/decision-clearpool-funding.md) --
; index 12 was fld_lookup_tenant (sub/fldlook.asm); it is retired and the row is
; `ret / nop / nop`, since FIELD now writes each variable's own descriptor into its
; channel's record (block+9), as the CF-3300 does. Index 13 and up are free: the table
; base is $0040, above the $0038 vector, and has no cap.
; (SUBROM_IDX_FLDLOOK: deleted from basic/sysvars.inc with the row's body.)

; --- LSET/RSET store tenant (page 0; docs/spec-basic-fldary.md §6.4) ---
; index 13 = lrset_store_tenant (sub/lrsetst.asm): the LSET/RSET record-field store --
; space-fill the field, then copy min(srclen,width) bytes into it left- or right-aligned.
; Page-0 clean: RAM only. Nothing marshals: every input is already a RAM cell
; (LRSET_DEST/W/JUST, STRPTR) and there is no return value. pu_deref_body, the one
; low-region callee of the original body, is inlined sub-side.
; (SUBROM_IDX_LRSETST: defined in basic/sysvars.inc)

; GFX_UNGUARDED: the graphics teeth-check toggle (spec §4). 0 (shipped) keeps the DI
; guard around the 2-byte VDP address latch. Building the sub-ROM with 1 strips it, so
; the floor gate must then FAIL (latch race observed), proving a guarded pass is real.
; Never shipped as 1. The teeth build edits this line in a copy of sub/; the Makefile
; refuses if the edit did not land.
GFX_UNGUARDED           equ     0

; CRT_ROWS -- main ROM page 0 (basic/float-arith.asm, a fixed pin): A := CRTCNT +
; CNSDFG, the console's bottom row as the VG-8020 bounds it. Mapped while a page-1
; tenant (readline) runs.
CRT_ROWS        equ     crt_rows        ; from the resident ABI (basic-resident-abi.inc)
CRT_CP          equ     crt_cp          ; flags := A - (CRTCNT + CNSDFG); A, BC kept
