; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — equates.inc
; ===========================================================================
; Clean-room: own design. Every constant here is a zerobas layout decision --
; our own entry-table bases, our own tenant indices, our own RAM cells -- fixed
; by docs/spec-basic-overflow-rom.md. Nothing is derived from a disassembly or
; byte-copy of any reference ROM.
; ===========================================================================
; Shared constants for the overflow ROM (docs/spec-basic-overflow-rom.md).
; ===========================================================================

; The OVF_* bases and indices are defined once, in basic/sysvars.inc, which this build
; also includes; only OVF_IDX_PING is defined here. The notes below describe each tenant.
; --- Entry-table bases (the $4010-style fixed dispatch contract, §3c) -----
; One append-only `jp` table per page; a tenant is addressed by IX = base + 3*index.
; Page 0 tenants see main BASIC (slot-0 page 1) but not the BIOS and run under DI; page 1
; tenants see the BIOS but not main BASIC. Entry 0 of each is the round-trip PING.
; The page-0 table sits above the fixed $0038 IM1 vector so it cannot grow into it
; (docs/spec-rom-region-p0base.md). Keep the base in sync with the IFNDEF mirror in
; basic/sysvars.inc by hand: nothing cross-checks them, and a one-sided edit ships a main
; ROM dispatching into padding (spec §5.1).
; (OVF_ENTRY_BASE_P0: defined in basic/sysvars.inc)
; (OVF_ENTRY_BASE_P1: defined in basic/sysvars.inc)

; --- Page-0 tenant indices (append-only; IX = OVF_ENTRY_BASE_P0 + 3*index) --
; index 0 = the round-trip PING, kept as a standing discovery self-check.
; index 1 = the whole tokeniser (basic/tokenise.inc, with its in-slot callee tk_float in
; overflow/tkfloat.asm); the main-ROM stub is basic/interp.asm `tokenise`. tk_float is no
; longer a dispatch target, only an internal `jp` from the co-located loop. Never
; renumber an existing entry: a main-ROM stub hard-codes only its index.
; index 2 = the detokeniser core (overflow/detok.asm): the token->text walk, appending into
; DETOKBUF instead of streaming through pchar. The main-ROM stub is basic/list.asm
; `detok`; the resident side drains DETOKBUF via print_string (so one
; core feeds both LIST->screen and ASCII-SAVE->disk). It shares the co-located sub
; kwtable with the tokeniser. docs/spec-basic-overflow-rom-wave3-detok.md.
OVF_IDX_PING         equ     0
; (OVF_IDX_TOKENISE: defined in basic/sysvars.inc)
; (OVF_IDX_DETOK: defined in basic/sysvars.inc)
; index 3 = the interrupt self-test tenant (overflow/overflow.asm ovf_int_selftest): checks that a
; page-0 tenant can run EI and have interrupts serviced through the overflow ROM's own $0038
; trampoline. It reads JIFFY, EIs, spins past one 50/60 Hz frame, DIs, and stores the JIFFY
; delta in OVF_INT_DELTA; the ovf-inttest gate asserts delta >= 1 (0 means the
; trampoline is absent or the tenant left interrupts off).
; docs/spec-basic-overflow-rom-trampoline.md.
; (OVF_IDX_INTTEST: defined in basic/sysvars.inc)
; index 4 is free.
; index 5 = the string heap tenant (overflow/strheap.asm strheap_engine;
; docs/spec-basic-arrays-slice4a-string-heap.md §9): a pure-RAM leaf doing heap_alloc
; (bump allocator on the downward frontier FRETOP) and GC (root enumeration over
; STRTAB/array elements/the temp-descriptor stack, then compaction) over the SH_OP..SH_ERR
; param block (basic/sysvars.inc). Main-ROM stubs: basic/str-engine.asm `call_strheap`
; plus one SH_* wrapper per op (op 0, ALLOC, has none).
; (OVF_IDX_STRHEAP: defined in basic/sysvars.inc)
; index 6 = the PRINT USING format scanner (overflow/printusing.asm): pu_to_field (emit
; literals, identify the next field). A pure leaf over PU_* RAM + pchar; the value-render/deref paths stay resident. Both
; render literals into DETOKBUF (sub-local pchar re-bind); their main-ROM stubs
; (basic/printusing.asm) drain it via print_string, so PRINT# USING is
; unaffected. TOFIELD returns the no-field flag in A (0=field found, 1=none).
; docs/spec-evict-printusing.md.
; (OVF_IDX_PU_TOFIELD: defined in basic/sysvars.inc)

