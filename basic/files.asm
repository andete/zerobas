; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; files.asm -- the main-ROM side of the Disk BASIC file-channel verbs, and a number of
; other main page 1 routines that were placed in this stretch to fit fixed addresses.
; The disk work itself is done by disk.rom and the sub-ROM tenants; what is here is
; the head of each verb and the plumbing around it:
;   * the crossings into the disk ROM: chan_gate / chan_gate_bare (the presence gate
;     the channel verbs share), fopen_cross, hook_call, disk_error;
;   * the channel table and its helpers: init_filechan, fch_select, fch_check,
;     fch_do_close_ch, fch_close_all;
;   * the statement heads ex_files / ex_lfiles (described below), ex_kill, ex_name,
;     ex_copy, ex_new / new_prog, ex_line, ex_input / input_common,
;     ex_strig_stmt, ex_on_interval;
;   * the BASIC-service entries for code outside BASIC (zb_frmevl, zb_chrgtr,
;     zb_frestr, zb_error) and basicint_6cf3, at a fixed address;
;   * variable and array access shortcuts (ev_f_keyed, str_eval_keyed, var_load_fac,
;     ary_resolve_fast) and the ASCII-file line reader (ascii_read_lines).
; The FILES / LFILES part of this file is described next.
;
; FILES / LFILES -- list the root-directory file names.
;
;   FILES  ["[drive:]pattern"]   list the root directory on the SCREEN
;   LFILES ["[drive:]pattern"]   list it on the PRINTER, one entry per line
;
; Output format (oracle-pinned, black-box, real National CF-3300 Disk BASIC v1.0,
; diskbasic_probe_files.py): each entry renders as the 8.3 name in a fixed 12-char
; field — 8-char name (space-padded) + '.' + 3-char extension (space-padded).
; Deleted ($E5) and volume/sub-dir entries are skipped; the listing stops at the
; first free ($00) directory slot. The two verbs then differ, and 🎯 THAT IS THE
; WHOLE POINT OF D-LFILES (docs/spec-basic-lfiles.md, R-LF1):
;   * FILES  packs as many fields as fit the active text width, separated by a
;     single space, wrapping on the live cursor column (CSRX) against the active
;     width (LINLEN) — the faithful MSX algorithm, so it reproduces CF-3300's
;     2-per-line at WIDTH 29 and scales to any width;
;   * LFILES prints ONE ENTRY PER LINE, each field followed by a trailing space
;     and CR/LF — no separator and no wrap arithmetic at all, because the wrap
;     reads the SCREEN cursor and the SCREEN width and a printer moves neither.
; A sink re-point alone would put the screen layout on the printer and pass any
; battery that only checked which DEVICE got the bytes; `lfl-all`/`lfl-wild` read
; the bytes (docs/lptverb-msx1-characterization.md §4).
;
; A filespec argument filters with 8.3 '*'/'?' wildcards (R-LF3); no match prints
; nothing and raises ERR 53 `File not found` (R-LF4, and R-LF6 says FILES answers
; the same way — see df_notfound below).
;
; 🎯 THE WALK AND THE EMIT ARE NOT HERE. They are the fourth and fifth ops of the
; sub-ROM page-1 dirverb_tenant (sub/dirverb.asm, DISKOP_SEL_FILES /
; DISKOP_SEL_LFILES) — the eviction Phase 2 of the disk/file cluster listed and
; DROPPED, because "its emit loop interleaves CHPUT + main-resident print_crlf, a
; head/body fork" (docs/spec-evict-diskfile-cluster.md §12). That reason is spent:
; a page-1 tenant keeps page 0 mapped, so CHPUT and LPTOUT are both reachable, and
; print_crlf is pchar(13)+pchar(10) over a sink that is CHPUT whenever PRDEST=0 —
; which exec_stmt guarantees at the top of every statement. What stays here is the
; head the split forces: the DISKSLOT_OK test, the eval-side filespec parse, one
; subrom_call and the statement tail. docs/spec-basic-lfiles.md §2.
;
; ✅ AN EMPTY DIRECTORY TAKES THE SAME ARM SINCE 2026-08-07 (D-DSKMSG, R-LF7,
; docs/lptverb-msx1-characterization.md §4.2). A bare FILES/LFILES over a
; mounted, writable, EMPTY volume raises `File not found` on both references and
; on zerobas; the divergence listed below used to read "prints nothing rather
; than `File not found` — an arm no row measures (spec §2.4), left as it was",
; and it is gone because the fixture now exists (`make_test_dsk.py --empty`).
;
; Divergences (own design, documented in basic/PROVENANCE.md §FILES):
;   * the disk-name / "Ok" framing is the REPL's, not emitted here;
;   * on a missing disk slot / mount / I-O error FILES/LFILES reuse load_error,
;     not a Disk-BASIC-specific message. Only the no-match / empty disposition is
;     reference-exact.
;
; Clean-room: original code. FILES/LFILES *semantics* + the 8.3 field layout and
; the one-entry-per-line printer form from the MSX-BASIC language reference and
; black-box CF-3300 observation; the FAT12 directory walk reuses the engine's
; primitives (read_sector, now in basic/fat-prim-body.inc on the tenant side,
; + the on-disk directory-entry layout, Microsoft FAT
; spec). No disassembly. See file-channel-protocol.md and basic/PROVENANCE.md
; §FILES.

; ex_files / ex_lfiles — statement trampolines (entered from exec_stmt with HL on
; the token). They differ in ONE byte of immediate data, and that byte is doing
; two jobs: it is the tenant's op selector AND the tenant's SINK selector. So
; LFILES needs no mode cell of its own — the mode rides marshalling that had to
; happen anyway.
; --- chan_gate: the channel verbs' disk-ROM presence gate (D-CHANHOOK) ------
; docs/spec-basic-nodisk.md §11/§12. FILES/KILL/NAME are Disk BASIC's, and a
; diskless MSX answers `Illegal function call` because the handler is not there.
; zerobas RAN them and failed on the MEDIUM instead -- `load error` -- which is a
; different answer to a different question, and it was measured only after the
; "unreadable cell" excuse for those rows was withdrawn.
;
;   in   HL = the verb's hook cell
;   out  returns to the CALLER with CF set when a disk ROM claimed it; otherwise
;        raises ERR 5 and never returns.
; One helper rather than three inline gates: 6 B per verb instead of 12, which
; matters at 75 B of page 1 (2026-09-03).
;
; 📜 HISTORY from here to S10.E's note below, which retired the bookkeeping.
; 🔴 D-ALIASBITE (2026-09-23, Joost: *"go with the bookkeeping fix"*): THE
; CROSSING IS ALSO A CHANNEL SWITCH, AND IT HAS TO BE BOOKKEPT LIKE ONE.
; `FAT_DBUF` ($E5C0) holds the OPEN channel's staged sector, and a disk-ROM verb
; refills it -- measured: `KILL` writes 416 B of its own `WBUF` straight through
; it, `NAME` 832+192, `DSKF` 1664+384. Before this, a verb run while a channel
; was open made the next read serve 4 bytes of the verb's leftovers (no error,
; no short read) and made the next write COMMIT them to the disk.
; 🎯 THE PAIR THAT FIXES IT WAS ALREADY SHIPPED, for the channel-switch case:
; `fch_flush_active` (fat_detach_channel) writes a dirty partial sector out IN
; PLACE and steps back onto it, and `fch_restage` (fat_restage_channel) re-reads
; whatever the live channel had staged. `fch_load_ctx` has always ended in
; `jp fch_restage`. A channel switch was safe BECAUSE it took that path; a verb
; was unsafe only because it did not. So take it here too.
; 🔴 AND "THAT PATH" IS THE *WHOLE* PAIR, NOT ITS BUFFER HALF -- CORRECTED
; 2026-09-23 AFTER THE FIRST CUT SHIPPED THE HALF. The first cut called
; `fch_flush_active`/`fch_restage` directly, which move the SECTOR and nothing
; else, and it fixed every read but only 4 of 8 writes. A channel switch does
; not merely flush: `fch_save_active` LDIRs the 50-byte `FCH_STATE0` span
; ($E9C9..$E9FA) into the channel's context and `fch_load_ctx` LDIRs it back --
; and the ENGINE STATE is what the surviving failures were losing.
; 🔬 MEASURED, NOT INFERRED (`scratchpad/aliaswcell_probe.py`,
; `scratchpad/aliaswcell_run.out`): a named-cell snapshot either side of the
; crossing, with the FIXED `KILL` as the contrast arm rather than a control.
; The two surviving failures fail for TWO DIFFERENT REASONS, and both are cells
; in that span that nothing restored:
;   * `NAME` leaves `FWR_DIROFF` moved ($E0 -> $C0) -- it walked the directory
;     with main's own cursor, so `CLOSE` then stamped the open file's size and
;     first cluster into the WRONG directory entry. The buffer was intact; the
;     POINTER TO THE DIRECTORY was not.
;   * `DSKF` leaves `FWR_CLUS` holding its free-cluster count ($0000 -> $02CB)
;     and `FAT_WRTMP`/`FAT_WRTMP2` its walk state. The re-stage then faithfully
;     computed a sector address FROM THAT and re-read the wrong sector: the
;     buffer comes back ZEROED ($E5C0.. `AAAA` -> $00) across the crossing.
;     The re-stage did not fail; it was handed poisoned state.
; 🎯 SO THE RE-STAGE IS ONLY AS GOOD AS THE STATE IT READS. Restoring the sector
; without restoring the cursors that address it is not a cache -- it is a cache
; with a dangling key.
; 🔬 THE REFERENCE DOES THE SAME THING AND WAS MEASURED DOING IT
; (`scratchpad/refbuf_ref_*.out`, National_CF-3300): its directory/raw sector
; buffer and its file-data sector buffer never write each other's range, and the
; data buffer is re-read on switch-back. Relocating our buffers to be disjoint
; instead was priced and REFUSED: main leaves no 512 B span anywhere in
; [$E000,$F380) -- 1325 B free but the largest hole is 444 B
; (`scratchpad/disjoint_mainonly.out`).
; 🗑️ S10.E (2026-10-19): AND THE BOOKKEEPING IS GONE, BECAUSE WHAT IT KEPT IS.
; One by one the things a verb could wreck left main: the staged sector (S10.C:
; an INPUT channel reads its block's +9 in disk.rom), the engine cursors (S10.B /
; S10.C / S10.D: every disk channel is disk.rom's FCB in its own row), RANDOM's
; record (D-FLDDESC: it lives at block+9). What the save / restore pair still
; carried at the end was the sub-ROM's t_fch_load MIRRORING the live channel's
; LOF / LOC into FAT_FILESIZE / FWR_BYTES -- and LOF / LOC read the FCB through
; disk.rom now (H_CHIN ops 6 / 8). So the flush arm before the crossing
; (fch_save_active) and the restore after it (chan_restore_st -> fch_load_ctx)
; are deleted, and so is disk.rom's D-ERRKEEP dodge (hk_claim_status zeroing
; FCH_ACTIVE) that kept a pending code alive past the restore. Every cell a verb
; can touch is the verb's own or disk.rom's; nothing of a channel's is in main.
; 🎯 GA-VERBRUN (2026-10-03): THE CLAIMED PATH RETURNS A = DISKOP_STATUS, AND
; THAT IS LOAD-BEARING: verb_run, fopen_cross and kill_status decode A directly
; and do not reload the cell (3 B each). It was the last instruction of
; chan_restore_st; since S10.E cg_back loads it itself. A future second
; claimed-path exit must hand A back the same way. The unclaimed path raises
; ERR 5 and never returns.
; ⚠️ NO CALLER TESTS Cy AFTER `chan_gate` -- checked at every call site, each
; one loads `FN_RESUME` next or decodes A with `or a`/`cp` -- so the claimed
; path may return with Cy as the crossing left it.
chan_gate:
                ld      (FOPEN_SEL),a       ; D-SAVEOPEN: the caller's A is fopen_cross's
                                            ; selector. Every other gate's hook
                                            ; ignores it: FILES sets its own,
                                            ; DSKI$/DSKO$ pass theirs in A again.
cg_cross:
                ld      de,cg_back          ; call THROUGH HL: the cell is
                push    de                  ; `F7 <slot> <lo> <hi> C9`, so its own
                or      a                   ; `ret` lands here; unclaimed it is a
                                            ; bare `ret` and lands here at once
                ; the hook cells chan_gate's callers load into HL: fopen_cross, DSKF, and verb_run's
                ; COPY / FILES / KILL / NAME
                ; z80flow: targets H_FOPEN H_DSKF H_COPY H_FILE H_KILL H_NAME
                jp      (hl)