; --- Page-1 tenant index kept in sync with basic/sysvars.inc (spec sync note) --
; index 11 = scan_stmt_end (overflow/errtrap.asm), RESUME NEXT's statement-advance helper: a
; pure-leaf tenant (docs/overflow-tenant-playbook.md §3A) that walks only tokenised program
; RAM text and calls nothing in main. Args/result go through RAM (SSE_IN/SSE_OUT/SSE_EOL,
; basic/sysvars.inc).
; (OVF_IDX_SCANSTMT: defined in basic/sysvars.inc)
; index 15 = lineedit_tenant (overflow/lineedit.asm); the full comment is in
; basic/sysvars.inc.
; (OVF_IDX_LINEEDIT: defined in basic/sysvars.inc)
; index 16 = casmatch_tenant (overflow/casmatch.asm): the cassette name-match / data-skip
; engine (docs/spec-eviction-g5-space.md), i.e. cas_open_match + cas_skip_data
; (basic/cload.asm). A pure RAM+BIOS leaf (TAPION/TAPIN + CAS_WANT*/CAS_HDRNAME/
; CAS_HDRID and file 0's buffer, all visible sub-side); the only marshalling is a CM_STATUS
; byte, since CF cannot ride back through ovf_call. Main-ROM stub: basic/cload.asm
; `cas_open_match`.
; (OVF_IDX_CASMATCH: defined in basic/sysvars.inc)

; index 17 = title_tenant: show_title + banner_text (basic/title.asm; see
; docs/spec-basic-input-devices.md §9.5). Page 1 because its only edge is CHPUT
; (page-0 BIOS, invisible to a page-0 tenant). No marshalling. Main-ROM stub:
; basic/title.asm `show_title`.
; (OVF_IDX_TITLE: defined in basic/sysvars.inc)

; errmsg_tenant (overflow/errmsg.asm; docs/spec-basic-msgsub.md): prints the fourteen ERR
; codes zerobas never raises -- 12/15/18/19 and 50/51/53/54/56/57/60/62/63/64 -- plus the
; out-of-table `Unprintable error` fallback for every other code main routes here. Page 1
; because CHPUT is page-0 BIOS, and the emitter is duplicated here because main's printer
; (print_string $4673 / print_msg $7717, main page 1) is switched out by a page-1 CALSLT.
; Nothing marshals: the sole input is ERRFLG, already in RAM. Reached sub-side by label
; (ovf_p1_table `jp errmsg_tenant`); only basic/program.asm `pm_sub` computes
; IX = OVF_ENTRY_BASE_P1 + 3*OVF_IDX_ERRMSG.
; (OVF_IDX_ERRMSG: defined in basic/sysvars.inc)

; --- Line-number scanner tenant (docs/spec-rom-region-evict-lineno.md) ---------
; index 23 = parseln_tenant (overflow/lineno.asm): the ASCII line-number scanner dl_store runs
; once per typed/loaded numbered line. Its body calls nothing (no BIOS, no main low
; region, no main page 1), so it would be legal on either island; it sits on page 1
; (the page-0 table was then full to the $0038 vector, since lifted by moving the base
; to $0040, docs/spec-rom-region-p0base.md). Indices are an ABI and never renumber.
; HL rides in; BC/HL come back through PLN_NUM/PLN_PTR. Reached sub-side by label
; (ovf_p1_table `jp parseln_tenant`); only basic/program.asm `parse_lineno` computes
; IX = OVF_ENTRY_BASE_P1 + 3*OVF_IDX_PARSELN.
; (OVF_IDX_PARSELN: defined in basic/sysvars.inc)

; --- Boot-gate scratch (page-3 RAM, visible from either overflow ROM page) ------
; The PING tenants write a page-tag byte here so the boot-gate probe can confirm a
; CALSLT to each entry round-tripped through the correct page. An own-choice cell in
; slot 0's SLTWRK (basic/sysvars.inc lists its neighbours); the main ROM does not
; reference it.
OVF_PING                equ     $FD0C   ; PING page tag: $C0 (page 0) / $C1 (page 1) (1 B)
OVF_PING_P0             equ     $C0     ; written by the page-0 ping
OVF_PING_P1             equ     $C1     ; written by the page-1 ping

; CRT_ROWS -- main ROM page 0 (basic/float-arith.asm, a fixed pin): A := CRTCNT +
; CNSDFG, the console's bottom row as the VG-8020 bounds it. Mapped while a page-1
; tenant (readline) runs.
CRT_ROWS        equ     crt_rows        ; from the resident ABI (basic-resident-abi.inc)
CRT_CP          equ     crt_cp          ; flags := A - (CRTCNT + CNSDFG); A, BC kept