cg_back:
                ; S10.B: C-BIOS's CALSLT -- which a hook's CALLF is -- RETURNS WITH
                ; INTERRUPTS OFF (cbios src/slot.asm calslt_restore: `di`, no `ei`).
                ; Every older path went on through subrom_call's own `ei`; OPEN FOR
                ; OUTPUT now ends here. Hygiene, NOT a measured fix: it was written
                ; for diskbasic-acceptance's lost keys and MEASURED not to cure them
                ; (the WRBLK record writer's sector count was the cause, TODO S10.B).
                ei
                ; 🔴 `DISKOP_STATUS` IS A SHARED CHANNEL -- the verb writes it LAST
                ; (disk.rom hk_claim_status) and nothing may run between that and
                ; this read. Until S10.E the restore ran here and was itself a
                ; DISKOP; the first cut of D-ALIASBITE let it land its own result
                ; on top of the verb's and `KILL`/`NAME` came back `File not found`.
                ld      a,(DISKOP_STATUS)   ; `ld` keeps Cy: the crossing's answer
                ret     c                   ; claimed -> A = the verb's status
cg_unclaimed:
                jp      gb_illegal          ; Illegal function call -- TRAPPABLE,
                                            ; which is what the reference gives
                                            ; (ld a,5 / jp raise_error: interp.asm's
                                            ; tail, C4 shared 2026-10-03)

; --- fopen_cross (D-CARVEFO, 2026-09-27): the `$FE5D` open-hook crossing ------
; A = the FOPEN_SEL selector. Stores it, crosses H_FOPEN through chan_gate, and
; returns A = DISKOP_STATUS with Z iff it is 0 (CF clear). The five-instruction
; sequence stood verbatim at FOUR page-1 sites (disk_prog_load, sav_is_disk,
; dsk_aopen, dsk_agetbyte); one body + four calls = 26 B of main page 1, carved
; for D-CLEARFIT. chan_gate keeps its own return point (cg_back) and inspects no
; caller frame, so one more call level changes nothing on the main side.
; 🔴 D-SAVEOPEN (2026-09-28): THE SELECTOR IS STORED BY chan_gate, AFTER ITS
; FLUSH, NOT HERE BEFORE IT. FOPEN_SEL aliases DISKOP_OP, and with a channel LIVE
; chan_gate first flushed it -- fch_save_active -> a FAT primitive marshalled
; through DISKOP_OP -- which overwrote the selector, so disk.rom's H_FOPEN
; dispatcher saw no verb and did nothing: `SAVE` with a file open wrote NOTHING
; and answered OK (the CF-3300 saves; scratchpad/errkeep2_probe.py sv_openrw read
; 255 there and 53 here). S10.E (2026-10-19) deleted the flush; the store stays in
; chan_gate, the last thing before the crossing, which is still the safe place.
fopen_cross:
                ld      hl,H_FOPEN
                call    chan_gate           ; A = the selector, stored by the gate;
                or      a                   ; back with A = DISKOP_STATUS (GA-VERBRUN)
                ret

; chan_gate_bare -- the SAME crossing with NO channel bookkeeping, for the two
; verbs whose whole job is to write the live channel's record.
; 🏗️ S10.E (2026-10-19): THE FULL GATE HAS NO BOOKKEEPING LEFT EITHER (chan_gate's
; note), so the two differ only in what they hand back: chan_gate stores A as
; FOPEN_SEL and returns A = DISKOP_STATUS; this one passes A / BC to the hook
; untouched (GET / PUT's op and channel, DSKI$ / DSKO$'s selector and sector) and
; returns what the hook returned. The rule below is history, kept for its reason.
; 🏗️ D-FLDDESC (2026-10-17): THE HAZARD BELOW IS GONE AND THE RULE STAYS. A
; RANDOM record lives at its block's +9 now, not in FSECTOR_BUF, so the full
; gate's restore would no longer undo a store -- but FIELD / LSET / RSET still do
; no sector I/O, so they still need none of its bookkeeping, and GET / PUT still
; make their own channel live (hk_dget). The history, as it stood:
; 🔴 FIELD AND LSET/RSET MUST NOT TAKE THE FULL GATE, AND FIVE SUITES SAID SO.
; `hk_lrset` walks main's FLD_TAB and stores the field's bytes INTO FSECTOR_BUF
; -- that buffer IS the channel's record. The full gate saves the record before
; the crossing and LDIRs it back after, so it copied the PRE-LSET record over
; the store and undid it: `fldary`, `fldwidth`, `lrvar`, `lvfix` and `tgtspc`
; all went red with the target reading back as spaces, including their own
; positive controls.
; 🎯 AND THE RULE IS THE ONE THIS ARC ALREADY MEASURED: the bookkeeping exists
; because a disk-ROM verb REFILLS main's staged sector behind an open channel.
; FIELD and LSET/RSET touch no disk and move no sector; they write the record
; deliberately, on purpose, and there is nothing to restore it from.
; ⚠️ A verb added here must be one that does NO sector I/O. When in doubt take
; the full gate -- the cost of the bookkeeping is a re-read, the cost of missing
; it is data on the medium (D-ALIASBITE).
; 🔴 ONE EXCEPTION, AND IT IS NOT A LOOSENING: GET / PUT (S10.D, 2026-10-15) DO
; sector I/O through this gate. They are LSET's case one level up -- a GET writes
; the live record on purpose, so the full gate's restore would undo it -- and
; their handler (disk.rom hk_dget) does the channel bookkeeping ITSELF: it calls
; back `fch_select` on the GET's own channel after parsing `, recno`, which saves
; whatever was live and loads this channel, exactly as main's GET used to. A verb
; that does sector I/O here WITHOUT making its own channel live first is the
; D-ALIASBITE bug. (S10.E: hk_dget stores FCH_ACTIVE itself now -- there is
; nothing left to save or load -- and the rule stands: make the channel live.)
chan_gate_bare:
                ld      de,cgb_back
                push    de
                or      a                   ; CF = 0; unclaimed the cell is a
                                            ; bare `ret` and lands below at once
                ; the hook cells chan_gate_bare's callers load: FIELD (LSET / RSET), GET / PUT,
                ; CALL FORMAT (DSKO$ / DSKI$ call their hooks MS-BASIC's way since D-FOREIGNBASIC slice B)
                ; z80flow: targets H_FIELD H_LSET H_RSET H_DGET H_FORM
                jp      (hl)
cgb_back:
                ret     c                   ; claimed -> back to the caller
                jr      cg_unclaimed        ; ERR 5, same face as the full gate

; (chan_restore / chan_restore_st -- GONE with S10.E, 2026-10-19. They reloaded
; the live channel after a crossing -- the FCH_STATE0 span and its staged sector
; once, at the end only the sub-ROM t_fch_load's LOF / LOC mirror -- with
; DISKOP_STATUS held across it; chan_gate's claimed path and dsk_core's second
; crossing (basic/str-engine.asm) were the two callers. Both read DISKOP_STATUS
; directly now. LOF / LOC ask disk.rom for the FCB's own value: H_CHIN ops 6 / 8.)

; (dirverb_op -- `ld (DISKOP_OP),a` + the sub-ROM dirverb tenant -- is GONE since
; D-DSKLOCAL, 2026-10-15: DSKI$ / DSKO$, its last callers, cross their hook to
; disk.rom's hk_dsk instead -- hk_dski / hk_dsko, on MS-BASIC's hooks, since D-FOREIGNBASIC slice B.)

; --- COPY "src" TO "dst" — the run half (D-COPY) -----------------------------------
; copy_parse (low region) did the gate and both names; this runs dirverb op 7
; and decodes STATUS: 0 source not found -> ERR 53, 1 copied, 2 mount / full /
; I-O -> load_error -- KILL's own tail, shared -- and 3 (self-copy, wildcard
; source) -> ERR 5.
; 🧭 D-DISKVERB3 (2026-09-15): BOTH HALVES ARE IN disk.rom NOW, as `hk_copy`.
; The parse half lived in the page-0 LOW REGION (`copy_parse`) and it and its
; helper `fname_fcb` are GONE with it -- KILL and NAME stopped routing through
; either when their own bodies moved, so COPY was the last caller of both. That
; makes this the first verb whose saving is LOW-REGION bytes, the scarcer of the
; two budgets at 0 B free.
; --- verb_run: the whole-verb-in-disk.rom prologue (GA-VERBRUN, 2026-10-03) ---
;   in   HL = the statement cursor ON the verb token, DE = the verb's hook cell
;   out  A  = DISKOP_STATUS (chan_gate's claimed path returns it in A),
;        HL = FN_RESUME, the cursor the handler resumed at; unclaimed -> ERR 5
; COPY, FILES/LFILES, KILL and NAME opened with the same 10 B -- stage the
; cursor past the token in FN_RESUME, cross the hook through chan_gate -- and
; each then reloaded the status and the cursor: one 12 B body, 6 B per site.
; `ex de,hl` is free because chan_gate clobbers DE building its return address.
; (verb_run -- stage FN_RESUME, cross through chan_gate, reload the cursor -- is gone: its four verbs call their
; hooks MS-BASIC's way since D-FOREIGNBASIC step 3b, 2026-12-03.)

; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): this verb CALLS ITS HOOK THE WAY MS-BASIC DOES -- HL = the text past
; the token, A = its first byte (CHRGTR's; measured on the VG-8020, scratchpad/AE_fbhook1.out) -- and the disk ROM
; does the rest: the names (FRMEVL / FRESTR, its own parser), the errors (ERROR), the exit (NEWSTT). The same
; handler then serves a foreign BASIC. A claimed cell never returns here; an unclaimed one is a bare `ret`.
ex_copy:
                call    zb_chrgtr
                call    H_COPY
                jp      gb_illegal

; --- seq_end: INPUT # / LINE INPUT # reached "the end" (Cy from the read) ------
; 🔴 D-LINEJECT (2026-10-11): THE END WAS ALSO A FAILED READ. With the disk ejected
; mid-file, LINE INPUT # raised 55 `Input past end` here where the CF-3300 raises
; 70 `Disk offline` -- the read failure came back as end-of-file
; (scratchpad/ejectsweep_run.out), GET's D-GETEJECT twin. A failed DSKIO leaves
; its code in DISKOP_ERR (the tenant clears it on entry), so a pending code is
; RAISED; else nothing read is 55, as before; else the item's bytes stand.
; raise_error resets SP, so the callers' pushes need no unwinding.
seq_end:
                call    se_pending          ; D-WSZERO S9: 0 without a disk ROM
                or      a
                jp      nz,raise_error      ; a failed read: its own code
                ld      a,(STRSCR)
                or      a
                jp      z,gp_past_eof       ; the end, and not one byte read -> 55
                ret

; --- disk_error: raise the last DSKIO failure's code, else the old face --------
; D-DISKERR (docs/spec-basic-diskerr.md). Every post-tenant DSKIO-failure exit of
; the disk verbs comes here instead of load_error: with a code pending (the disk
; tenant's dskio_calslt mapped it -- 70 for an empty drive) it is RAISED, so ON
; ERROR traps it, ERR/ERL read it and the program STOPS, as the CF-3300 does
; (D-NMFAIL measured all five verbs); with none pending (a bad BPB after a
; successful read, an absent sub-ROM) the `load error` face is unchanged. The
; cassette exits keep load_error itself [[a-shared-tail-is-not-a-decision]].
disk_error:
                call    se_pending          ; D-WSZERO S9: 0 without a disk ROM
                or      a
                jp      nz,raise_error
                jp      load_error

; 🔴 D-NODISKGAP (2026-09-15): `ex_lfiles` USED TO ENTER *PAST* THE GATE.
; D-CHANHOOK routed FILES/KILL/NAME through their hooks and LFILES was missed --
; not because anyone decided against it, but because `do_files` is a shared TAIL
; WITH TWO HEADS and only the first head carried the gate. Measured on four sides
; (scratchpad/nodiskgap_probe.py): the diskless VG-8020 answers ERR 5 to `LFILES`
; exactly as it does to `FILES`, and this tree RAN it -- while `FILES` beside it
; refused correctly, which is what made the hole invisible.
; 🎯 The selector now goes in FIRST and the gate is shared, so a third head
; cannot repeat this: there is nowhere to enter that skips it. Costs 2 B against
; the 10 B a second inline gate would have.
; 🧭 D-DISKVERB4 (2026-09-15): THE BODY IS IN disk.rom, as `hk_files`. Both
; verbs share ONE hook cell (H_FILE, which is what the reference gives them), so
; the handler tells them apart by reading the verb's own TOKEN back out of the
; program text at FN_RESUME-1 -- the same trick NAME uses for `AS` and COPY for
; `TO`. That is why these two trampolines collapse into one body here.
;
; 🎯 THE DECODE IS kill_status, UNCHANGED. do_files ended `or a / jr z,df_notfound
; / dec a / jr nz,disk_error / jp exec_stmt`, which IS kill_status instruction for
; instruction -- so FILES joins KILL, NAME and COPY on the shared tail rather than
; keeping a fourth copy of it.
;
; 🔴 D-NODISKGAP's finding still holds and is now structural: `ex_lfiles` used to
; enter PAST the gate, so a diskless LFILES answered differently from a diskless
; FILES. There is only one entry now, so that divergence cannot come back by
; someone adding a second one.
; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): FILES and LFILES call H.FILE the way MS-BASIC does -- HL = the text past
; the token; FILES with A = CHRGTR's byte, LFILES with A = 1 and CHRGTR's flags (measured on the VG-8020,
; scratchpad/AE_fbfiles_entry.out). The disk ROM decodes and raises its own errors and leaves through NEWSTT.
ex_lfiles:
                call    zb_chrgtr
                ld      a,1                 ; LFILES (`ld` keeps CHRGTR's flags)
                jr      ef_call
ex_files:
                call    zb_chrgtr
ef_call:
                call    H_FILE              ; claimed: never back
                jp      gb_illegal          ; no disk ROM: Illegal function call (unchanged)
; df_notfound — R-LF4 + R-LF6: a filespec that matches nothing prints `File not
; found`, on the SCREEN, for LFILES *and* for FILES. Measured on the CF-3300 for
; both verbs (lfl-noneb / lfl-nonef); zerobas printed nothing at all before this
; slice, which is why lfl-nonef exists at all.
;
; 🎯 IT COSTS FIVE BYTES, because the message already ships: D-MSGSUB hosts ERR 53
; in sub/errmsg.asm (em_file_notfound) and err_msgtab[53] is the one-byte
; err_subhosted marker. raise_error, NOT load_error — so this is a real MSX error:
; ERR reads 53 and ON ERROR traps it. Neither is measured by any row here; stated
; as a consequence of the mechanism, not claimed as a rule.
;
; ✅ do_kill's no-match REACHES HERE SINCE 2026-08-07 (D-DSKMSG,
; docs/spec-basic-dskmsg.md §4). This note used to read "deliberately NOT
; re-pointed here ... changing it would move an UNMEASURED verb on the strength
; of a reading taken for a different one. Filed, not fixed." The reading was
; taken (R-DK1, docs/dskmsg-msx1-characterization.md): the CF-3300 answers
; `File not found` for KILL too, and fat-error-acceptance's `kill-missing` pin
; moved in the same commit as the code. `NAME` was measured at the same time and
; deliberately NOT changed — §4.5 of the spec has the three reasons.
df_notfound:
                ld      a,53
                jp      raise_error

; --- df_or_loaderr: GONE (S10.C, 2026-10-15) -------------------------------
; D-LOADERR (docs/loaderr-msx1-characterization.md) split a failed OPEN into
; ERR 53 for "mounted fine, the name is not there" and disk_error for the rest,
; keyed on DISKOP_OP == DISKOP_SEL_FAT_FIND: `fatprim_bounce` wrote the selector
; of the primitive it ran, so after main's fat_io_open failed the cell named
; which one. Its last caller was OPEN FOR INPUT. Since S10.C every disk mode
; opens in disk.rom (hk_finp / hk_fmake / hk_fapp / hk_frnd) through fopen_cross,
; DISKOP_OP holds an FOPEN_SEL_* selector there and never FAT_FIND, and the
; not-found reading is the disk side's own: it parks 53 in DISKOP_ERR, so OPEN's
; oo_fail goes straight to disk_error. The REFERENCE's rule is unchanged and so
; is the face: 53 raised for a missing file, a DSKIO code for a fault.
; ⚠️ BLOAD never came here and still does not (D-BLNF): its tenant files
; BL_STAT = 2 and the resident stub jumps to df_notfound above.

; ===========================================================================
; Sequential file channel (Phase 2). A SINGLE open channel, layered on the
; existing fat.asm sequential engine (fat_io_open/getbyte + fat_io_create/putbyte/
; close), per the EXTEND verdict (file-channel-protocol.md §4/§5). Verbs:
;   OPEN "name" FOR INPUT  AS #n       open the named file for sequential read
;   OPEN "name" FOR OUTPUT AS #n       create/truncate the file for sequential write
;   LINE INPUT #n, A$                  read one line (to CR) into a string var
;   INPUT #n, A$                       read one field (to ',' or CR) into A$
;   PRINT #n, <items>                  write PRINT-formatted items to the file
;   CLOSE [#n]                          close the open channel (OUTPUT: flush + EOF)
; The channel state (FCH_NUM/FCH_MODE) persists across statements in RAM. PRINT#
; reuses the screen PRINT item loop, redirected byte-by-byte to the channel via
; the PRDEST flag + the `pchar` sink (basic/print.asm).
;
; Clean-room: original code; verb *semantics* + the FCB-by-name / sequential
; read+write model from the public MSX-BASIC language reference and the black-box
; CF-3300 DSKIO trace (file-channel-protocol.md §2/§3); the byte stream reuses
; fat.asm. No disassembly. See basic/PROVENANCE.md §file channel.
;
; Divergences (own design, quarantined; documented in PROVENANCE.md):
;   * up to FCH_CEIL channels open at once — a real multi-channel table
;     (MAXFILES) over fat.asm's single global state, via the write-back context
;     cache in the channel-manager section below. Channel numbers are
;     range-checked to MAXF. ⚠️ FCH_CEIL is 15 — the MEASURED reference ceiling
;     (D-FCH §3.2 made the table dynamic, so unused channels cost nothing).
;     The per-channel CHARGE (50 B out of FRE(0),
;     vs the reference's 267) is the remaining deliberate divergence.
;   * a value longer than STRMAX is truncated (the string layer's own limit).
; 🔴 STALE AS A WHOLE, CORRECTED 2026-10-15 (S10.C) RATHER THAN DELETED: this
; block described the Phase-2 tree. Since then numeric INPUT# (D-INPNUM),
; console INPUT (basic/input.asm), graphics LINE, APPEND (S10.B), RANDOM
; (S10.D) and RAISED channel errors (D-BADFNUM, D-CHDIR, D-LOADERR) all
; shipped, and every disk channel's bytes now live in disk.rom -- OUTPUT /
; APPEND since S10.B, RANDOM since S10.D, INPUT since S10.C. What is left of
; "layered on fat.asm" is the header above, kept as history.

; --- OPEN: a sub-ROM page-0 tenant since D-P0CB slice C1 (2026-10-21) -------
; ex_open / do_open and every arm only OPEN reaches (the disk modes, LPT: /
; CRT: / GRP:, CAS:, the AS clause, the header stamp) are fo_* in
; sub2/filestmt.asm -- zerobas-sub2's page 0 until D-SUB2RETIRE step 2e
; (2026-11-04), zerobas-sub's page 0 (SUBROM_IDX_FILESTMT) since; main's ex_open
; is one shared byte in front of ex_file (basic/program.asm). What stays here is what other verbs or disk.rom also
; reach: fname_expr, pdfcb_resume, dev_cmp and the device names, fopen_cross,
; the fch_* channel helpers -- and oo_parse_reclen, which tests/test_open_len.py
; drives on the main image.
; 📌 PIN REFILL (S10.E, 2026-10-19): 46 B moved here from past the $73E5 pin
; (basic/program.asm) to take back the 46 B S10.E freed in front of $6CF3 --
; chan_gate's flush arm and the chan_restore pair (33), OPEN's fch_claim call
; just above (4), and LOF / LOC's mirror reads (basic/expr.asm, 9). Every byte
; removed ahead of a pinned address grows its pad (`ds $6CF3 - $` below, the
; `jr` bridge), and Joost: no growing holes. Sited HERE -- after the last of
; those deletions and BEFORE oo_fail_syn, as D-FCHNUM's refill is: the OPEN
; "CAS:" arm past the pin reaches back to oo_fail_syn / oo_fail_bfname with
; `jr`s, and oo_storemode's `jr oo_hdr_tail` reaches forward across the pad, so
; neither end may move. Both are whole and entered only by label, with no `jr`
; across their edges (tools/pin_plan.py chunks()); their notes stay behind.
; (D-P0CB slice C1, 2026-10-21: OPEN and its oo_fail_* tails are zerobas-sub2's
; now, so the `jr` reach that fixed this siting is gone; the chunks stay put.)
; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; D-HSTKE: NEW and LOAD each call H.STKE once on the CF-3300; the cold boot's
; early reset enters at new_prog_quiet -- its H.STKE comes after the banner.
new_prog:
                call    hstke
                call    hrunc               ; D-NMSHOST: NEW (and LOAD's ASCII path -- LOAD itself unmeasured)
new_prog_quiet:
                xor     a
                ld      (CONTVALID),a       ; NEW wipes the program -> no CONT resume
                ld      (TRACEFLAG),a       ; NEW is the ONLY thing that clears TRON
                ; 🔴 D-TXTTAB (2026-10-22): the base is TXTTAB as it stands -- a
                ; program may have moved it (`POKE &HF677,&HC0:POKE &HC000,0:NEW`
                ; puts the program at $C001 on the CF-3300, scratchpad/
                ; txttab_move.out). This wrote $8001 into TXTTAB, so the classic
                ; loader idiom -- move it, then RUN its own loader -- looped for
                ; ever (D-DISKRUN's megadoom). The cold start seeds $8001.
                ld      hl,(TXTTAB)
                ld      (PRGEND),hl         ; end marker sits at the base
                ld      (hl),a              ; $0000 end marker at the base (A = 0)
                inc     hl
                ld      (hl),a
                jp      vars_reset          ; rebase the scalar and array regions
; --- hstke: call H.STKE ($FEDA) with every register kept (D-HSTKE) -----------
; 🔴 zerobas NEVER CALLED IT, and software hands BASIC work through it: MemMan's
; installer points it at its own code and restarts BASIC ($4022), and the
; CF-3300 prints `No free segment for MemMan` from it (scratchpad/stke_memman.out).
; When the CF-3300 calls it, counted with our own handler (scratchpad/
; stke_when*.out): CLEAR, NEW, LOAD, RUN, a typed program line, an error --
; once each; the start of BASIC once, after the banner; a direct statement,
; GOTO, STOP, CONT and END never. The sites are those, here.
; Every register kept: a hook may clobber anything, and the sites sit
; mid-routine with live registers (the reference calls it as it resets the
; stack, where nothing is live -- zerobas unwinds differently).
; D-NMSHOST (2026-11-24): `hrunc` calls H.RUNC ($FECB) the same way. The VG-8020 calls it on NEW, a typed
; program line and RUN -- not on CLEAR, MAXFILES, a direct statement or a direct error (scratchpad/AE_hrunc_when.out,
; our own counting handler in the hook) -- and once in its cold start after the cartridge scan: a stock disk ROM
; (the NMS 1200) patches H.RUNC in its INIT and rebuilds BASIC's memory layout from there.
; --- layout_from_himem: MS-BASIC's memory layout below HIMEM (D-NMSHOST item 2) ----------------------------
; The VG-8020 has it in place when a cartridge's INIT runs, and a stock disk ROM (the NMS 1200) reads it to rebuild
; the layout under the HIMEM it lowers (through H.RUNC). The rule, measured at HIMEM $F380 and $DF95 alike
; (scratchpad/AE_nmshost_sysdata.out and the end-of-run read): MEMSIZ = HIMEM - $218, FRETOP = MEMSIZ,
; FILTAB = MEMSIZ + 2 and its next word MEMSIZ + $0F, STKTOP = MEMSIZ - 200, SAVSTK = STKTOP - 2.
; D-BOOTCELLS: this is the COLD START's fallback only (MAXFILES 1, string space 200 are the boot values); from the
; first clear_vars on, sh_ctl_reset (STKTOP) and heap_cells (MEMSIZ / FRETOP / FILTAB / NULBUF) keep the cells by
; the general rule, through CLEAR and MAXFILES.
; Out: HL = STKTOP. Clobbers AF, DE.
layout_from_himem:
                ld      hl,(HIMEM)
                ld      de,-$218
                add     hl,de
                ld      (MEMSIZ),hl
                ld      (FRETOP),hl
                inc     hl
                inc     hl
                ld      (FILTAB),hl
                ld      de,$0D
                add     hl,de
                ld      (FILTAB+2),hl
                ld      hl,(MEMSIZ)
                ld      de,-200
                add     hl,de
                ld      (STKTOP),hl
                dec     hl
                dec     hl
                ld      (SAVSTK),hl
                inc     hl
                inc     hl
                ret
hrunc:
                push    hl
                ld      hl,H_RUNC
                jr      hook_call
hstke:
                push    hl
                ld      hl,H_STKE
hook_call:
                push    af
                push    bc
                push    de
                push    ix
                push    iy
                call    hook_jp
                pop     iy
                pop     ix
                pop     de
                pop     bc
                pop     af
                pop     hl
                ret
hook_jp:        jp      (hl)
; --- store_line: the line STORE's resident marshalling shim (the lineedit tenant
; does the store / delete, relink and vars_reset; basic/program.asm's header) ---
store_line:
                call    hstke               ; D-HSTKE: a typed line, once
                call    hrunc               ; D-NMSHOST: a typed line, once (AE_hrunc_when.out)
                call    rnd_reset           ; D-RNDLINE: a typed line restarts RND, as CLEAR does (KRN_run1.out)
                xor     a
                ld      (CONTVALID),a       ; editing the program invalidates CONT
                ld      (SL_NUM),bc
                ld      (SL_TOK),hl
                xor     a                   ; LE_OP_STORE = 0
                call    le_call_op          ; A = LE_STATUS, Z = ok
                ret     z                   ; ok (tenant already relinked +
                                            ; vars_reset)
                cp      8                   ; D-EDITCLR: a bare number naming no line
                jp      z,raise_error       ; is ERR 8, trappable (as the VG-8020)
                ld      a,$CC               ; out-of-memory landmark (distinct byte)
                jp      err7_mark           ; D-TAILMERGE: ERRMARK := A, then ERR 7 --
                                            ; gosub_stk_over's own tail, verbatim
; (oo_create .. oo_fail: moved to sub2/filestmt.asm, D-P0CB slice C1.)
; 📌 PIN REFILL (D-FCHNUM, 2026-10-17): 8 B moved here from past the $73E5 pin
; (basic/missing.asm, basic/program.asm) to take back the 8 B D-FCHNUM and
; D-JRSLICE3's front-of-pin `jr`s freed ahead of $6CF3. Sited before
; oo_fail_syn while the OPEN "CAS:" arm past the pin `jr`d back to it; that arm
; is sub2's since D-P0CB slice C1. Both chunks are whole and entered only by
; label (tools/pin_plan.py chunks()).
basicint_play:                              ; the pinned $73E5's target (header:
                call    pl_args             ; basic/missing.asm)
bp_ret:
                ret                         ; back to the game's `call $73E5`
arl_getbyte:
                ld      hl,(ARL_GETBYTE)
                ; every store to ARL_GETBYTE: the byte sources of ascii_read_lines
                ; z80flow: targets dsk_agetbyte cal_getbyte linebuf_getbyte fat_io_seqbyte cas_in_getbyte chget_getbyte
                jp      (hl)
; 📌 REFILL, D-DISKREST slice 2 (2026-10-20): MKS$ / MKD$'s widen (12 B) moved
; from basic/strvar.asm to disk.rom's hk_mkfloat, AHEAD of the $6CF3 pin. A pad is
; free space now (Joost 2026-10-20), but here it cannot be left: the OPEN "CAS:"
; arm past the pin `jr`s back to oo_fail_syn / oo_fail_bfname below, and the
; 12 B pushed them out of reach (and `jp`s there cost bytes the $6CF3..$72D4
; stretch does not have). So the two chunks below -- whole, entered only by
; label, no `jr` in or out (tools/pin_plan.py chunks()) -- came from past the last
; pin, where the move shifts nothing fixed. (Since D-P0CB slice C1 that arm and
; oo_fail_* are zerobas-sub2's, and the pad in front of $6CF3 is free space.)
; --- sep_eval: str_eval_paren's recursion, behind stk_room (R1, D-DEEPEXPR) ----
; in/out: as str_eval, except that a refusal returns CF clear (the paren arm's
; own decline) with ERR 7 deferred. The `jp` keeps str_eval's frame where the
; `call str_eval` it replaces put it: still 6 B a level.
; T-states added per probed `(`: 132 (stk_room 122 + `jp c` 10).
sep_eval:
                call    stk_room
                jp      c,str_eval
                ret                         ; CF clear: decline, HL kept
; dev_cas -- the device name the "CAS:" tests compare against (dev_cmp's 0-terminated
; prefix: BLOAD, LOAD, RUN, SAVE, BSAVE, OPEN). Source: spec-bload-r.md §5. Read by
; absolute address only (`ld de,dev_cas`). (bload.asm until 2026-10-19, then past
; the $73E5 pin in basic/field.asm, then here.)
dev_cas:
                db      "CAS:",0
; --- str_snapshot_ro (D-CATCOPY, 2026-10-29): a READ-ONLY operand's snapshot --
; For a function that only READS its string arguments (INSTR): a SCALAR variable
; is used in place, an owned temp is kept (op 16), anything else -- an array
; element, a literal, RVDESC -- is copied as before. Measured on the VG-8020:
; `INSTR(T$," ")` with T$ 122 characters and 78 bytes free is 121 there and was
; Out of string space here; `INSTR(1,T$+" "," ")` the same with a concatenation
; (scratchpad/catcopy_measure.out). A scalar's slot cannot move while the next
; argument is evaluated: a new scalar is added AFTER the existing ones (only the
; arrays shift, which is why an element is still copied), and a GC rewrites the
; descriptor in place. Page 1, in the free pad in front of the $6CF3 pin (it
; first went at the end of basic/strvar.asm, which is in front of the $4EF8 pin,
; whose pad is 1 B: the overrun emptied pasmo's image). Callers: low region.
; eval_slhs (D-PRSTR2X) -- sited HERE, in front of the $6CF3 pin: eval's
; neighbourhood (basic/expr.asm) sits in front of the $4EF8 pin, whose pad is 1 B.
; `eval` for an expression whose FIRST operand, a string,
; the caller has already evaluated -- STRPTR = it, HL = the relop after it. Joins
; ev_logic exactly where its own string probe would: the sentinel, a [guard] for
; cl_str to drop, then the relational level and looser (`INKEY$="A" AND X` too).
eval_slhs:
                push    ix
                call    set_factyp2
                call    evl_slhs
                jp      eval_tail           ; basic/expr.asm: eval's own exit
evl_slhs:
                push    hl                  ; the cursor
                ld      h,1
                ex      (sp),hl             ; [sentinel]: ev_logic's, every level joins
                push    hl                  ; [guard], dropped by cl_str
                jp      cl_str

; --- inpc_cont / inpc_redo_p1 (D-INPUTCONT): INPUT's two re-reads ----------------
; Sited HERE, in main page 1's pad, because basic/input.asm is the low region.
; inpc_cont: the variable list wants more and the typed line ran out. The
; VG-8020 asks for the REST with `?? ` and goes on with the NEXT variable:
; `INPUT "P4";D,E,F` typed `1`, `2`, `3` on three lines is 1 2 3 there
; (scratchpad/inputcont_measure.out). HL = the program text at that variable.
inpc_cont:
                ld      a,'?'
                call    CHPUT
                call    inpc_print_q        ; `?? `
                push    hl
                call    inp_readline
                pop     hl
                jp      inpc_vloop
; inpc_redo_p1: ?Redo from start, then the WHOLE statement again -- its prompt
; included: the VG-8020 shows `P1? ` after the ?Redo where zerobas showed a bare
; `? `. SAVTXT is this statement's untouched start (exec_stmt captures it on
; entry), so re-executing it prints the prompt exactly as the first time. A bad
; field on a `??` line comes here too, and starts over from the first
; variable, as on the VG-8020. Stack: [varstart] over the return-free jp.
inpc_redo_p1:
                ld      hl,msg_redo
                call    print_msg           ; "?Redo from start" (CRLF emitted)
                pop     bc                  ; drop varstart
                ld      hl,(SAVTXT)
                jp      exec_stmt

;   in: STRPTR = the operand.  out: HL = STRPTR = the descriptor to use.
str_snapshot_ro:
                ld      hl,(STRPTR)
                ld      de,(VARTAB)
                or      a
                sbc     hl,de
                jp      c,str_snapshot_arg  ; below the scalars -> copy unless a temp
                ld      hl,(STRPTR)
                ld      de,(ARYTAB)
                or      a
                sbc     hl,de
                jp      nc,str_snapshot_arg ; an array element or above -> as before
                ld      hl,(STRPTR)         ; a scalar: use it where it is
                ret

; (oo_fail_syn, oo_fail_bfname, oo_fail_ifc, oo_fail_e and the LPT: / CRT: arms
; moved to sub2/filestmt.asm, D-P0CB slice C1, 2026-10-21. The CRT: arm used to
; run THROUGH the pin below on a `jr` bridge; nothing flows into it now, so the
; bridge is a plain pad.)
;
; --- ary_resolve_fast: apsub_close's engine call, a ONE-subscript read of an ----
; array that EXISTS answered here in main. 🐌 D-TRAPCOST round 3 (2026-11-05):
; the round trip through the sub-ROM tenant (aeng_resolve -> ary_resolve) cost
; ~3100 T per element access, the walk and the address ~500 T; two of them sit in
; `H(M)=H(M)+1`. Anything else -- another op, k subscripts, a negative or
; out-of-range subscript, an array not yet DIMmed (auto-DIM), a descriptor with a
; different ndim -- goes to ary_engine_call untouched, which raises or allocates
; exactly as before. The walk is ary_find's (sub/arrays.asm: [name0][name1][type]
; [ndim][stride:2][bounds][data], name0 0 = the end) and the address is
; aryr_loop_done's data + subscript * elsize (string 3, numeric = its type).
; Out: as ary_engine_call's OK exit -- ARY_ADDR, ARY_ERR 0, A 0, Z, CF clear.
ary_resolve_fast:
                ld      a,(ARY_NIDX)
                dec     a
                ld      hl,ARY_OP
                or      (hl)                ; Z iff RESOLVE (op 0) of ONE subscript
                jp      nz,ary_engine_call
                ld      hl,(ARY_IDXP)
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the subscript
                bit     7,d
                jp      nz,ary_engine_call  ; negative: the tenant's Illegal function call
                ld      bc,(ARY_KEY)        ; B = name0, C = name1 (aeng_resolve's load)
                ld      hl,(ARYTAB)
arf_lp:
                ld      a,(hl)
                or      a
                jp      z,ary_engine_call   ; not found: the tenant auto-DIMs it
                cp      b
                jr      nz,arf_skip
                inc     hl
                ld      a,(hl)
                inc     hl
                cp      c
                jr      nz,arf_back2
                ld      a,(ARY_TYPE)
                cp      (hl)
                jr      z,arf_found         ; HL = descriptor + 2
arf_back2:
                dec     hl
                dec     hl
arf_skip:
                push    de
                push    hl
                ld      de,4
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the cached stride
                pop     hl
                add     hl,de               ; the next descriptor
                pop     de
                jr      arf_lp
arf_found:
                inc     hl
                ld      a,(hl)              ; ndim
                dec     a
                jp      nz,ary_engine_call  ; k dimensions: the tenant's Subscript out of range
                inc     hl
                inc     hl
                inc     hl                  ; HL -> bounds[0], past the cached stride
                ld      a,(hl)
                inc     hl
                sub     e
                ld      a,(hl)
                inc     hl                  ; HL = data start
                sbc     a,d                 ; CF iff bound < subscript
                jp      c,ary_engine_call   ; over the bound: the tenant raises it
                ex      de,hl               ; HL = subscript, DE = data start
                ld      a,(ARY_TYPE)
                cp      1
                jr      nz,arf_num
                ld      b,h
                ld      c,l
                add     hl,hl
                add     hl,bc               ; a string element: [len][ptr:2]
                jr      arf_addr
arf_num:
                add     hl,hl
                rrca
                cp      1
                jr      nz,arf_num          ; 2 / 4 / 8 bytes: 1 / 2 / 3 doublings
arf_addr:
                add     hl,de
                ld      (ARY_ADDR),hl
                xor     a
                ld      (ARY_ERR),a         ; A 0, Z, CF clear: ary_engine_call's OK exit
                ret
; --- ev_f_keyed: ev_f for a NUMERIC name cl_opnd_lo has already keyed ------------
; (D-TRAPCOST round 5, basic/expr.asm). In: BC = key, IX = past the name,
; VARTYPE numeric. ev_f's own guard first (it leaves AS the factor on a refusal, so
; nothing may be pushed before it), then ev_f_var's tail: `(` -> an array element,
; else the scalar (check_vartype_num is moot: a string name never comes here).
ev_f_keyed:
                call    stk_guard           ; HL clobbered, BC kept
                push    ix
                pop     hl
                ld      a,(hl)
                cp      '('
                jp      z,ev_f_arr
                ld      a,(VARTYPE)
                jp      var_load_fac

; --- str_eval_keyed: str_eval for a STRING name cl_opnd_lo has already keyed -----
; (D-TRAPCOST round 5b). In: BC = key, HL = past the name. str_eval_one's own
; string-variable arm from just after ITS var_name_key (seo_keyed, basic/strvar.asm),
; then str_eval's `+` tail -- exactly what str_eval_ix would have done from the name.
str_eval_keyed:
                call    seo_keyed
                ret     nc
                jp      str_concat_tail

; moved here from basic/vars.asm (2026-11-05, D-TRAPCOST round 4: room in front of $4EF8)
; --- var_load_fac: BC=key, A=type -> FAC set, FACTYP=type, DE=int16 fast ----
; path (§9.4/§10.3 discipline: same sticky-FACTYP + flt_int_result contract
; ev_f_float uses for literals). An unset variable reads back as 0 (MSX auto-
; init). Clobbers A, B, C, D, E, H, L.
var_load_fac:
                push    af                  ; stash the target type across the call
                call    var_find_typed      ; BC,A -> CF/HL
                jr      c,vlf_found
                pop     af                  ; A = target type (unset -> zero value)
                ld      (FACTYP),a
                cp      2
                jp     z,vlf_unset_int
                ; lead byte 0 -> float zero, DE = 0: C4 (2026-10-03) shares expr.asm's
                ; ecpst_zero tail (`xor a / ld (FAC),a / jp ret_de0`) -- one jp below.
                ; 🔴 D-FACZERO DELIBERATELY DOES *NOT* CALL fac_zero_mantissa HERE,
                ; AND ITS OWN KNIFE IS WHY. K-FZ3 removed the call that used to sit
                ; on this line and moved ZERO rows -- including `z.unset` /
                ; `z.dunset`, added specifically to witness it. The reason is that
                ; `A!=B!` on an unset B! does not hand FAC's bytes to the store: it
                ; RE-PACKS through widen_rhs_operand + round_single_and_pack, whose
                ; own zero exit is already canonical. So the call was 3 bytes no row
                ; could defend, and this project does not ship guards like that.
                ; ⚠️ IT COMES BACK THE DAY A CONSUMER READS FAC WITHOUT RE-PACKING,
                ; and `MKS$`/`MKD$` are exactly that consumer -- see
                ; docs/spec-basic-faczero.md §5.
                jp      ecpst_zero
; D-DUPSPAN2: an ALIAS, not a second copy -- byte-identical to vptr_none,
; and POSITION-INDEPENDENT by tools/dupspan_indep.py (terminates, no
; escaping relative jump, not entered by fallthrough, same ROM region).
; The NAME and every call site survive; un-alias here for a distinct face.
; (vlf_unset_int = vptr_none: its equ is in basic/aliases-early.inc -- pasmo 0.5.3, D-PASMO053)
vlf_found:
                pop     af                  ; A = type (== the entry's own stored type)
                inc     hl
                inc     hl
                inc     hl                  ; HL -> value field (entry+3)
; vlf_value: A = type (2/4/8), HL = a value field -> FACTYP = A, DE = the int16
; (type 2) or FAC = the float + flt_to_int16's DE. ev_f_arr (arrays.asm) joins
; here with an array element's address (D-REREAD batch 6).
vlf_value:
                ld      (FACTYP),a
                cp      2
                jr      z,vlf_found_int
                ld      c,a                 ; C = byte count (4 single / 8 double)
                ld      b,0
                ld      de,FAC
                ldir                        ; HL = value field (source), DE = FAC
                jp      flt_to_int16        ; DE = int16 fast path (tail call)
vlf_found_int:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ret

; D-GICINIQ (2026-11-14): PROMOTED here from basic/trapstmt.asm (the low region) into
; this page-1 pin pad, to fund bios_gicini there. A statement handler: page 1 is
; always BASIC's when it runs, and ex_on / ex_ff_stmt reach it by `jp`.
; --- STRIG(n) ON | OFF | STOP -----------------------------------------------------
ex_strig_stmt:
                call    inc_skip_paren      ; past the STRIG selector byte; Z iff `(`
                jp      nz,trap_syntax
                call    inc_eval            ; DE = n; HL past the expression
                call    get_byte_arg        ; A = E = n (ERR 6 > int16, ERR 5 > 255/neg)
                cp      5                   ; triggers 0..4
                jp      nc,gb_illegal       ; STRIG(5..255) -> ERR 5
                add     a,ZTI_STRIG0
                call    tt_entry_paren      ; HL = the entry, DE = the cursor, A = the state
                push    de                  ; the exec-continue cursor
                ld      b,a
                cp      ZTS_ON
                jr      nz,tt_noseed        ; not enabling
                ld      a,(hl)
                and     ZTS_STATE_MASK
                cp      ZTS_ON              ; ZF=1 iff already ON -> not a transition
                jr      tt_flag
tt_noseed:      xor     a                   ; ZF = 1 -> do not seed
tt_flag:        push    af                  ; carry the decision across set_state
                ld      a,b                 ; A = the new state
                call    set_state           ; maintains the TRAPENA "# ON" count
                pop     af
                jr      z,tt_px
                set     6,(hl)              ; seed the edge shadow (ZTS_SHADOW)
tt_px:          jp      pop_exec

; D-GICINIQ (2026-11-14): ex_on_interval PROMOTED here from basic/trapstmt.asm as well --
; the switch-off builds needed 3 B more of the low region than ex_strig_stmt alone freed.
; Reached only from ex_on (basic/program.asm, page 1) by `jp c`.
    IF TRAPS_T5
; --- ON INTERVAL = <expr> GOSUB [<line>] -----------------------------------------
ex_on_interval:
                call    skip_eq             ; A = the next non-blank; Z iff `=`
                jp      nz,trap_syntax      ; `ON INTERVAL GOSUB 800` -> ERR 2
                inc     hl
                call    eval_addr           ; DE = n (checked address domain)
                call    check_fperr_only    ; outside -32768..65535 -> Overflow (ERR 6)
                ld      a,d
                or      e
                jp      z,gb_illegal        ; ON INTERVAL=0 -> Illegal function call
                ld      (ZINTVAL),de        ; the period...
                ld      (ZINTCNT),de        ; ...and RELOAD the live counter
                ld      de,ZTRAP+ZTI_INTERVAL*ZTRAP_ENTSZ+1
                jp      tt_eos_gosub        ; GOSUB [<line>], as ON STOP's (low region)
    ENDIF

; rl_inl_bios / rl_pin_bios -- the BIOS line reads' LINTTB marks (D-EDITDELBS, 2026-11-21), as the
; VG-8020's (docs/bios/PINLIN.md R-L-ABOVE / R-L-ENTERLT, scratchpad/XLIN3_run4.out), around
; read_line / read_line_col1; bil_go (basic/biosfnk.asm) calls them with page 1 = main ROM. INLIN /
; QINLIN first leave the row ABOVE the cursor's LINTTB $AF (row 1 has none): the line read starts on
; the call's own row even when the row above ran on into it; PINLIN does not. On Enter the line's
; last row -- the row above the cursor Enter left at column 1 of the next row (row 23 after the
; bottom row's scroll) -- gets $AF. The carry (CTRL+STOP / CTRL+C) and F ride through. BASIC's own
; reads (the prompt, INPUT, AUTO) call read_line directly, unchanged. In the $6CF3 pin's pad.
rl_inl_bios:
                ld      a,(CSRY)
                dec     a
                call    nz,rlb_mark         ; LINTTB[row - 1] := $AF
                call    read_line
                jr      rlb_enter
rlb_enter:
                ret     c                   ; CTRL+STOP / CTRL+C: bil_stop marks its own
                push    af
                ld      a,(CSRY)
                dec     a                   ; the line's last row
                call    rlb_mark
                pop     af
                ret
rlb_mark:                                   ; A = row (1-24): LINTTB[A] := $AF
                ld      hl,LINTTB-1
                add     a,l                 ; (LINTTB + 24 stays in its page)
                ld      l,a
                ld      (hl),$AF
                ret

; 📌 D-BASICINT PIN $6CF3 (2026-10-15): games (Harry Fox) drop BLOAD,R's return
; address and `jp $6CF3`, the reference's continuation, which then runs the rest
; of the statement exactly as a `ret` would (scratchpad/basicint_probe.out row
; `cont`). Ours is load_handoff's tail (basic/bload.asm lh_back). FIXED ADDRESS.
; --- ev_f_nonlet_far: a factor that is no letter, no literal token (D-MINUSNOT) --
; ev_f_nonlet's head, moved here, in front of the $6CF3 pin's pad, because the
; $4EF8 pin after ev_f leaves no room: `&` (D-AMPB) goes to evnl_amp as before;
; NOT is new; anything else returns to ev_f_nonlet's digit / missing-operand tail.
ev_f_nonlet_far:
                cp      '&'                 ; D-AMPB: `&B` stays TEXT in the line
                jp      z,evnl_amp          ; (str-engine.asm, the LOW region)
                cp      NOT_TOKEN
                jp      nz,evnl_digits
; NOT where an operand of another operator begins: `2*NOT 0`, `2+NOT 0=0`,
; `-NOT 0=1`. The VG-8020 takes NOT there as at an expression's start -- over a
; whole comparison-level expression -- and its result is the operand: -2, 2, 1
; (MEASURED, scratchpad/KOP_run1.out FX 53, FY 17-19). At an expression's start
; basic/expr.asm's cl_opnd_lo takes NOT and never gets here.
                inc     ix                  ; past NOT
                call    evnf_rel            ; DE / FAC = the comparison-level operand
                ld      a,(FACTYP)
                cp      2
                call    nz,fac_to_int_strict_reset ; -> int16 (Overflow deferred), FACTYP 2
                ld      a,e
                cpl
                ld      e,a
                ld      a,d
                cpl
                ld      d,a                 ; DE = ~DE, NOT's own complement
                ret

; the climber's entry at the relational level (expr.asm's ev_logic / ev_e shape: the
; caller's return address, THEN the sentinel, then the loop, which returns at it)
evnf_rel:
                ld      h,CL_REL-1          ; a relational and tighter join
                push    hl                  ; [sentinel]
                jp      cl_opnd_lo          ; NOT and a string comparison may begin it

; init_ceil -- init's text-ceiling choice (MOVED here from basic/interp.asm by D-FOREIGNBASIC step 1b, 2026-12-03:
; ERROR's pinned entry at $406F needed its 23 B in front of the READYR pin). The reasons are at its old site.
init_ceil:
                ld      hl,TXTMAX_NODISK
                ld      de,(HIMEM)
                ld      a,d
                cp      high TXTMAX
                jr      nc,bh_store         ; HIMEM not lowered: the diskless ceiling
                ld      hl,TXTMAX           ; a disk ROM lowered it: the disk ceiling
bh_store:
                ld      (TXTCEIL),hl        ; (`ld` leaves the flags: CF still says)
                jp      nc,bh_himem         ; NC: HIMEM := the ceiling
                ex      de,hl               ; C: keep the HIMEM the disk ROM lowered
                jp      bh_himem
; zb_frmevl -- FRMEVL ($4C64, basic/expr.asm) for code outside BASIC: HL = the text in; out: HL past the expression,
; the value in DAC typed by VALTYP ($F663 = FACTYP) in the reference's shapes -- a string: DAC+2 = its [len][address]
; descriptor, VALTYP 3 (only when the string IS the expression: anything after it but an end -- `"A"="B"` -- is the
; numeric path from the start, as ev_usr does); a number: ev_logic's FACTYP, an integer at DAC+2 with DAC+0..1 = 0, a
; float already the whole DAC (FAC is DAC, BCD). IX kept. Clobbers A, BC, DE. (D-FOREIGNBASIC step 1c, 2026-12-03)
zb_frmevl:
                push    ix
                push    hl
                pop     ix
                call    ev_sp               ; 🔴 D-FOREIGNBASIC step 3b: leading blanks skipped, as MS-BASIC's FRMEVL
                                            ; (NAME's `AS "B"`, COPY's `TO "B"`: the name after a blank was 13)
                or      a
                jp      z,zf_missop         ; nothing there: Missing operand, as MS-BASIC's FRMEVL
                cp      ':'                 ; (`KILL` alone: 24 on the CF-3300, kwsweep t8killdeletefile24)
                jp      z,zf_missop
                push    ix                  ; the expression's start
                call    str_eval_ix         ; CF = a string, HL past it
                jr      nc,zf_num
                push    hl
                pop     ix
                call    ev_sp               ; A = the byte after it
                ; 🔴 D-FOREIGNBASIC step 3b (2026-12-03): an OPERATOR after the string (GT_TOKEN $EE .. IDIV_TOKEN $FC:
                ; a comparison, arithmetic, logic) goes the numeric way; ANY other byte ends the expression, as
                ; MS-BASIC's FRMEVL stops there -- NAME's `AS` and COPY's `TO` follow a name. It took the string only
                ; before the end, ':', ',' or ')', and `"A" AS "B"` evaluated as a number: Type mismatch (namegate-).
                cp      GT_TOKEN
                jr      c,zf_str
                cp      IDIV_TOKEN + 1
                jr      c,zf_num            ; an operator: a comparison or the like -- the numeric way
zf_str:
                pop     af                  ; drop the start
                ld      de,(STRPTR)
                ld      (DAC+2),de          ; the descriptor's address
                ld      a,3
                ld      (FACTYP),a          ; VALTYP 3
                jr      zf_out
zf_num:
                pop     ix                  ; back to the start
                call    set_factyp2         ; as eval: ev_logic writes FACTYP only for a non-integer
                call    ev_logic            ; DE = the value, FACTYP its type
                call    factyp_is2          ; Z iff an integer
                jr      nz,zf_out           ; a float is already in DAC
                ld      hl,0
                ld      (DAC),hl
                ld      (DAC+2),de
zf_out:
                push    ix
                pop     hl                  ; HL past the expression
                pop     ix
                ret
; ev_dskf_body -- DSKF(d)'s evaluator side (MOVED here from basic/expr.asm ev_ff_dskf by D-FOREIGNBASIC step 2,
; 2026-12-03, for room). in: DE = the drive. out: DE = the free clusters, FACTYP 2.
ev_dskf_body:
                ; 🏗️ D-DSKFMOVE (Joost's ruling, 2026-09-17): THE BODY IS IN
                ; disk.rom AS `hk_dskf`. What is left here is the argument
                ; hand-off and the call. (Until D-FOREIGNBASIC step 2 the drive
                ; crossed in FAC and the verdict in DISKOP_STATUS, through
                ; chan_gate -- which clobbered DE, so the argument was staged in
                ; RAM first: D-DSKFDRV. It still crosses in RAM, at DAC+2.)
                ; ⚠️ IX AND IY ARE GUARDED around the call: the count's sector
                ; reads and the handler's CALLF clobber them, and the evaluator
                ; needs both back.
                ; 🏗️ D-FOREIGNBASIC step 2 (2026-12-03): H.DSKF IS CALLED AS MS-BASIC CALLS IT, so one disk ROM
                ; serves both BASICs: the drive EVALUATED in DAC+2 with VALTYP 2, the answer back in DAC
                ; (measured on the VG-8020: scratchpad/AE_fbhook1.out), and from a routine whose `call` word the
                ; handler drops (dskf_hook). D-DSKFSLOW: a deferred argument error counts nothing and calls no hook.
                ld      a,(FPERR)
                or      a
                jr      nz,edf_zero
                ld      (FAC+2),de          ; DAC+2 := the drive
                ld      hl,0
                ld      (FAC),hl
                call    set_factyp2         ; VALTYP 2
                push    ix
                push    iy
                call    dskf_hook           ; the handler returns past it, the count in DAC
                pop     iy
                pop     ix
                ld      de,(FAC+2)          ; DE = free cluster count
                ret
edf_zero:
                ld      de,0
                ret
dskf_hook:
                call    H_DSKF              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      gb_illegal          ; no disk ROM -> Illegal function call
                ; (The range rule -- 5 for a value that is not a byte, 62 for a byte that is no drive -- lives with the
                ; body in disk/kernel.asm hk_dskf, which raises it through ERROR since D-FOREIGNBASIC step 2.)
; --- D-FOREIGNCHAN move 1's helpers for ni_numitem (basic/vars.asm) ---
; ni_isdisk -- Z = the live INPUT channel is a DISK one (its byte source fat_io_seqbyte). Clobbers DE, HL.
ni_isdisk:
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                ret
; ni_take -- A = the device's next byte, RAW (no CR-LF rule: ni_numitem applies its own); CF = the end. A disk is
; H_CHIN op 1 (disk/fat.asm hk_chin), any other device its ARL_GETBYTE source. Clobbers BC, DE, HL.
ni_take:
                call    ni_isdisk
                jp      nz,arl_getbyte
                ld      a,1
                jp      din_call
; ni_peek -- A = the next byte, NOT consumed; CF = none. A disk: H_CHIN op 2 (din_peek, EOF's test). The tape's:
; take it, then hold it in cal_getbyte's own put-back (CAL_SAVE + CAL_NEEDFILL bit 7, D-INPQUOTE2); the next
; arl_getbyte returns it. Clobbers BC, DE, HL.
ni_peek:
                call    ni_isdisk
                ld      a,2
                jp      z,din_call
                call    arl_getbyte
                ret     c
                ld      (CAL_SAVE),a
                ld      hl,CAL_NEEDFILL
                set     7,(hl)              ; (ld / set leave CF clear)
                ret
; ni_put -- A = a data byte -> STRSCR (a full one is dropped, reading goes on).
ni_put:
                ld      c,a
                ld      hl,STRSCR
                ld      a,(hl)
                cp      STRMAX
                ret     nc
                inc     (hl)
                ld      e,(hl)
                ld      d,0
                add     hl,de
                ld      (hl),c
                ret
; zb_chrgtr -- CHRGTR ($4666, basic/vars.asm) for code outside BASIC: HL advanced past blanks to the next byte, A = it;
; Z = the statement's end (':' or 0), C = a digit '0'..'9' (the TH's contract). Clobbers nothing else.
; (D-FOREIGNBASIC step 3b, 2026-12-03)
zb_chrgtr:
                inc     hl
zc_lp:
                ld      a,(hl)
                cp      ' '
                jr      nz,zc_got
                inc     hl
                jr      zc_lp
zc_got:
                cp      ':'                 ; Z on ':'; NC from ':' up
                ret     nc
                or      a                   ; Z (and P/V, NC) on the end byte -- the VG-8020's F $44
                ret     z
                cp      '0'
                ccf                         ; C on '0'..'9' (F $23, the VG-8020's)
                ret
; zb_frestr -- FRESTR ($67D0, basic/cload.asm) for code outside BASIC: VALTYP ($F663) must be 3 (else Type mismatch,
; as the reference); DAC+2 = a string descriptor; if it is the top temporary (TEMPPT - 3, the published TEMPST stack)
; it is popped. out: HL = the descriptor. Clobbers A, DE. (D-FOREIGNBASIC step 1d, 2026-12-03)
zb_frestr:
                ld      a,(FACTYP)
                cp      3
                jp      nz,type_mismatch_error
                ld      hl,(TEMPPT)
                dec     hl
                dec     hl
                dec     hl                  ; HL = the top temporary's slot
                ld      de,(DAC+2)          ; DE = the descriptor
                or      a
                sbc     hl,de
                ex      de,hl               ; HL = the descriptor
                ret     nz                  ; not the top temporary: nothing to free
                ld      (TEMPPT),hl         ; popped: TEMPPT := its slot
                ret
; zb_error -- ERROR ($406F, basic/interp.asm) for code outside BASIC: the code comes in E (MS-BASIC's), raise_error
; takes A. Never returns.
zf_missop:
                ld      e,24                ; Missing operand (falls into zb_error)
zb_error:
                ld      a,e
                jp      raise_error

    IF BASICINT_PINS
                ds      $6CF3 - $, $00
basicint_6cf3:
                jp      lh_back
    ENDIF
; (the OPEN device and cassette arms -- oo_dev_open, oo_stamp_devtype,
; oo_hdr_tail, oo_dev_cas, oocas_* -- and oodv_notout: moved to
; sub2/filestmt.asm, D-P0CB slice C1, 2026-10-21)

; dev_cmp — case-insensitive compare of the string at (HL) against the
; 0-terminated device name at (DE). Match: Z, HL advanced past the prefix.
; Mismatch: NZ, HL unchanged. Clobbers A, C, DE.
dev_cmp:
                push    hl                  ; save the start for the mismatch restore
dcmp_lp:
                ld      a,(de)
                or      a
                jr      z,dcmp_hit          ; hit the 0 term -> full prefix matched
                ld      c,a                 ; expected (uppercase) char
                ld      a,(hl)
                call    upcase
                cp      c
                jr      nz,dcmp_miss
                inc     hl
                inc     de
                jr      dcmp_lp
dcmp_hit:
                pop     bc                  ; discard the saved start (keep advanced HL)
                xor     a                   ; Z set
                ret
dcmp_miss:
                pop     hl                  ; restore HL to the string start
                ld      a,1
                or      a                   ; NZ
                ret

; dev_lpt / dev_crt / dev_grp stay in main page 1 although only OPEN names
; them: sub2's fs_open hands their addresses to main's dev_cmp through p0cb,
; and dev_cmp reads (DE) with main's page 0 mapped (D-P0CB slice C1).

dev_lpt:        db      "LPT:",0
dev_crt:        db      "CRT:",0
dev_grp:        db      "GRP:",0

; --- fname_expr: a filename ARGUMENT is a string EXPRESSION ------------------
; D-FNEXPR (docs/spec-basic-fnexpr.md). Wherever the reference accepts a
; filename it accepts any string expression -- `OPEN A$ AS #1`,
; `OPEN A$+".DAT"`, `OPEN(A$)` -- and this tree accepted a LITERAL and nothing
; else, at every quote gate. Measured across seven verbs by D-FNARG/D-FNARG2:
; eight divergent rows against four green controls.
;
; 🎯 THE CHANGE SURFACE IS THE QUOTE GATES, NOT THE ELEVEN `parse_disk_fcb`
; CALL SITES THE RESIDUAL NAMED. `parse_disk_fcb` walks (HL) to a '"' and is
; already source-agnostic, so it needs NO second source and does not change --
; which matters, because basic/pdfcb-body.inc is included in three places
; byte-identically, one of them the sub-ROM tenant.
; 🎯 AND A STRING LITERAL IS ITSELF A STRING EXPRESSION, so `str_eval` serves
; both and there is no dual path: `OPEN"X.DAT"` and `OPEN A$` take one route.
;
;   in:  HL -> the filename argument (cursor as skip_spaces left it)
;   out: HL -> a staged, '"'-terminated copy of the name at STRSCR+1;
;        (FN_RESUME) = the text cursor just past the expression.
;        Does NOT return if the operand is not a string -> els_tc_common.
;   Clobbers A, BC, DE.
;
; ✅ THE NON-STRING FACE IS MEASURED NOW, AND D-FNEXPR'S PRESERVED ONE WAS
; WRONG (D-FNEXPR2, docs/spec-basic-fnexpr2.md §3). This header used to read
; "the reference may well answer `Type mismatch` ... but that is UNMEASURED, so
; today's face is preserved rather than guessed at." It was measured, and the
; guess it declined to make was the right one -- at SIX verbs at once, on the
; CF-3300, rows n.opennum/n.killnum/n.savenum/n.loadnum/n.bloadnum/n.filesnum:
;
;   OPEN 5 AS #1 / KILL 5 / SAVE 5 / LOAD 5 / BLOAD 5 / FILES 5  ->  Type mismatch
;
; 🎯 SO THE THREE FACES DO CONVERGE -- AND THAT IS A READING, NOT THE
; ASSUMPTION IT WOULD HAVE BEEN. zerobas answered a non-quote with three
; different things (`Syntax error` raised, `load error` printed-and-returned,
; and a whole DIRECTORY LISTING then a late `Syntax error`); the reference
; answers ONE thing at all six.
;
; 🔴 BUT "NON-STRING -> Type mismatch" IS NOT THE WHOLE RULE, AND THE ROW THAT
; SAYS SO IS `n.savediv` / `n.opendiv`: `SAVE 1/0` and `OPEN 1/0 AS #1` answer
; **Division by zero**, not Type mismatch. The reference EVALUATES the operand
; and the operand's OWN fault wins -- bit for bit the rule D-MISS-1 measured at
; the LET mirror (`A$=1/0` -> Division by zero, basic/missing.asm).
; 🎯 WHICH IS WHY THE EXIT BELOW IS `els_tc_common` AND NOT A NEW ROUTINE: that
; IS D-MISS-1's tail (eval the operand as numeric -> check_expr_errors, so its
; own fault aborts -> ERRMARK $DD means nothing parsed -> stmt_error -> else
; type_mismatch_error). A third entry point costs ZERO BYTES -- `els_typecheck`
; and `elas_typecheck` each pop their own saved word and fall into it, and this
; caller has none to pop, so it enters at the common label directly. The dead
; return address left on the stack is discarded by raise_error's own
; `ld sp,(SAVSTK)` unwind, which every exit from there takes.
;
; ⚠️ THE BARE FORM MOVES TOO, AND IS A DIVERGENCE THIS DOES NOT CLOSE. `SAVE` /
; `LOAD` / `BLOAD` with NO argument answer `Missing operand in 10` on the
; CF-3300 -- raised, with a line number. They answered a PRINTED `load error`
; here and they answer a RAISED `Syntax error` now: closer (it stops, it
; traps), still the wrong wording, because `Missing operand` is a message
; zerobas does not have. That is the SAME disposition D-MISS-1 recorded for the
; LET mirror `A$=`, and rows n.savebare/n.loadbare/n.bloadbare hold it DEFERRED
; rather than letting it read as agreement.
;
; ⚠️ STRSCR SECOND-TENANT ARGUMENT, stated because STRSCR is a single shared
; scratch (the MIDS_DEST-style claim). Its other tenant is `read_into_strscr`
; (INPUT# / LINE INPUT#, below in this file): a filename parse happens at a
; STATEMENT HEAD, `read_into_strscr` runs INSIDE an already-open INPUT#, so the
; two can never nest. Every caller here consumes the staged copy with
; `parse_disk_fcb` -- a pure walk into DISK_FCB_NAME -- before it touches the
; drive; `do_name`'s second operand is the one exception and carries its own
; argument at the site.
; ⚠️ AND THE SELF-OVERLAP IS BENIGN, not unconsidered: `OPEN INPUT$(2,#1) AS #1`
; has str_eval fill STRSCR itself, so RVDESC.ptr IS STRSCR+1 and the `ldir`
; below runs with HL == DE, copying each byte onto itself. A no-op, then the
; terminator is appended past the end as usual.
; 🔴 LEADING SPACES ARE THIS ROUTINE'S JOB, AND FOUR CALLERS FOUND THAT OUT THE
; HARD WAY. D-FNEXPR's five call sites each did `call skip_spaces` immediately
; before `call fname_expr`, so the contract "HL -> the filename argument" was
; satisfied by every caller and never stated. D-FNEXPR2's four new sites
; replaced gates that had BEEN that `skip_spaces` (`call skip_spaces` / `cp '"'`
; / `jp nz,load_error` / `inc hl`), and dropping the gate dropped the skip with
; it: `SAVE A$` handed `str_eval` a SPACE, which is not a string operand, and
; three rows read `<Type mismatch>` where the CF-3300 says `OK`.
; 🎯 AND THE 🟢 LITERAL CONTROLS WERE STRUCTURALLY BLIND TO IT. `SAVE"FC1.DAT"`
; has no space between the verb and the argument and a variable form cannot not
; have one -- so `f.savelit` was green in the same run that `f.savevar` was red,
; and the pair separated the two only by an accident of how each is spelled.
; Absorbing the skip HERE is both the fix and cheaper than four `call`s: the
; four sites that already did it (do_open, do_kill, do_name x2) drop theirs, so
; the contract is stated once, enforced once, and costs -9 B rather than +12.
; ⚠️ do_files keeps its own, and not out of caution: it READS the skipped byte
; to decide whether there is an argument at all.
; --- pdfcb_resume: parse_disk_fcb, then HL := FN_RESUME -------------------------
; 💰 D-PDFCBRESUME (2026-09-10): `call parse_disk_fcb` / `ld hl,(FN_RESUME)`
; stood at NINE sites (cload x2, files x5, save x2), all main page 1, 6 B each,
; against 3 for a call: 9 x 3 saved less this 7-byte body = 20 B of page 1 --
; found by the instruction-PAIR scan D-INCSKIP opened (clone_scout ranks label
; blocks and cannot see a pair), when D-KEYSTR left page 1 at 13 B. Every site
; resumes past the whole EXPRESSION rather than past a quote in the staging
; buffer (D-FNEXPR2), which is what the second instruction has always meant.
; Sited HERE and not in pdfcb-body.inc: that body is included in three places.
; Same contract as parse_disk_fcb (raises on a bad name; clobbers A,B,C,DE,HL).
pdfcb_resume:
                call    parse_disk_fcb
                ld      hl,(FN_RESUME)
                ret

; --- pdf_baddrive: a drive past B: -> ERR 62 `Bad drive name` (D-DRVNAME) -----
; parse_disk_fcb sent it to bl_load_error, and load_error PRINTS AND RETURNS --
; from inside the parser, so the caller carried on with the drive still at its
; default A: and `OPEN "Q:F.TXT" FOR OUTPUT` made the file on A:. The CF-3300
; raises 62 for C: .. H: and Q: (scratchpad/drvname_run.out) on OPEN, KILL, SAVE,
; FILES and RUN (t6enum_b8_zb.out); A:, a: and B: -- its phantom drive, which
; waits for a disk -- are not errors. The same fix D-FSPEC made for a malformed
; NAME (pdf_badname, 56), and bound per build the same way: sub/bload.asm keeps
; bl_load_error for BLOAD, whose answer is unmeasured.
; 🧭 THE BODY MOVED TO THE LOW REGION on 2026-09-28 (D-NEWARG), beside its
; sibling pdf_badname in basic/str-engine.asm: page 1 was where it first went
; because the low region had 2 B that day; D-CARVESEQ left the low region 6 B
; and page 1 2, and NEW's end-of-statement check needed page 1's.

fname_expr:
                call    skip_spaces         ; 🔴 D-FNEXPR2: **INSIDE**, and it was a
                                            ; defect that it was not. See the
                                            ; block above the label.
                call    str_eval            ; STRPTR -> [len][ptr]; HL past the expr
                jp      nc,els_tc_common    ; not a string -> D-MISS-1's measured
                                            ; tail: the operand's OWN fault wins,
                                            ; else ERR 13 `Type mismatch` (see the
                                            ; block above -- 0 B, it already ships)
                ld      (FN_RESUME),hl      ; where the statement resumes
                ld      hl,(STRPTR)
                ld      a,(hl)              ; A = length
                call    pu_deref_body       ; HL = body address (A preserved)
                ld      de,STRSCR+1
                ld      c,a
                ld      b,0
                or      a
                jr      z,fnx_term          ; empty name: BC=0 would ldir 65536
                ldir
fnx_term:
                ld      a,'"'
                ld      (de),a              ; parse_disk_fcb terminates on '"'
                ld      hl,STRSCR+1
                ret

; oo_parse_reclen — parse an optional "LEN = expr" record-size clause at (HL).
; LEN is the $FF $92 function token; '=' is EQ_TOKEN. Absent -> DE = 256 (the
; historical fixed record length), Cy = 0. Present -> DE = the evaluated record
; length, validated to ANY value in 1..256; an out-of-range value returns Cy = 1,
; which the caller raises as ILLEGAL FUNCTION CALL (D-RECLEN2: measured ERR 5 on
; the CF-3300 for LEN=0/257/512, where this used to answer Syntax error).
; 🔴 THIS HEADER SAID "validated to a power of two" AND CALLED THAT RULE
; LOAD-BEARING UNTIL 2026-09-09, WHILE ITS OWN BODY TWENTY LINES BELOW SAID THE
; OPPOSITE -- "✅ THE DOMAIN IS 1..256, AS THE REFERENCE'S IS (D-RECLENFIX,
; 2026-09-06)". All three prerequisites the old text named have landed: D-MULREC
; (mul_reclen was a shift), D-STRADDLE (put/get can span two sectors) and
; D-RECLENFIX (the validator itself). A header and its body disagreeing on the
; load-bearing rule is the shape that gets a reader to "optimise" against a
; restriction the code no longer has [[a-fix-falsifies-the-justification-beside-it]].
; Clobbers A,BC,DE,HL.
oo_parse_reclen:
                call    skip_spaces
                cp      PEEK_PREFIX         ; $FF function-token prefix?
                jr      nz,opr_default
                inc     hl
                ld      a,(hl)
                cp      LEN_TOKEN           ; $92 = LEN
                jr      z,opr_have
                dec     hl                  ; not LEN -> restore cursor to the $FF
opr_default:
                ld      de,256              ; no LEN= -> default record length
                or      a                   ; Cy = 0
                ret
opr_have:
                rst    $10                ; past $92
                ; D-RECLENERR (2026-10-07): the CF-3300 answers a bare `LEN` with
                ; Syntax error (2) and `LEN="A"` with Type mismatch (13); both
                ; reached the range test here and read Illegal function call (5)
                ; (scratchpad/t6enum_b8_zb_1006.out). Only the RANGE is 5.
                cp      EQ_TOKEN            ; '='
                jp      nz,stmt_error        ; no `=`: 2
                inc     hl
                call    eval_int16_checked  ; DE = record length; a string is 13
                ld      a,d
                or      a
                jr      z,opr_lowbyte       ; D=0 -> reclen 1..255
                ; D != 0: the only legal value is exactly 256 (D=1, E=0).
                dec     a
                jr      nz,opr_bad          ; D>=2 -> > 512
                ld      a,e
                or      a
                jr      nz,opr_bad          ; D=1,E!=0 -> > 256
                ld      de,256              ; reclen = 256 (2 records / sector)
                or      a                   ; Cy = 0
                ret
opr_lowbyte:
                ld      a,e
                or      a                   ; also clears Cy for the accept below
                jr      z,opr_bad           ; reclen 0 invalid
                ; ✅ THE DOMAIN IS 1..256, AS THE REFERENCE'S IS (D-RECLENFIX,
                ; 2026-09-06). A power-of-two rule stood here and was
                ; load-bearing for exactly as long as the engine could not
                ; straddle a sector: `fat_rand_put`'s overlay was ONE `ldir` into
                ; `FWBUF + GP_WITHIN`, so record 6 at r=100 (within=500) wrote 88
                ; bytes PAST the 512-byte buffer, and two PUTs at LEN=100
                ; including record 6 killed the program.
                ; 🔴 IT TOOK THREE FIXES, NOT ONE, AND D-RECLEN2 SHIPPED THE
                ; DROP ALONE IN 2026-08-30 AND HAD TO REVERT IT:
                ;   * `mul_reclen` was a SHIFT (HL * 2^floor(log2 r)) -- D-MULREC;
                ;   * `fat_rand_put`/`fat_rand_get` could not span two sectors --
                ;     D-STRADDLE, witnessed by tests/test_rand_straddle.py, which
                ;     builds the expected sector image INDEPENDENTLY and guards
                ;     the bytes above FWBUF+512;
                ;   * only then this.
                ; ⚠️ AND THE ROWS THAT "PROVED IT SAFE" IN AUGUST WERE BLIND TWICE:
                ; the shift put record 6 at within=320 so it never straddled, and
                ; a round-trip cannot see a wrong offset because PUT and GET share
                ; it. Neither blindness is fixable by adding emulator rows of the
                ; same shape, which is why the witness is a HOST test.
                ret                         ; Cy = 0 from the `or a` above
opr_bad:
                scf
                ret

; --- LINE: disambiguate LINE INPUT (file/console) from graphics LINE (G3) ------
; Runtime disambiguation (docs/spec-basic-graphics-g3.md §7, measured §11.1): after
; the LINE token, an INPUT token ($85) means LINE INPUT; anything else — the graphics
; forms all begin with '(' ($28), '-' ($F2) or STEP ($DC) — is a graphics LINE.
ex_line:
                rst    $10                ; HL -> bytes after the LINE token
                cp      INPUT_TOKEN         ; LINE must be followed by INPUT ...
                jp      nz,ex_line_gfx      ; repack: else it's a graphics LINE (graphics.asm)
                inc     hl                  ; HL -> after INPUT
                ld      a,1                 ; read mode = LINE (stop at CR only)
                jr      input_common

; --- INPUT #n, A$  (file form only) ----------------------------------------
ex_input:
                inc     hl                  ; HL -> bytes after the INPUT token
                xor     a                   ; read mode = field (stop at ',' or CR)
input_common:
                ld      (FCH_RDMODE),a
                call    skip_spaces
                cp      '#'                 ; file form (#n) vs the console form
                jp      nz,input_console    ; repack: console INPUT / LINE INPUT (basic/input.asm)
                inc     hl
                ; §5.7 gaps: a mid-statement FP error in the channel-number
                ; expression must abort the RUN here, before the field is read,
                ; matching the reference's abort-before-read ordering (was:
                ; swallowed, then either surfaced late via the post-read
                ; check_expr_errors — the arrays-4c `INPUT#1+0*(1/0)` divzero
                ; ordering fix — or, for an OUT-OF-RANGE channel like
                ; `INPUT#99999*99999`, never raised at all and derailed to "load
                ; error", gap 1). eval_chan (float-arith.asm) = eval + numeric-
                ; channel int coercion (out-of-range -> Overflow) + check_fperr_
                ; only (deferred Division-by-zero). A TMISMATCH channel (INPUT#A$)
                ; still derails through fch_valid to "load error" (coercion skipped
                ; on a hard-zeroed type mismatch) -- that ordering is untouched.
                call    eval_chan
                call    fch_check           ; D-BADFNUM: D!=0 -> ERR 5, 0 -> ERR 59,
                                            ; > MAXF -> ERR 52. Was `jp nc,load_error`,
                                            ; one untrappable message for all three
                ; classify the channel by FCH_MODES[ch] WITHOUT fch_select (a cassette
                ; channel owns no fat.asm ctx — selecting it would LDIR garbage over
                ; the globals). CAS_IN reads via cas_in_getbyte; a disk channel keeps
                ; the fch_select + mode==1 path. read_into_strscr sources bytes
                ; through the ARL_GETBYTE vector, set here per channel type.
                ; D-NOTOPEN (docs/spec-basic-chan-notopen-err59.md): this arm serves
                ; INPUT# *and* LINE INPUT# (both reach input_common), and it used to
                ; hand-inline fch_mode_class's array read while OMITTING its `or a`
                ; -- so a NOT-OPEN channel (mode 0) went on to fch_select the closed
                ; slot and then failed the `cp 1` below into `load_error`, which
                ; PRINTS AND CONTINUES. The CF-3300 raises a trappable ERR 59, as
                ; zerobas's own LOF(1) on the same closed channel already does.
                ; Contract as at the PRINT# site: E preserved (needed by the
                ; fch_select below), A/HL clobbered under the existing push/pop, D
                ; no longer zeroed and not read before `ld de,fat_io_getbyte`.
                push    hl                  ; guard text cursor
                call    fch_mode_class      ; A = FCH_MODES[ch]; ERR 59 if not open
                cp      CAS_IN_MODE         ; (text cursor still pushed)
                jr      z,inp_setsrc        ; cassette: A = CAS_IN_MODE already, and
                                            ; NO fch_select (see above)
                call    fch_select_e        ; make channel e live; A = its mode
                ; D-CHDIR (2026-10-06): as PRINT#'s -- 61 on a RANDOM channel, 52
                ; on one open FOR OUTPUT / APPEND, both trappable on the CF-3300
                ; (scratchpad/chdir_run.out); load_error printed and went on.
                ; The cursor STAYS PUSHED across both raises, as at PRINT#'s:
                ; raise_error resets SP from SAVSTK and reads no HL (D-REREAD b10).
                cp      4
                jp      z,sid_badmode
                dec     a                   ; a channel must be open for INPUT (1);
                jp      nz,err_badfnum_raise ; A = 0 still means "disk" to arl_set_src
                ; D-CASINP: the two-way source choice moved to arl_set_src
                ; (basic/input.asm) so INPUT$ can make it too. -11 B here.
inp_setsrc:                                 ; (both arms arrive with the cursor pushed)
                call    arl_set_src         ; A = the mode (1 disk / CAS_IN_MODE tape)
                pop     hl
inp_readvar:
                call    req_comma           ; D-NGRAM17
                call    rl_vst              ; D-NGRAM: a variable name must follow, then
                                            ; var_str_type (D-REREAD-EDGES)
                ; 🔴 D-INPNUM (2026-09-29): a NUMERIC target was Type mismatch here for
                ; every value -- `PRINT #1,5` read back with `INPUT #1,X` is 5 on the
                ; CF-3300 (scratchpad/inpnum_run.out). input.asm's inp_numitem reads
                ; it; LINE INPUT # comes straight back to inp_str from there.
                ; (rl_vst above: CF = the name is a string ('$'/DEFSTR))
                jp      nc,inp_numitem
inp_str:
                call    str_target_parse    ; string-var target: type-check, parse,
                                            ; raise -- D-NGRAM9
                ; D-LVFIX (docs/spec-basic-lvsites.md §4.2): the target is any
                ; string variable REFERENCE, array element included -- measured
                ; on the CF-3300 (docs/lvsites-msx1-characterization.md, f.ary).
                ; This is byte for byte the edit D-ARYLV made at inpc_vstr, and
                ; needs no ARYTAB-delta correction (§5.5): read_into_strscr calls
                ; only arl_getbyte, which allocates no variable.
                                            ; mapped, so this yields the
                                            ; reference's own `Subscript out of
                                            ; range`, not `Syntax error`
                push    hl                  ; guard the BASIC text cursor
                push    bc                  ; guard the variable key across the read
                call    inp_strread         ; fill STRSCR [len][bytes] from the file
                call    c,seq_end           ; the end: a failed read raises its code,
                                            ; nothing read raises 55 (D-SEQEOF R3)
inp_got:
                pop     bc
                call    tgt_store_str       ; scalar key OR element address
                pop     hl
inp_tail:                                   ; D-INPNUM: the numeric item rejoins here
                ; arrays slice-4c (§7.3) follow-up, same disposition as
                ; console/LINE INPUT's own checks (basic/input.asm): a
                ; scalar-CHAIN OOM here sets FPERR but does not itself abort.
                ; SP is at statement level (the guard words above are both
                ; popped) -- check_expr_errors (interp.asm) is the SP-clean-
                ; site variant. The channel-number expression's own FPERR is
                ; now caught earlier, before the field read (the FPERR-only
                ; check right after `call eval` above) -- this call only
                ; catches a post-read scalar-chain OOM from str_set_key plus a
                ; TMISMATCH from that same store (the latter always 0 here in
                ; practice: str_set_key's own D-2 path handles a bad source
                ; descriptor before it would reach here).
                call    check_expr_errors
                ; --- D-INPLIST: `INPUT #n` TAKES A LIST OF TARGETS ------------
                ; `INPUT#1,A$,B$` over a `HI,LO` file reads `HILO` on the
                ; CF-3300 and was `Syntax error` here, because this site parsed
                ; exactly ONE target and fell into `jp exec_stmt` -- the leftover
                ; `,` was what errored (docs/spec-basic-lvsites.md, row f.mixctl,
                ; carried DEFERRED in lvfix-acceptance until now).
                ;
                ; 🎯 THE LOOP IS THE ROUTINE ITSELF. inp_readvar already opens by
                ; requiring the separator -- it was written for the comma between
                ; the CHANNEL NUMBER and the first target -- and a comma between
                ; two targets is the same byte in the same place. So the tail
                ; tests for one and re-enters at the top, which consumes it and
                ; parses the next reference with the identical tgt_parse /
                ; read_into_strscr / tgt_store_str path. No second parser, and no
                ; state to carry: the channel was selected before this routine was
                ; entered and each pass simply reads the next field.
                ;
                ; SP is at statement level here (both guard words are popped
                ; above), which is the same depth inp_readvar was first entered
                ; at, so the abort contracts of every callee still hold on the
                ; second and later passes. check_expr_errors returns with HL
                ; untouched on the OK path (interp.asm: `ld a,(FPERR)`/`or a`/
                ; `ret`), so the cursor this test reads is the one tgt_store_str
                ; left. ⚠️ Numeric `INPUT #n` is still rejected at the top of the
                ; loop, exactly as it was for a single target -- this widens the
                ; COUNT of targets, not their type.
                call    skip_comma
                jr      z,inp_readvar       ; another target -> round again
                jp      exec_stmt

; read_into_strscr — read bytes from the open channel into the STRSCR descriptor
; ([len][bytes]) until the mode's delimiter or EOF. FCH_RDMODE: 0 = field (stop at
; ',' or CR), 1 = line (stop at CR). LF bytes are ignored; CR ends the read. A byte
; past STRMAX is dropped (input keeps consuming to the delimiter). All loop state
; is in RAM — the byte source is a CALLF / CALSLT, which clobbers every register.
read_into_strscr:
                xor     a
                ld      (IN_RDLEN),a
                ; 🔴 D-INPQUOTE (2026-09-30): STRSCR's length byte is the QUOTE STATE
                ; while the field is read -- 0 none, `"` inside a quoted field, `,`
                ; past its closing quote -- because every exit (ris_done =
                ; sidr_done) rewrites it with the length. FCH_RDMODE could not
                ; carry it: the statement sets that ONCE and reads it again per
                ; variable, so `INPUT #1,A$,N` would have inherited the state.
                ld      (STRSCR),a
ris_lp:
                call    arl_getbyte         ; byte source vector: fat_io_seqbyte (disk:
                                            ; H_CHIN into disk.rom since S10.C) or
                                            ; cas_in_getbyte (CAS: input), set by
                                            ; arl_set_src per channel type
                jp     c,ris_done          ; EOF -> stop
                ; (🔁 D-FOREIGNCHAN 2026-12-03: a FILE's field -- tape or disk -- is ni_stritem's, below;
                ; this reader serves the console's fields and every LINE INPUT. The tape's open-quote
                ; arm that lived here -- CR and LF are data inside a quote, scratchpad/
                ; inpquote_cas_run.out qopen -- is ni_stritem's quoted loop now.)
                cp      $0A                 ; an LF -- ignored in a FIELD, but
                jr      z,ris_lf            ; see ris_lf for LINE INPUT # from disk
ris_notlf:
                cp      $0D                 ; CR ends the line / field
                jp     z,ris_done
                ld      c,a                 ; C = candidate data byte
                ld      a,(STRSCR)
                or      a
                jr      nz,ris_quoted       ; D-INPQUOTE: inside or past the quotes
                ld      a,(FCH_RDMODE)
                or      a
                jr      nz,ris_keep         ; line mode keeps everything (but CR/LF)
                ; (D-INPNUM's numeric mode lived here for a day and is gone: a
                ; numeric item's rules need a PEEK -- `" 1  2 "` leaves "2 " for
                ; the next read -- and only the seqio tenant has one; D-CHANSWITCH.)
                ld      a,c
                cp      ','                 ; field mode stops at a comma
                jp     z,ris_done
                ; 🔴 D-INPSTR (2026-09-29): a field's LEADING blanks are not data --
                ; `INPUT #1,A$` of " 5 " (what PRINT #1,5 writes) is "5 " on the
                ; CF-3300 and `INPUT A$` typed "  AB" is "AB" on the VG-8020; trailing
                ; and embedded blanks stay (scratchpad/inpstr_run.out). Console and
                ; file share this field reader, so one test serves both.
                cp      ' '
                jr      nz,ris_nb
                ld      a,(IN_RDLEN)
                or      a
                jr      z,ris_lp            ; a blank before the field's first byte
ris_nb:
                ; D-INPQUOTE: a `"` as the field's FIRST byte (leading blanks
                ; already shed) opens a quoted field: file and console alike, `"A,B"`
                ; is A,B and `"  AB  "` keeps its blanks, on both references
                ; (scratchpad/inpstr_run.out). Anywhere else a quote is data.
                ld      a,c
                cp      '"'
                jr      nz,ris_keep
                ld      a,(IN_RDLEN)
                or      a
                ld      a,c                 ; the state IS the awaited byte: `"`
                jr      z,ris_setq
ris_keep:
                ld      a,(IN_RDLEN)
                cp      STRMAX
                jr      nc,ris_lp           ; full -> drop, keep consuming to delim
                ld      e,a
                ld      d,0
                ld      hl,STRSCR+1
                add     hl,de               ; HL -> STRSCR+1+len
                ld      (hl),c              ; store the byte
                ld      hl,IN_RDLEN
                inc     (hl)                ; D-PEEPHOLE: -3 B (7 B -> 4 B)
                jr      ris_lp
; ris_quoted -- A = the quote state (the byte awaited), C = the byte read. Inside
; the quotes every byte but `"` is data, commas included; the closing quote
; switches to `,`, and past it a blank is skipped and anything else is ?Redo
; (the console's rule -- the only field this reader still reads). CR and EOF already ended the read.
ris_quoted:
                cp      c
                jr      z,ris_qhit
                cp      '"'
                jr      z,ris_keep          ; inside: data
                ; past the closing quote, and not the comma. 🎯 D-INPQUOTE2
                ; (2026-11-05): TYPED AT THE CONSOLE, ANYTHING BUT A BLANK IS
                ; `?Redo from start` on the VG-8020 -- `"AB"CD`, `"AB" CD`, `"AB""`
                ; -- while `"AB"  ` and `"AB" ,CD` read AB
                ; (scratchpad/inpquote_console.out). A disk file never comes here
                ; (H_CHIN op 5, disk.rom din_str); a cassette keeps dropping it.
                ld      a,c
                cp      ' '
                jr      z,ris_lp
                ; Only the console reaches here since D-FOREIGNCHAN (2026-12-03): a tape field's
                ; put-back of this byte (D-INPQUOTE2, `"AB"CD` leaves CD on the VG-8020) is
                ; ni_stritem's tail -- the same rule as the disk's.
                pop     af                  ; our return: both console callers hold
                jp      inpc_redo3          ; [varstart][textcur][key] -> ?Redo
ris_qhit:
                cp      ','
                jp      z,ris_done          ; past it, the comma ends the field
                ld      a,','               ; the closing quote: now await the comma
ris_setq:
                ld      (STRSCR),a
                jp      ris_lp              ; (`jp`: D-INPLF's ris_lf, +1 B)
; 🔴 D-INPLF (2026-11-06): LINE INPUT # from a DISK channel KEEPS a lone LF in
; the line, as the CF-3300 does (`A<LF>B` -> 3 characters; `<LF>AB` -> 3; the LF
; of a CR LF pair is still swallowed by disk.rom's reader, hk_chin's R2 --
; scratchpad/inplf_grid2.out cases 15-19); this dropped every LF. A FIELD drops
; it on both (case 11). Tape keeps the old rule: its byte source has no CR LF
; pairing, and keeping the LF there would start every line with one (unmeasured).
; ⚠️ SITED AFTER AN UNCONDITIONAL JUMP: its first cut sat in front of ris_keep, and
; the quote arm's `jr z,ris_setq` FELL INTO it -- LINE INPUT # from tape lost its
; quotes (castail-acceptance cas2-open: `10 PRINTZQ9`).
ris_lf:
                ld      c,a                 ; C = $0A
                ld      a,(FCH_RDMODE)
                or      a
                jp      z,ris_lp            ; a field: ignored
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                jp      nz,ris_lp           ; not the disk reader: ignored
                jr      ris_keep            ; C = $0A, kept

; D-DUPSPAN2: an ALIAS, not a second copy -- byte-identical to sidr_done,
; and POSITION-INDEPENDENT by tools/dupspan_indep.py (terminates, no
; escaping relative jump, not entered by fallthrough, same ROM region).
; The NAME and every call site survive; un-alias here for a distinct face.
ris_done        equ     sidr_done

; --- ni_stritem: ONE STRING INPUT # field into STRSCR = [len][bytes] -- every device's rules ----------------------
; 🔁 D-FOREIGNCHAN move 1 step 3 (2026-12-03): disk.rom's din_str (D-INPQUOTE2, measured on the CF-3300:
; scratchpad/inpquote_run.out) moved here, and the tape's read_into_strscr arms measured on the VG-8020
; (scratchpad/inpquote_cas_run.out) turned out to be the same rules: leading blanks and LFs are shed; an unquoted
; field ends at a comma (taken) or a CR (taken with its LF), an LF in it is dropped; a `"` as the first byte opens
; a quoted field, inside which every byte is data, CR and LF too, until the closing `"`; after it the blanks are
; eaten and ONE comma, or ONE CR with its LF -- any other byte (`"AB"CD`) is the NEXT read's and stays
; (ni_numitem's tail, basic/vars.asm). out: CF set when the file ended (seq_end makes that 55 only when nothing
; was read). Byte source: ni_take / ni_peek.
ni_stritem:
                xor     a
                ld      (STRSCR),a
nst_lead:
                call    ni_peek
                ret     c                   ; the end before any byte
                cp      ' '
                jr      z,nst_skip
                cp      $0A
                jr      z,nst_skip
                cp      '"'
                jr      nz,nst_body
                call    ni_take             ; the opening quote
nst_quoted:
                call    ni_take
                ret     c                   ; an unclosed quote: to the end, line ends included
                cp      '"'
                jp      z,nnm_tail          ; closed: what may follow it
                call    ni_put
                jr      nst_quoted
nst_skip:
                call    ni_take
                jr      nst_lead
nst_body:
                call    ni_take
                ret     c
                cp      ','
                ret     z                   ; the comma ends the field (Z: CF clear)
                cp      $0D
                jp      z,nnm_crlf          ; a CR ends it, with an LF after it
                cp      $0A
                call    nz,ni_put           ; an LF is dropped
                jr      nst_body

; --- CLOSE [#n]: zerobas-sub2 page 0 since D-P0CB slice C1 (2026-10-21) -----
; ex_close is fs_close in sub2/filestmt.asm (dc_finish, an alias of ed_done,
; went with it: its `jp exec_stmt` is the continuation the tenant hands back).
; fch_check_d / fch_check_nz / fch_do_close_ch / fch_close_all stay here.

; init_filechan — cold-start the file-channel state: no channel open, PRINT to
; screen, the multi-channel table empty, and MAXFILES = 1 (the observed default:
; OPEN #1 works with no MAXFILES on the real CF-3300). Called from `init` before
; the banner is printed.
init_filechan:
                xor     a                   ; (no FCH_MODE store since 2026-10-19:
                ld      (PRDEST),a          ; OPEN writes it before its only reads)
                ld      (PRDEV),a           ; default PRINT# sink = disk file
                ; 🔴 D-LPTVERB: THE PRINTER COLUMN MUST BE COLD-STARTED, and the
                ; CONTROL row is what caught this. LPTPOS is plain RAM, so at
                ; power-on it holds garbage; `repl`'s R-LP16 flush fires whenever it
                ; is non-zero, so an uninitialised cell made the machine emit a
                ; spurious CR/LF to the printer on the FIRST prompt. Every printer
                ; log then read `\r\n` + the expected bytes -- including `lpr-ctl`,
                ; which exercises only OPEN"LPT:" and no new code at all. That is
                ; exactly why that control exists: the defect was in this slice's
                ; new code and showed up on a row that is not about its subject.
                ld      (LPTPOS),a          ; printer head at column 0
                ld      (FCH_ACTIVE),a      ; no channel live in the engine globals
                ; 🗑️ S10.C (2026-10-15): ARL_GETBYTE IS NO LONGER DEFAULTED HERE.
                ; It was seeded with main's fat_io_getbyte (D2), which left with
                ; the resident fatio-body.inc -- and the seed was already dead: every
                ; reader sets the vector itself before its first byte (input_common
                ; and INPUT$ through arl_set_src, the console through inp_readline /
                ; chget_getbyte, LOAD / MERGE through dsk_ascii_drive /
                ; cas_ascii_drive). Checked at every `arl_getbyte` caller, 2026-10-15.
                ; clear the per-channel mode array [0..FCH_CEIL].
                ld      hl,FCH_MODES
                ld      b,FCH_CEIL+1
ifc_zero:
                ld      (hl),a
                inc     hl
                djnz    ifc_zero
                ld      a,1
                ld      (MAXF),a            ; default ceiling = 1 (#1 always usable)
                ret                         ; (D-FLDDESC: was `jp fld_init_g`, the
                                            ; FIELD table's reset; there is no table)

; ===========================================================================
; Channel manager (Phase 2 MAXFILES) — the multi-channel substrate that retires
; the single-channel limit, WITHOUT touching the oracle-validated fat.asm engine.
;
; 🏗️ S10.E (2026-10-19): THERE IS NO SWITCH ANY MORE. What follows the next
; paragraph's first sentence is the design S10.B-S10.E dismantled: every disk
; channel is an MSX-DOS FCB in its own DSK_ENGTAB row, owned by disk.rom from
; OPEN, its record the block's +9; LOF / LOC read that FCB through H_CHIN ops
; 6 / 8. So "making a channel live" is FCH_ACTIVE := ch (the cell disk.rom's
; hooks find the row by) -- fch_select below, which hands back the mode in A
; -- and nothing is saved or loaded. (Its FCH_MODE mirror store went too,
; 2026-10-19: the three statement drivers that re-read it take A.)
; 📜 HISTORY: fat.asm kept ONE global set of streaming state (FSECTOR_BUF +
; FCH_STATE0..). Each open channel owned a context block (FCH_CTX[ch] =
; [state:FCH_STATESZ][512]) holding a saved copy; the globals always held the
; "active" channel's LIVE state. A write-back cache: FCH_ACTIVE named the live
; channel; switching to a different channel SAVED the globals to the old
; channel's ctx and LOADED the new one's. FCH_MODE/FCH_NUM mirrored the active
; channel so the read/write/PRINT# code (which read those + the globals) worked
; unchanged.
;
; Register discipline: fch_select is a store and a table read -- A and HL
; clobbered, BC / DE / IX / IY kept, no CALSLT. Statement callers still guard
; their HL text cursor.
; ===========================================================================

; fch_ctx_addr — HL = base of channel A's context block (A = 1..FCH_CEIL).
;
; D-FCH §3.2 (repack): the table is no longer AT a fixed address. 🔁 D-BOOTCELLS
; (2026-11-24): it is MS-BASIC's file area, ABOVE the string pool: FILTAB = MEMSIZ
; + 2, MEMSIZ = min(HIMEM,TXTCEIL) - (MAXF+1)*FCH_CTXSZ - 2, and FCB #A =
;   FILTAB + 2*(MAXF+1) + A*FCH_BLKSZ
; and this routine asks the string-heap tenant for it (op 18, sh_chan_addr).
;
; ⚠️ SITED SUB-SIDE FOR THE S-FCH-1 REASON, MEASURED NOT GUESSED: the callee
; chain it needs (strheap_varceil -> strheap_floor -> strheap_ceiling) was
; ALREADY sub-ROM, so a resident copy of the arithmetic would have bought
; nothing and cost real page-1 bytes. Resident, this is the same three stores
; and a call the old stride loop was.
; ⚠️ IX: call_strheap is a CALSLT, so every caller guards IX itself if it needs
; it (ev_ff_varptrch does; S10.E retired fch_save_active / fch_load_ctx, whose
; guard sat in fch_select). Any NEW caller must be checked against that contract.
; Clobbers A, BC, DE, IX.
fch_ctx_addr:
                ld      l,a                 ; blk+0 = the channel number (1-based)
                ld      a,18
                jp      sh_go               ; op 18: HL = the channel block address

; REFILL (D-WSZERO S16, 2026-10-16): moved here from basic/program.asm, whole and
; self-contained (entered only by label), to refill bytes the stack parameter
; block freed in front of the $73AC pin -- tools/pin_plan.py's exact fill.
; --- le_call / le_call_op: the lineedit tenant's call sequence (D-NGRAM3) ----
; Five sites drove SUBROM_IDX_LINEEDIT with the identical 14 B run --
;     ld ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LINEEDIT
;     call subrom_call / jp c,subrom_absent_error / ld a,(LE_STATUS) / or a
; -- LIST (list.asm), the line STORE, DELETE, RENUM and AUTO (this file). 70 B in
; all; one 15 B body plus five 3 B calls is 30 B. (Since D-P0CB, 2026-10-24,
; DELETE / RENUM / AUTO call it from zerobas-sub2 -- sub2/pgmedit.asm, through
; p0cb, as p0_le_call_op -- so two main sites remain: LIST and the store.)
; 🎯 AND FOUR OF THE FIVE SET LE_OP IMMEDIATELY BEFORE IT, so `le_call_op` is a
; 3 B second ENTRY rather than a second body: those four drop their own
; `ld (LE_OP),a` for nothing. Together: **-49 B of page 1.**
;   in:  A = the LE_OP_* code (passed on to the tenant in C).
;   out: A = LE_STATUS, Z set when it is 0 (ok). Every caller branches on exactly
;        that, and `ret` preserves both. Does NOT return when the sub-ROM is
;        absent: subrom_absent_error owns that exit.
; ⚠️ `relink` below is a SIXTH site with the same prefix and is deliberately NOT
; folded in: it returns WITHOUT reading LE_STATUS, so routing it through here
; would change the A and flags its callers see (cload.asm has two plain
; `call relink` sites). 7 B, declined until that contract is measured rather
; than assumed. [[a-shared-tail-is-not-a-decision]]
le_call_op:
                ld      c,a                 ; D-WSZERO S14g-d: the op rides in C (it
                                            ; was a RAM cell, LE_OP); sc_inl1,
                                            ; subrom_call and CALSLT pass BC
                call    sc_inl1             ; D-STUBINL: D-SCCALL: tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LINEEDIT)
                ld      a,(LE_STATUS)
                or      a
                ret

; fch_select — make channel A the live one: FCH_ACTIVE := A (disk.rom's hooks
; find the channel's FCB row through it). A = channel (range-validated, or 0
; from fch_park: "nothing live"). out A = FCH_MODES[A], the mode -- what
; input_common, PRINT# and CLOSE test next. 🗑️ 2026-10-19: it also stored the
; mode in FCH_MODE, and those three re-read the cell (`ld a,(FCH_MODE)`, 9 B);
; both are gone -- FCH_MODE is OPEN's provisional cell only. Clobbers A, HL; keeps BC, DE,
; IX (no CALSLT). No longer a disk.rom call-back: hk_dget stores FCH_ACTIVE
; itself since S10.E (tools/gen_resident_abi.py).
; 🗑️ S10.E (2026-10-19): IT WAS A CONTEXT SWITCH. With a different channel live it
; ran fch_save_active (the sub-ROM's t_fch_save: nothing left to save since
; D-FLDDESC) and fch_load_ctx (t_fch_load: re-cache the block's address, then
; MIRROR the FCB's LOF / LOC into FAT_FILESIZE / FWR_BYTES), each a CALSLT under
; one IX guard; fch_claim was OPEN's no-load half and fch_sync_mirror the
; same-channel half. LOF / LOC ask disk.rom for the FCB's value now (H_CHIN ops
; 6 / 8), so all five are this one body. (D-FCH S-FCH-1's write-back cache --
; fch_flush_active / fch_restage over fat_detach_channel / fat_restage_channel
; in basic/fat-prim-body.inc -- had already gone with D-MODE2DEAD and S10.C.)
; D-REREAD-EDGES: fch_select_e = A := E, then fall in (five callers hold the
; channel in E; fch_park still enters at fch_select with A = 0).
fch_select_e:
                ld      a,e
fch_select:
                ld      (FCH_ACTIVE),a
                call    fch_modes_ptr
                ld      a,(hl)              ; A = the mode
                ret

; 📌 PIN REFILL (S10.E, 2026-10-19): 64 B moved here from past the $73E5 pin
; (basic/program.asm) to take back the 64 B the channel switch above freed in
; front of $72D4 -- every byte removed ahead of a pinned address grows its `ds`
; pad (basic/field.asm `ds $72D4 - $`), and Joost: no growing holes. Sited AT the
; hole, so every `jr` that spans it keeps its old reach. All three are whole and
; entered only by label, with no `jr` across their edges (tools/pin_plan.py
; chunks()); their stories stay where they were.
; ret_frame: pop the top GOSUB frame. out: DE = its saved CURLINE, BC = its resume
; pointer, GSP -= GOSUB_FRAME, HL = the new GSP, and FSP is truncated back to the
; frame's recorded depth. The caller has ALREADY established that the stack is
; non-empty (R-T1). (basic/program.asm, ex_return's two arms, D-RETLN / D-FORRET.)
ret_frame:
                ld      de,(GSP)            ; DE = the read cursor
                call    ctl_get
                push    hl                  ; [saved CURLINE]
                call    ctl_get
                push    hl                  ; [resume ptr]
                call    ctl_get             ; HL = prevFSP
                ld      (FSP),hl            ; prevFSP: discards the FOR frames opened
                                            ; since this GOSUB (D-FORRET)
                ld      a,(de)              ; [6] gdelta
                inc     de
                ld      (CSP),de            ; ONE STORE FREES THE WHOLE SUBTREE
                add     a,l                 ; prevGSP = prevFSP + gdelta (7-B frame)
                ld      l,a
                adc     a,h
                sub     l
                ld      h,a
                ld      (GSP),hl
                pop     bc                  ; BC = resume ptr
                pop     de                  ; DE = saved CURLINE
                ret
; read_one_value: the READ/DATA value engine's resident stub (basic/program.asm):
; CALSLT the PAGE-0 tenant, then rebuild the (A, DE) contract from RDV_ST/RDV_VAL.
; out: A = 0 out of data / 1 item read / 2 not a number (D-READVAR); DE = the value.
read_one_value:
                call    sr_inl0             ; D-STUBINL: CF=1 iff the sub-ROM is absent
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_READVAL)
                ld      de,(RDV_VAL)
                ld      a,0                 ; NOT `xor a` -- subrom_call's CF is the
                ret     c                   ; test below and xor would clear it.
                ld      a,(RDV_ST)
                ret
; dl_bare: is the RUN at (HL) BARE -- nothing but ':' or the end after the 3-letter
; keyword? CF set iff so; HL preserved (basic/program.asm, the REPL's fast path).
dl_bare:
                push    hl
                inc     hl
                inc     hl
                rst    $10                ; past the 3-letter keyword
                pop     hl
                or      a
                scf
                ret     z                   ; end of line -> bare
                cp      COLON
                scf
                ret     z                   ; `RUN : ...` -> bare
                or      a                   ; anything else -> an ARGUMENT: crunch it
                ret

; (oo_parse_as_chan / oo_fail_54: moved to sub2/filestmt.asm as fo_parse_as_chan,
; D-P0CB slice C1, 2026-10-21 -- OPEN was its only caller.)

; 📌 PIN REFILL (2026-10-19): 24 B moved here from past the $73E5 pin
; (basic/program.asm) to take back what this hole and FCH_MODE's dead stores
; freed in front of $72D4: fch_modes_ptr (9 B, moved IN FRONT of $6CF3 -- to
; basic/cload.asm, after autoexec_run -- to fit the sizes the tail offers),
; fch_select's FCH_MODE store, the re-reads in input_common and fdcc_disk, and
; the clears in init_filechan and fdcc_clear (3 B each). Sited AT the hole;
; whole, entered only by label, no `jr` across its edges (tools/pin_plan.py
; chunks()).
; --- onoff_decode: the shared ON | OFF | STOP sub-keyword decode -------------
; Six statements in this tree decode the same three sub-keywords into the same
; three ZTRAP states, and each one had spelled it out: `STOP ON|OFF|STOP`,
; `INTERVAL ...`, `STRIG(n) ...`, `KEY(n) ...`, `SPRITE ...`, and now `MOTOR`.
; ~19-23 B apiece for a decode that is character-for-character the same.
;
; The share was proposed as a DEFERRED funding lever (spec-traps-t5-interval
; §4.3, and again as spec-basic-missing-class §6.3) and taken instead as the
; FIRST step of the MISSING slice (S-MC-4, overridden). The reason is worth
; keeping: a reserve lever only ever gets pulled mid-overrun, when the budget is
; already spent and the only acceptable outcome is "it fits" -- which is the
; worst condition under which to restructure six live call sites.
;
;   IN:  A  = the token byte under the cursor (callers have already skipped
;             spaces; HL is left pointing AT the token, not past it -- every
;             caller consumes it itself, because each has its own guard-the-
;             cursor dance around set_state).
;   OUT: CF=1 -> matched; A = ZTS_OFF(0) / ZTS_ON(1) / ZTS_STOP(2), which is the
;                set_state argument directly (sysvars.inc: the ZTS_ values ARE
;                0/1/2, so there is no second mapping step at any call site).
;        CF=0 -> not one of the three; A = the original token, so a caller can
;                still test it (ex_stop's bare-`STOP` path needs exactly that).
;   Clobbers A, B, F. **Preserves HL and DE** -- non-negotiable: HL is the token
;   cursor at every site, and STRIG(n) / KEY(n)'s shared middle (sub2's
;   tt_entry_paren, sub2/trapstmt.asm, through p0cb -- main's ex_strig_stmt /
;   ex_key_stmt bodies until D-P0CB slices B / D) holds the ZTRAP entry pointer
;   in DE across this call.
;
; ⚠️ It returns "which one", NOT "is this allowed". Acceptance stays with the
; caller, which is what lets a 2-way site share a 3-way decoder: `MOTOR STOP` is
; a Syntax error (measured, spec §3.5) and that is MOTOR's own one-line `cp
; ZTS_STOP` -- not a variant of this routine. `SCF` preserves Z on the Z80, which
; is what lets each arm be cp/scf/ld/ret-z with no branch.
onoff_decode:
                ld      b,a                 ; keep the token: A is about to be the answer
                cp      OFF_TOKEN
                ld      a,ZTS_OFF
                scf
                ret     z
                ld      a,b
                cp      ON_TOKEN
                ld      a,ZTS_ON
                scf
                ret     z
                ld      a,b
                cp      STOP_TOKEN
                ld      a,ZTS_STOP
                scf
                ret     z
                ld      a,b                 ; no match: hand the token back...
                or      a                   ; ...with CF=0
                ret

; --- fch_check — a REJECTED channel number, dispositioned as the reference ---
; does (D-BADFNUM, docs/spec-basic-badfnum-channel-class.md §2a). DE = channel.
; Returns A = E (1..MAXF) or does not return at all. Clobbers A, B — the SAME
; contract fch_valid published, which is why all nine call sites already tolerate
; it. DE and HL are untouched (three callers read E afterwards).
;
; This REPLACES fch_valid, which returned a flag and left each caller to invent a
; disposition. Nine sites invented SIX (load_error, a silent no-op, ERR 52, ERR 2
; twice over, and a silent `0` from the evaluator), and the CF-3300 answers ONE
; rule with two exceptions:
;
;   D != 0 (> 255 or negative)  ERR 5   illegal function call  — all 12 verbs
;   channel 0                   ERR 59  file not open          — except CLOSE (no-op)
;                                                               and OPEN (52)
;   1 .. MAXF                   proceed to the mode checks
;   channel > MAXF              ERR 52  bad file number        — all 12 verbs
;
; ⚠️ THE `> MAXF` BOUNDARY IS MAXFILES, NOT THE CONSTANT 2. `MAXFILES=2 : PRINT
; #2,"X"` answers 59, not 52, on both machines (gate row ctl_mf2_ch2) — without
; that row "channel 2 is bad" and "channel 2 is past the ceiling" are one reading.
;
; Raising from here is safe at every site: raise_error resets SP from SAVSTK on
; BOTH the trap and the abort arm, so a caller's pushed cursor needs no pop (the
; same depth-independence LOF has relied on since S-FCH-2).

; fch_check_d — the high-byte test alone: D != 0 -> ERR 5. Otherwise A = E and
; Z <=> "channel 0", which is the ONE cell CLOSE and OPEN each answer their own
; way. Six of the nine sites used to skip this test entirely and silently
; truncate to E — that is exactly the `#256` defect (`PRINT #256` was handled as
; channel 0).
fch_check_d:
                ; A STRING channel expression is `Type mismatch` on the reference,
                ; uniformly across all 12 verbs (measured). It must be tested HERE,
                ; ahead of everything else, because a type mismatch HARD-ZEROES the
                ; expression to 0 -- so without this the channel reads as 0 and the
                ; rule above answers ERR 59 to `PRINT LOF(A$)`.
                ; 🔴 THIS WAS FOUND BY A ROW ADDED AS A CONTROL BECAUSE IT ALREADY
                ; AGREED: `EOF`/`LOF` on a string channel were `type mismatch` on
                ; both machines BEFORE this slice, and the first cut of fch_check
                ; REGRESSED them to `file not open`. The type-mismatch axis had been
                ; sampled on 3 of the 12 verbs -- the very mistake §2's sweep exists
                ; to avoid, made one axis over.
                ; ⚠️ Only four of the twelve reach eval_chan, whose check_expr_errors
                ; tail (§6) raises this one step earlier; the other eight call plain
                ; `eval` and have no such check. This is the site that covers all 12.
                ; D-PENDERR: was `ld a,(TMISMATCH)` / `jp nz,type_mismatch_error`,
                ; byte for byte. The type fault now arrives as FPERR_TYPEMM and
                ; fp_runtime_error maps it to the same ERR 13. WIDENED for the same
                ; reason and at the same price as eval_chan's: a hard-zeroed channel
                ; expression must not be read as channel 0 whatever zeroed it, so a
                ; pending div0/overflow is surfaced here too instead of derailing to
                ; ERR 59 -- the exact failure mode this site was added to stop, one
                ; fault class over. Rows p.lof.dz / p.lof.ov (spec §5.3).
                call    check_fperr_only
                ld      a,d
                or      a
                jp      nz,fchk_ifc
                ld      a,e
                or      a                   ; Z <=> channel 0
                ret
; D-DUPSPAN: an ALIAS, not a second copy -- the two instructions were
; byte-identical to interp.asm's gb_illegal, on gfx_absent's own precedent.
; The NAME and every call site survive; un-alias here to give this site a
; distinct face and nothing else moves.
; (fchk_ifc = gb_illegal: its equ is in basic/aliases-early.inc -- pasmo 0.5.3, D-PASMO053)
; fch_check — the whole rule, for the seven verbs with no channel-0 exception.
fch_check:
                call    fch_check_d
                jp      z,err_notopen_raise ; channel 0 -> ERR 59. A LEGAL channel
                                            ; number that is merely not open, which
                                            ; is why this is not simply "-> 52"
; fch_check_nz — entered directly by CLOSE and OPEN, which have already disposed
; of channel 0 themselves. Falls in from fch_check above.
fch_check_nz:
                ld      b,a
                ld      a,(MAXF)
                cp      b                   ; CF set iff ch > MAXF
                jp      c,oo_fail_bfn       ; -> ERR 52 (no FCH_MODE clear there
                                            ; since 2026-10-19: only OPEN reads
                                            ; the cell, after setting it)
                ld      a,b
                ret

; fch_do_close_ch — close channel A: if open FOR OUTPUT, append the Ctrl-Z text-EOF
; marker, flush, and stamp the directory; then mark the channel closed and release
; the engine globals. A = channel (1..FCH_CEIL, assumed open). CALSLT inside
; fat_io_* clobbers everything incl. IX/IY — the caller must guard its HL cursor.
fch_do_close_ch:
                ; A device channel (LPT:/CRT:, FCH_MODES[ch] >= LPT_MODE) owns no
                ; fat.asm context: skip fch_select (which would LDIR an uninitialised
                ; ctx block over the engine globals, corrupting any concurrently-open
                ; disk channel) and the OUTPUT flush; just clear its mode entry.
                ld      e,a                 ; keep the channel in E for fdcc_disk
                call    fch_modes_ptr
                ld      a,(hl)
                cp      LPT_MODE
                jr      c,fdcc_disk         ; mode < 5 -> disk channel (INPUT/OUTPUT)
                cp      CAS_OUT_MODE
                jr      z,fdcc_cas_out      ; 7 -> flush the final tape block + motor off
                cp      CAS_IN_MODE
                jr      z,fdcc_cas_in       ; 8 -> just stop the motor
                jr      fdcc_closed         ; LPT/CRT device channel: clear entry, done
fdcc_cas_out:
                push    hl                  ; guard FCH_MODES[ch] ptr across the flush
                call    cas_ascii_finish    ; Ctrl-Z EOF + pad the final block; the pad
                                            ; loop's 256th byte flushes it (TAPOON+256+
                                            ; TAPOOF), so the block is closed on return
fdcc_motor_off:                             ; C4 shared tail (2026-10-03): fdcc_cas_in
                call    TAPIOF              ; motor off      joins here, HL on the stack
                pop     hl
fdcc_closed:                                ; and the LPT/CRT arm here
                ld      (hl),0              ; FCH_MODES[ch] = 0 (closed)
                ret
fdcc_cas_in:
                push    hl
                jr      fdcc_motor_off      ; motor off (input channel: nothing to flush)
fdcc_disk:
                call    fch_select_e        ; make the channel live; A = its mode
                ; 🧭 S10.C (2026-10-15): EVERY disk mode crosses H_CHCLOSE now --
                ; INPUT too, which the CF-3300 does ($FE62 at an INPUT channel's
                ; CLOSE, s10c_hook_run.out). Its row is disk.rom's FCB since OPEN
                ; and hk_chclose's mode-1 arm writes nothing. The two `cp`s that
                ; routed INPUT past the cell are gone (-8 B); no other mode can be
                ; stored on a disk channel (1 / DOUT_MODE / 4, D-MODE2DEAD).
                ; 🗑️ D-MODE2DEAD (2026-10-07): mode 2 -- OUTPUT through main's own
                ; engine -- has not been STORED since S10.B increment 2; OPEN maps
                ; OUTPUT and APPEND to DOUT_MODE. Its arm here (Ctrl-Z through
                ; fat_io_putbyte, fat_io_close, and fdcc_fail's demote-to-INPUT on a
                ; failed flush) could not be reached; disk.rom's hoc_dout / dwr_fail
                ; carry D-DISKFULL's face now (diskfull-acceptance).
                ; Ctrl-Z, the last record, the re-date. A failure RAISES from in
                ; there (66) and leaves the channel open, marked so that the next
                ; CLOSE frees it silently -- D-DISKFULL's face, kept.
                ; 🧭 S10.D (2026-10-15): a RANDOM channel crosses the SAME cell.
                ; ⚠️ A = THE MODE AT THE CALL (fch_select's answer, untouched by the
                ; two `cp`s once above), AND disk.rom READS IT: hk_chclose_e keeps it in B, and
                ; mode 4 takes only the directory stamp -- D-PUTDIR's once-at-CLOSE
                ; entry (first cluster, size, date) from the channel's FCB row,
                ; where hk_dget keeps them. It was fdcc_rnd here: the sub-ROM's
                ; fat_dir_update over main's engine globals, which a RANDOM
                ; channel no longer fills. A failure raises from in there, the
                ; channel still open -- as fdcc_rnd's `jp c,disk_error` left it.
                call    H_CHCLOSE
                ei                          ; a CALLF returns DI (cg_back's note)
fdcc_clear:
                ; 🧭 CLOSE LEAVES THE FIELD DEFINITIONS ALONE (2026-09-01,
                ; Joost's call: match the reference). This used to
                ; `call fld_clear_chan` here, which made `LEN(A$)` read 0 the
                ; moment the file closed -- and the common idiom is read a
                ; record, CLOSE, then use the value.
                ; 📏 D-FLDCLOSE measured what the reference's surviving
                ; descriptor actually IS, and it is the more dangerous of the two
                ; possibilities: a LIVE pointer, not a stale copy. `A$` survives
                ; eight string allocations (the FIELD buffer is not in the string
                ; heap) but a later OPEN + FIELD on a channel that reuses that
                ; buffer silently rebinds it. Neither behaviour is "safe" -- this
                ; one risks a silent wrong value in a narrow case, the old one
                ; guaranteed a wrong value in a common one.
                ; ⚠️ THE OTHER `fld_clear_chan` CALLER STAYED (field_prologue): a
                ; NEW `FIELD` on a channel dropped that channel's old
                ; definitions, which is what kept FLD_SLOTS (16) from filling on
                ; the ordinary OPEN/FIELD/CLOSE/OPEN/FIELD cycle.
                ; 🏗️ D-FLDDESC (2026-10-17): BOTH ARE GONE WITH THE TABLE, and
                ; the "live pointer" above is now ours too, literally: FIELD
                ; writes the variable's own descriptor at block+9+offset, so after
                ; CLOSE it still reads the channel block's bytes (row r7 of
                ; scratchpad/flddesc_run.out: `  Z` on the CF-3300) -- and there
                ; is no slot count to fill.
                ld      a,(FCH_ACTIVE)      ; = the channel (fch_select made it active)
                call    fch_modes_ptr
                xor     a
                ld      (hl),a              ; FCH_MODES[ch] = 0 (closed)
                ld      (FCH_ACTIVE),a      ; globals no longer hold a valid channel
                ret                         ; (FCH_MODE's clear went 2026-10-19:
                                            ; only OPEN reads it, after setting it)
; fch_close_all — close every open channel (flushing OUTPUT ones). Used by bare
; CLOSE and by MAXFILES (which reinitialises the channel table). Guard HL caller-
; side (CALSLT). Clobbers everything.
fch_close_all:
                ld      b,1                 ; channel index 1..FCH_CEIL
fcla_lp:
                ld      a,b
                cp      FCH_CEIL+1
                ret     nc
                push    bc
                ld      a,b
                call    fch_modes_ptr
                ld      a,(hl)
                or      a
                jr      z,fcla_next         ; not open -> skip
                ld      a,b
                call    fch_do_close_ch
fcla_next:
                pop     bc
                inc     b
                jr      fcla_lp

; --- KILL "name" — delete a file -------------------------------------------
; Frees the file's FAT cluster chain and marks its directory entry deleted, via
; the fat.asm `fat_delete` engine routine. Accepts the same "A:"/"B:" drive prefix
; + 8.3 name as the loader verbs (parse_disk_fcb), now including 8.3 '*'/'?'
; wildcards: `KILL "*.BAK"` deletes every match. Errors (no disk / none matched /
; I-O) reuse the loader's load_error path. See basic/PROVENANCE.md §KILL.
; 🧭 D-DISKVERB (2026-09-15): THE BODY IS NOT HERE ANY MORE. It lives in
; disk.rom as `hk_kill`, reached through H_KILL -- which is what the reference
; does on all 35 of its hook cells (D-CFARCH) and what Joost directed. What is
; left is the two things only main can do: hand the handler the statement cursor,
; and decode the disposition it comes back with.
;
; ⚠️ THE CURSOR CROSSES IN RAM, AND IT REUSES FN_RESUME ON PURPOSE. `chan_gate`
; needs HL for the hook cell and clobbers DE building its return address, so
; neither register is free to carry it. FN_RESUME is the cell fname_expr writes
; the resume point into anyway, so one cell serves both directions and no new
; sysvar is claimed.
;
; ⚠️ THE GATE STAYS, AND IT IS WHAT KEEPS THE DISKLESS ANSWER RIGHT. On a machine
; with no disk ROM the cell is unclaimed, chan_gate raises ERR 5 before anything
; else happens, and no filename is ever evaluated -- the same order as before.
; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): this verb CALLS ITS HOOK THE WAY MS-BASIC DOES -- HL = the text past
; the token, A = its first byte (CHRGTR's; measured on the VG-8020, scratchpad/AE_fbhook1.out) -- and the disk ROM
; does the rest: the names (FRMEVL / FRESTR, its own parser), the errors (ERROR), the exit (NEWSTT). The same
; handler then serves a foreign BASIC. A claimed cell never returns here; an unclaimed one is a bare `ret`.
; (The paragraphs above -- FN_RESUME, chan_gate -- are KILL's history; FILES still crosses that way.)
ex_kill:
                call    zb_chrgtr           ; HL -> the argument, A = its first byte
                call    H_KILL              ; claimed: the disk ROM runs KILL and leaves through NEWSTT
                jp      gb_illegal          ; no disk ROM: Illegal function call (unchanged)
; The wildcard delete itself -- fat_delete finding, freeing and $E5-marking each
; match in turn -- is unchanged SOURCE, but it no longer runs where this used to
; say. 🧭 D-KILLLOCAL (disk/docs/spec-diskcode-eviction.md §6.6ay): the loop ran
; in the SUB-ROM dirverb tenant, so `hk_kill` called BACK into main to marshal on
; to it and one KILL crossed main -> disk.rom -> main -> sub.rom. disk.rom
; assembles the same shared body now, so the mount and the loop are local to the
; handler and the round trip is gone. Nothing here changed: the cursor hand-off
; and kill_status's 0/1/2 decode are the same two things main alone can do.
;
                ; D-DSKMSG (docs/spec-basic-dskmsg.md §4), R-DK1: the CF-3300
                ; answers `File not found` to a KILL that matched nothing, which
                ; is what the line below USED to say in a comment while the code
                ; said load_error. The message ships already (D-MSGSUB hosts ERR
                ; 53), so the miss now goes through df_notfound / raise_error: a
                ; real MSX error, ERR reads 53 and ON ERROR traps it.
                ;
                ; 🔴 AND THAT IS *NOT* A 0 B JUMP-TARGET SWAP, which is what the
                ; residual filed. tnt_kill used to return 0 for "not found",
                ; "mount failed" AND "I-O error" alike (fat_delete's own contract),
                ; so the swap alone would have re-pointed a disk-offline KILL at a
                ; trappable ERR 53 with no reading behind it. The tenant now
                ; separates the mount (STATUS = 2) exactly as tnt_files does, and
                ; these two lines are the head half of that: +4 B, not 0.
; (kill_status -- the 0 / 1 / 2 decode KILL, NAME, COPY and FILES shared -- is gone: the disk ROM decodes it now,
; hkn_done in disk/kernel.asm, D-FOREIGNBASIC step 3b, 2026-12-03.)

; --- NAME "old" AS "new" — rename a file -----------------------------------
; Locate the OLD file, then overwrite its directory entry's 11-byte 8.3 name field
; with the NEW name (no FAT change — same clusters). Both names use the shared
; parse_disk_fcb (drive prefix + 8.3); "AS" is verbatim ASCII. The OLD file is
; found FIRST (recording its location in FWR_DIRSEC/FWR_DIROFF) because building
; the NEW name reuses DISK_FCB_NAME.
;
; ✅ A MISSING OLD FILE RAISES ERR 53 `File not found` SINCE 2026-08-07
; (D-DKNAME, R-DK2 — docs/spec-basic-dkname.md). This header used to read
; "Errors (no disk / old not found / I-O) reuse load_error"; the reading was
; taken on the CF-3300 and the miss got its own exit (nm_notfound below). The
; REST of that sentence stands: no disk / mount / stamp I-O still reuse
; load_error, and no row anywhere measures what the reference says there.
;
; Divergences: the no-disk / mount / I-O wording (quarantined). See
; basic/PROVENANCE.md §NAME. 🔴 THIS LINE USED TO NAME TWO MORE, BOTH NOW FALSE:
; D-NAMEEXIST (2026-09-28) added the "new name already exists" check (65, in
; hk_name, measured against the CF-3300 by scratchpad/nameexist_probe.py), and
; D-DRVNAME made pdfcb refuse a drive letter past B: with 62 (a prefix of A: or
; B: is still accepted; B: is the CF-3300's phantom drive, see D-DISKERRS).
; 🧭 D-DISKVERB2 (2026-09-15): THE BODY IS NOT HERE ANY MORE -- it is `hk_name`
; in disk/kernel.asm, reached through H_NAME, on the pattern KILL established.
; What is left is the cursor hand-off and the decode.
;
; 🎯 NAME'S THREE OUTCOMES WERE ALREADY KILL'S THREE, so this shares kill_status
; instead of keeping its own tails: nm_notfound was `jp df_notfound` (ERR 53),
; nm_fail/nm_fail2 were `jp disk_error`, success was `jp exec_stmt` -- exactly
; status 0 / 2 / 1. Only the missing-`AS` syntax error needed a fourth value, and
; it is tested here before the shared decode runs.
;
; 🔴 THE ERROR ORDER THIS VERB OWES THE REFERENCE IS UNCHANGED, and it is worth
; keeping the measurement that fixed it (D-TODOSWEEP tranche 65, 2026-08-26,
; scratchpad/sweep_tranche65.py, against the CF-3300):
;     NAME"X.DAT"AS 5   old file ABSENT   cf3300 ERR 53
;     NAME"HI.TXT"AS 5  old file EXISTS   cf3300 ERR 13
; i.e. LOOK THE OLD FILE UP FIRST, THEN EVALUATE THE NEW NAME. hk_name does them
; in that order for the same reason, and the `AS` check sits between them.
; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): this verb CALLS ITS HOOK THE WAY MS-BASIC DOES -- HL = the text past
; the token, A = its first byte (CHRGTR's; measured on the VG-8020, scratchpad/AE_fbhook1.out) -- and the disk ROM
; does the rest: the names (FRMEVL / FRESTR, its own parser), the errors (ERROR), the exit (NEWSTT). The same
; handler then serves a foreign BASIC. A claimed cell never returns here; an unclaimed one is a bare `ret`.
ex_name:
                call    zb_chrgtr
                call    H_NAME
                jp      gb_illegal

; --- MAXFILES = n: a sub-ROM page-0 tenant since D-P0CB slice C1 (2026-10-21) --
; ex_maxfiles is fs_maxfiles in sub2/filestmt.asm (zerobas-sub's page 0 since
; D-SUB2RETIRE step 2e); it hands clr_wipe back to main's ex_file as its
; continuation. The domain notes (D-MFDOM, D-MAXFTAIL)
; travelled with it; basic/PROVENANCE.md §MAXFILES is unchanged.

; --- MERGE "name" / MERGE "CAS:name": zerobas-sub2 page 0 since D-P0CB slice C1
; (2026-10-21) -- ex_merge, mrg_fin, mrg_ioerr, merge_cas, mc_ioerr and
; mc_found_dio are fm_* in sub2/filestmt.asm, which reaches dsk_aopen /
; dsk_ascii_drive / cas_ascii_drive here through p0cb. The shared reader below
; (ascii_read_lines, the disk and tape drives) stays: LOAD uses it too.

; --- ascii_read_lines — read a line-numbered ASCII (SAVE",A") program from the
; ALREADY-OPEN fat_io sequential stream, tokenising + storing each line via
; mrg_storeline -> dispatch_line (the same path as a typed line). SHARED by MERGE
; (which keeps the current program) and ASCII LOAD (whose caller cleared it via
; new_prog first). Lines end at CR ($0D); LF ($0A) is ignored; Ctrl-Z ($1A) or EOF
; ends the file. dispatch_line uses LINEBUF/TOKBUF/SL_* + the program text area, NOT
; the fat_io read state (FREAD_*/FSECTOR_BUF), so the file stream survives across it.
; Sources: MSX-BASIC language reference (ASCII program = line text + CR/LF, Ctrl-Z
; terminator); clean-room, no reference ROM read. See PROVENANCE §MERGE and
; basic/docs/spec-ascii-saveload.md §4.
;   out: CF clear = whole file stored OK; CF set = a non-blank, non-numbered line.
;
; Byte source (D2 getbyte indirection): reads go through arl_getbyte, which
; jumps through the ARL_GETBYTE RAM vector (sysvars.inc) instead of calling
; fat_io_getbyte directly. Defaulted to fat_io_getbyte at cold start
; (init_filechan), so MERGE and disk ASCII LOAD (both callers above/below) are
; byte-for-byte unchanged; cload.asm's cas_ascii_load re-points it at a TAPIN
; wrapper for a cassette ASCII load. See basic/docs/spec-cas-ascii-saveload.md §6 D2.
ascii_read_lines:
arl_newline:
                ld      hl,LINEBUF          ; start a fresh line
                ld      (MRG_PTR),hl
arl_charloop:
                call    arl_getbyte
                jr      c,arl_eofline       ; EOF -> flush any partial line, then finish
                cp      $1A
                jr      z,arl_eofline       ; Ctrl-Z soft-EOF -> finish
                cp      $0A
                jr      z,arl_charloop      ; ignore LF
                cp      $0D
                jr      z,arl_endline       ; CR -> end of this line
                ld      c,a                 ; C = the data char (survives the bounds math)
                ld      hl,(MRG_PTR)
                ld      a,l                 ; bounds: keep the last LINEBUF byte for the 0
                cp      (LINEBUF+LINEMAX-1) & $FF  ; the cap's LOW byte: unique in LINEBUF's
                jr      z,arl_charloop      ;  255 B, so EQUALITY is exact; line full ->
                                            ;  drop extra chars. (`jr nc`, an ORDER test,
                                            ;  needed a page-aligned LINEBUF; it is BUF
                                            ;  $F55E now, crossing $F600 -- D-RAMBUF.)
                ld      (hl),c
                inc     hl
                ld      (MRG_PTR),hl
                jr      arl_charloop
arl_endline:
                call    mrg_storeline       ; tokenise + store this line
                ret     c                   ; non-numbered line -> CF set (caller errors)
                jr      arl_newline
arl_eofline:
                ld      hl,(MRG_PTR)        ; flush a final line with no trailing CR
                ld      a,l
                cp      LINEBUF & $FF
                jr      z,arl_ok            ; nothing accumulated -> done
                call    mrg_storeline
                ret     c
arl_ok:
                or      a                   ; CF clear = success
                ret

; (arl_getbyte lives in basic/program.asm since D-WSZERO S16: it refills bytes the stack
; parameter block freed in front of a pinned address)

; --- dsk_aopen: open an ASCII program file THROUGH the crossing (step 11) ----
; The disk side mounts, searches the directory and primes the stream; main keeps
; the line loop and the tokeniser. `MERGE` and ASCII `LOAD` share this because on
; the reference they share everything (expansion-protocol.md §8.6a).
;   in : DISK_FCB_NAME staged by the caller (pdfcb_resume / parse_disk_fcb)
;   out: CF clear = open and primed; CF set = DISKOP_STATUS says why (1 not
;        found, 3 mount / I-O). Clobbers A/HL, as every chan_gate caller does.
; ⚠️ diskslot_test is the CALLER's job, exactly as it is for disk_prog_load: a
; diskless machine must not reach chan_gate's ERR 5 by this road.
dsk_aopen:
                ld      a,FOPEN_SEL_AOPEN
                call    fopen_cross         ; A = DISKOP_STATUS, Z iff 0 (D-CARVEFO)                   ; 0 -> Z, and CF is CLEAR here
                ret     z
                scf
                ret

; --- dsk_agetbyte: an ARL_GETBYTE source that crosses ONCE PER BYTE ----------
; 🔴 THE SELECTOR IS RE-ASSERTED ON EVERY CALL, AND IT HAS TO BE. FOPEN_SEL
; aliases DISKOP_OP, and between two byte reads main runs `mrg_storeline` --
; which reaches the SUB-ROM tokeniser, whose own marshalling uses that cell.
; disk/equates.inc's block says an arm that calls back into main must re-assert
; the selector; this is that arm, and three bytes per byte is the whole price.
; 🔬 A crossing per byte is what the reference does here: $FE8A (H.INDS) is
; entered once per byte of an ASCII LOAD or MERGE and is CLAIMED on both
; measured vendors, while the tokenised path enters it zero times (§8.6a).
;   out: A = byte, CF clear; or CF set = end of file. The contract ARL_GETBYTE's
;        other sources (fat_io_getbyte, cal_getbyte, chget_getbyte) honour.
; Preserves nothing, which that contract already allows.
dsk_agetbyte:
                ld      a,FOPEN_SEL_GETB
                call    fopen_cross         ; A = DISKOP_STATUS, Z iff 0 (D-CARVEFO)
                jr      nz,dag_eof          ; nonzero = EOF
                ld      a,c                 ; the byte -- BC crosses intact
                or      a                   ; CF clear = a byte follows
                ret
dag_eof:
                scf
                ret

; --- dsk_ascii_drive: ascii_read_lines off the CROSSING byte source ----------
; The disk twin of cas_ascii_drive (cload.asm): point ARL_GETBYTE at this
; slice's source and run the reader.
; 🗑️ S10.C (2026-10-15): THE RESTORE IS GONE, AND ITS OWN REASON SAYS WHY. It
; read "not cosmetic: INPUT #n's disk arm is still main's fat_io_getbyte because
; step 10 has not moved". That stopped being true with D-CASINP's arl_set_src --
; input_common points the vector itself before every read -- and step 10 (S10.C)
; has now moved: main has no fat_io_getbyte to put back. A tail call (-9 B).
;   out: CF from ascii_read_lines (set = a non-blank, non-numbered line).
dsk_ascii_drive:
                ld      hl,dsk_agetbyte
                ld      (ARL_GETBYTE),hl
                jr      ascii_read_lines

    IF BASICINT_PINS
; 📌 REFILL FOR D-BASICINT'S $73AC PIN (S10.C, 2026-10-15). S10.C took 23 B out of
; the stretch between the pinned $6CF3 and $73AC -- init_filechan's dead
; ARL_GETBYTE seed (6), this routine's restore (9) and fdcc_disk's mode tests (8)
; -- which would have grown basic/field.asm's `ds $73AC - $` from 2 to 25 B. Joost:
; no growing holes. So two self-contained routines from past every pin (basic/
; program.asm, no `jr` across their edges -- tools/pin_plan.py's chunk list) moved
; here: ex_new with the end_line_end it falls into (18 B) and diskslot_test (5).
; ⚠️ EXACTLY 23, NOT 25: the 2 B pin_plan reports in front of $73AC are a `jr`
; BRIDGE (lrset_common's `jr` over the pin), not a `ds` pad -- the `ds` itself
; was already 0, and a 25 B refill drove it negative (pasmo then writes an EMPTY
; image, split_islands' "image base $8000" the only sign). program.asm's copies
; are the ELSE arms; their stories stay there.
ex_new:
                ; 🔴 D-NEWARG (2026-09-28): `NEW 1` ERASED THE PROGRAM. NEW takes no
                ; argument; the VG-8020 answers `20 NEW 1` with `Syntax error in 20`
                ; and LIST still shows the program, where zerobas erased it
                ; (scratchpad/newarg_before.out; T6 batch 10, t6enum_b10.out). The
                ; check comes FIRST, before anything is cleared.
                call    stmt_bare_end       ; Z iff the statement ends here
                jp      nz,stmt_error       ; anything else: ERR 2, nothing erased
                call    clear_vars          ; NEW clears variables too (dl_new's
                                            ; own comment: MS-BASIC semantics)
                call    new_prog            ; then the stored program itself
                                            ; falls into end_line_end: ENDFLAG := 1,
                                            ; so the run loop returns to the REPL
                                            ; instead of walking erased text
end_line_end:
                ld      a,1
                ld      (ENDFLAG),a
                ret                         ; -> stage A turns THIS into `jp rp_after`
diskslot_test:
                ld      a,(DISKSLOT_OK)
                or      a
                ret
    ENDIF

; --- chget_getbyte: ARL_GETBYTE source for the CONSOLE (D-INPDCON) ---------
; `INPUT$(n)` with no `,#f` reads n characters from the KEYBOARD. That is the
; same loop the file form already runs -- sid_read's loop consumes n bytes
; into the result through this very vector -- so the console form is a SOURCE, not a
; second loop: 7 bytes here instead of a duplicate of sidr_lp.
; Source: CHGET $009F, the BIOS "wait for a character" entry (MSX2 Technical
; Handbook BIOS list); page 0, mapped throughout.
; ⚠️ IT NEVER REPORTS EOF. The file sources set CF at end-of-stream and
; sid_read's loop stops early on it; the keyboard has no end, so this always
; returns CF clear and the loop runs exactly n times -- which is the reference's
; behaviour: INPUT$(n) waits for n keys.
; ⚠️ AND IT DOES NOT ECHO. Measured on both references (kwsweep `inputdol_b`,
; `A$=INPUT$(1):PRINT"[0y";A$;"]"` with `RESPOND:Z` reads `[0yZ]` -- one Z, from
; the PRINT; an echoing INPUT$ would have put a second one before the `[`).
; CHGET does not echo, so this is the absence of code rather than code.
; out: A = the key, CF clear. HL preserved (the other sources promise it).
chget_getbyte:
                push    hl
                call    zb_chget            ; D-KEYSHIFT
                pop     hl
                or      a                   ; CF=0: never EOF
                ret

; mrg_storeline — 0-terminate LINEBUF at MRG_PTR and, if it is a numbered (or blank)
; line, hand it to dispatch_line (same tokenise + store_line path as a typed line).
;   out: CF set = a non-blank, non-numbered line (error); CF clear = stored/skipped.
; dispatch_line uses LINEBUF/TOKBUF/SL_* + the program text area — NOT the fat_io
; read state (FREAD_*/FSECTOR_BUF) — so the file stream survives across it.
mrg_storeline:
                ld      hl,(MRG_PTR)
                ld      (hl),0              ; terminate the accumulated line
                ld      hl,LINEBUF
                call    skipsp_test
                jr      z,msl_ok            ; blank line -> skip
                cp      '0'
                jr      c,msl_err
                cp      '9'+1
                jr      nc,msl_err          ; not a digit -> not a numbered line
                call    dispatch_line       ; numbered -> crunch + store (insert/replace)
msl_ok:
                or      a                   ; CF clear = ok
                ret
msl_err:
                scf                         ; CF set = direct/garbage line
                ret
