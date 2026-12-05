; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cload.asm -- the resident (main page 1) support for the cassette and disk program
; loaders, plus RUN.
;
; The CLOAD and LOAD statements themselves, and the tape reader that drives them,
; live in the sub-ROM (sub2/loadsave.asm, sub2/tapeprog.asm); this file keeps what
; they call back into:
;   * do_run: bare RUN and RUN <lineno> (the RUN <name> arm is the sub-ROM's ls_run), and
;     run_prog_top.
;   * the tape side: cas_open_match (a stub into the sub-ROM name-match tenant),
;     cas_ascii_load / cas_ascii_setup / cal_getbyte / cas_in_getbyte (the
;     double-buffered reader for ASCII program files) and the error text strings.
;   * the load commit: load_commit_prog, dpl_walk, disk_prog_load (the disk LOAD
;     and RUN "name" path), ascii_load, and autoexec_run.
;   * ctl_reloc, which moves the live stack block down when a control frame is
;     allocated (a tail jump from ctl_alloc in str-engine.asm; CLEAR calls it too).
; cascap-body.inc is included here for cas_capture_name.
;
; Where BLOAD (bload.asm) reads a BSAVE binary image into raw RAM, CLOAD and
; LOAD"CAS:" read a tokenised BASIC program off cassette into the stored-program
; area and make it the current program, as if it had been typed. The two verbs
; differ only in how they parse their argument:
;   CLOAD ["filename"]      -- the device is implicitly cassette; the optional
;                             quoted name is the tape file to find.
;   LOAD "CAS:filename"     -- the OPEN-style form: the device "CAS:" is explicit,
;                             then the optional filename.
;
; Cassette file format (MSX2 Technical Handbook, cassette file format). Like a
; BSAVE binary, a tokenised BASIC file is two tape blocks: a header block (10x
; file-id $D3 + a 6-char filename) and a data block (the program-area image) —
; so, like BLOAD, there are two TAPION calls, one per block tone. The data block
; omits the binary's 6-byte address header; it is the program image: a chain of
; [link:2 LE][lineno:2 LE][tokens...][00] lines ending in a $0000 link word (the
; same line-link layout zerobas stores at TXTBASE — see program.asm). The device
; half blocks on tape silence once a block's data runs out (it does not signal a
; clean end-of-data), so the reader stops exactly at the program's $0000 end-link
; and never reads a byte past it. The saved absolute links are recomputed by
; `relink` after the load, so the loaded program's bytes become byte-identical to
; one typed in.
;
; CLEAN-ROOM: the file-type id ($D3) and the cassette block layout are from the
; MSX2 Technical Handbook (cassette file format, an allowed source); the in-RAM
; line-link program format and TXTBASE are this project's own / oracle-confirmed
; (program.asm, sysvars.inc). TAPION/TAPIN/TAPIOF are the documented BIOS
; contract (sysvars.inc). See PROVENANCE.md. No disassembly.

; --- CLOAD / LOAD statements ---------------------------------------------------
; ls_cload (the `?` verify form, the name or none, the "tokenised only" bit) and
; ls_load (the name, the "CAS:" / disk dispatch, the `,R` tail, then end_line_end or
; run_prog_top) live in the sub-ROM's page 1 (sub2/loadsave.asm). Of the loaders they
; call, disk_prog_load stays here (autoexec_run's too), reached through p1cb; the tape
; reader is in sub2/tapeprog.asm. A load that failed has already reported, and the
; tenant then returns main's bp_ret -- the handler's own `ret c`.

; --- do_run: RUN | RUN <lineno> | RUN <name expression> ---------------------
; Entry: HL -> the bytes after the RUN token.
;
; Dispatch on the first non-space byte after RUN:
;   end / ':'      -> a bare tokenised RUN
;   LINENO_TOKEN   -> RUN <lineno> (the tokeniser stored the number as $0E + a
;                     16-bit value): dr_lineno
;   anything else  -> RUN <name>, a string expression naming a program. That arm is
;                     sub2/loadsave.asm's ls_run: the expression, "CAS:" vs disk, the
;                     tail, the load, and the run at top level (run_prog_top, returned
;                     as the continuation). It loads exactly as LOAD <name> does, minus
;                     the ,R option: running is the whole point. CAS_VERIFY is cleared
;                     on that arm; only the tape reader reads it.
; Bare RUN and RUN <lineno> stay here: they load nothing.
;
; The name is a string expression (docs/spec-basic-fnrun.md), and it is not ambiguous
; with RUN <lineno>. The stored line bytes differ in the first byte after the token
; (rows t.runnum / t.runvar, byte-identical on vg8020, cf3300 and zb):
;
;       1 RUN 30   ->  8a 20 0e 1e 00 00      RUN_TOKEN ' ' $0E + word 30
;       1 RUN A$   ->  8a 20 41 24 00         RUN_TOKEN ' ' "A$"
;
; basic/tokenise.inc arms line-number mode on RUN_TOKEN and emits LINENO_TOKEN ($0E)
; for that form and nothing else, so a test for $0E separates them exactly. A
; non-quote argument must not fall to `jp run_prog`: that would eat the argument and
; restart the program forever, where the CF-3300 answers `File not found in 30` (row
; n.runvar).
ex_run:
                inc     hl                  ; HL -> args (past the RUN token)
do_run:
                call    skipsp_test ; A = the first non-space byte
                jr      z,dr_stored         ; end of statement -> bare RUN
                cp      COLON
                jr      z,dr_stored         ; `RUN : ...`      -> bare RUN
                cp      LINENO_TOKEN        ; $0E -> RUN <lineno>
                jr      z,dr_lineno         ; start at that line
                ld      c,RUN_TOKEN         ; RUN <name>: zerobas-sub page 1 (ls_tenant)
                jp      ex_ls               ; HL on the name (program.asm)
dr_stored:
                jr      run_prog_top        ; bare RUN: the stored program from the top,
                                            ; at top level, like every sibling arm.
                ; Bare RUN clears variables, so a program that reaches it restarts forever on the
                ; references too (rows s.bare, c.goto): the visible behaviour is a screen full of
                ; output with no error.

; --- dr_lineno: RUN <lineno> -- restart, then begin at the named line --------
; HL -> the $0E LINENO_TOKEN (docs/spec-basic-runline.md).
;
; `RUN <lineno>` is a bare RUN whose CURLINE starts somewhere else, and both halves
; already exist: goto_resolve (interp.asm) is GOTO's own tail (find_line_bc + the
; undefined-line check (ERR 8) + the GOTOTGT store), and run_prog_at (program.asm) is
; run_prog entered with GOTOTGT already naming the start line. The operand grammar is
; GOTO's too: $0E + the line number LE.
;
; `ld sp,(SAVSTK)` is run_prog_top's half, inlined because the variant needed is
; run_prog_at: RUN discards any GOSUB/FOR context between here and the prompt (see
; run_prog_top). It sits after goto_resolve deliberately -- an undefined line must
; raise ERR 8 from the original depth, so the trap sees the real stack.
dr_lineno:
                inc     hl                  ; past $0E
                ld      c,(hl)              ; target line number, LE (GOTO's grammar)
                inc     hl
                ld      b,(hl)
                call    goto_resolve        ; find_line_bc + ERR 8 + GOTOTGT := the line
                ld      sp,(SAVSTK)         ; ...then top level, as bare RUN does
                jp      run_prog_at
; RUN "CAS:name" is ls_run's (sub2/loadsave.asm), which returns run_prog_top as the
; continuation.

; --- run_prog_top: enter run_prog at top level, from a statement context ------
; (docs/spec-basic-runtail.md §3.1; measured in docs/runtail-msx1-characterization.md.)
;
; `RUN"A:name"` is not the REPL's RUN command. dispatch_line's is_cmd needs the byte
; after "RUN" to be end/space/':' and this one is '"', so the line is crunched and
; reaches do_run as a statement, inside the enclosing line's own run loop. A plain
; `jp run_prog` there would enter the loop nested and overwrite CURLINE; when the
; loaded program ends, run_prog's `ret` would land back in `exec` and the enclosing
; loop would resume with CURLINE pointing at the loaded program's end marker, walk off
; that into CURLINE := $0000, find a non-zero link there ($C3F3 -- the page-0 ROM's own
; `DI / JP`), re-derive DIRECTF as RUN mode and dispatch the byte at $0004 as a BASIC
; statement. Measured symptom: `Illegal function call in 3346` after every
; RUN"file"/LOAD"file",R, hit and miss alike, where 3346 is the word at $0002 printed
; as CURLINE+2 by print_in_lineno. The reference prints nothing.
;
; The REPL's own bare RUN does not have this: dl_run's `jp run_prog` is reached at
; dispatch_line's depth, whose `ret` returns to the prompt. SAVSTK is exactly that
; depth -- dispatch_line records it before any statement runs (basic/program.asm) -- so
; restoring it here reproduces the command path's shape from a statement context. A
; stored line's RUN"file" inherits the enclosing run_prog's anchor, which is the same
; value for the same reason.
;
; Discarding any GOSUB/FOR context between here and the prompt is intended: it is what
; RUN means.
;
; autoexec_run (below) keeps a plain `jp run_prog` deliberately: it is called from
; `init`, before the REPL, where SAVSTK has never been written, and it has no enclosing
; loop to corrupt.
;
; SAVSTK = 0 (never written) is a real entry state. ROBOCOP.DSK's boot code loads a
; BASIC program and jumps to basicint_run ($73AC) from the disk boot, before the prompt
; ever ran, so nothing wrote the anchor (the C-BIOS cold start leaves it $0000). Then
; `ld sp,(SAVSTK)` would make SP $0000, the next `ret` would take $FFFF and the machine
; would re-boot, its RAM scan leaving $F0 at every $xx00 of the loaded program
; (scratchpad/roboirq_fix9.out, fix13.out: `SP pc=6558 sp=0000 ... savstk=0000`). The
; CF-3300 runs the program. With no anchor there is no prompt depth to return to, so
; the caller's own stack stays and the program's `ret` goes to the prompt, as a cold
; start's would.
run_prog_top:
                ld      hl,(SAVSTK)
                ld      a,h
                or      l
                jr      z,rpt_cold          ; never written: no prompt depth yet
                ld      sp,hl               ; the prompt-clean depth
                jp      run_prog            ; ...its `ret` now returns to the REPL
rpt_cold:
                ld      hl,repl
                push    hl                  ; the program's end reaches the prompt
                jp      run_prog

                include "basic/cascap-body.inc"     ; cas_capture_name (shared with
                                                    ; the sub BLOAD tenant)

; --- cas_open_match: resident marshalling shim ------------------------------
; docs/spec-eviction-g5-space.md. The full name-match loop + cas_skip_data
; (com_next/com_hdr/com_cmp/csd_tok/csd_ascii/... -- basic/casmatch-body.inc) live in
; sub/casmatch.asm (SUBROM_IDX_CASMATCH), which keeps page-1 tail space free. No
; register inputs to marshal: the body reads/writes only RAM
; (CAS_WANT*/CAS_HDRNAME/CAS_HDRID) and BIOS (TAPION/TAPIN), both visible from a page-1
; tenant. This stub subrom_calls the tenant and converts its CM_STATUS byte to the
; CF-return convention (out: CF clear = matched, CAS_HDRID set / CF set = not found or
; tape error); its callers (the tape reader, MERGE "CAS:" and OPEN "CAS:", all
; sub-ROM tenants: sub2/tapeprog.asm through p1cb, sub2/filestmt.asm through p0cb) just test CF.
cas_open_match:
                ; The search skips non-matching files by reading their blocks into the tape buffer,
                ; so the buffer is set first -- channel #0's, which always exists; OPEN for input
                ; re-points it at its own channel once the file is found (files.asm oocas).
                xor     a
                call    cas_bufp_set
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CASMATCH)
                ld      a,(CM_STATUS)
                or      a
                ret     z                   ; matched -> CF clear
                scf
                ret

; --- cas_bufp_set: point the cassette buffer at channel A's record buffer -----
; The VG-8020 does all tape I/O through the channel's own 256-byte buffer: SAVE / LOAD
; "CAS:" through #0's, OPEN "CAS:" ... AS #n through #n's (measured:
; scratchpad/casbuf_probe.out). zerobas uses the channel's record buffer too (block +
; FCH_HDRSZ; the block is the reference's 9 + 256), so it needs no buffer of its own.
; The channel blocks only move on MAXFILES / CLEAR, which close every file first.
;   in: A = channel 0..MAXF. Clobbers A, BC, DE, HL, IX (fch_ctx_addr).
cas_bufp_set:
                call    fch_ctx_addr        ; HL = the channel's block
                ld      de,FCH_HDRSZ
                add     hl,de
                ld      (CAS_BUFP),hl
                ret

; --- do_tape_prog: lives in sub2/tapeprog.asm --------------------------------
; The tape program reader -- the header dispatch ($D3 tokenised / $EA ASCII), the
; tokenised line loop (ctp_begin / ctp_line / ctp_len / ctp_body, ctp_scan) and its
; error shims, ctp_done / ctp_verify_done / ctp_oom, cas_put and verify_error -- runs
; in the sub-ROM's page 1, called directly by ls_cload / ls_load / ls_run
; (sub2/loadsave.asm). The TAPIN loop is real-time; in page 1 the BIOS is mapped, so
; TAPIN is a plain call, well inside the ~1270 T of slack per byte measured. What
; it calls stays here and is reached through p1cb: cas_open_match above,
; cas_ascii_load below, the commit load_commit_prog (below, shared with the disk LOAD
; through dpl_walk), dpl_dio / dpl_err / dpl_oom, and print_msg with err_verify
; (below: err_msgtab[20] names it).

; --- dpl_walk: the disk LOAD's line walk, then the commit ---------------------
; disk.rom answered 0 with the file in place and END in CLPTR; the walk that sets
; CLPTR / CLINK is the sub ROM's lw_tenant (sub/loadwalk.asm).
dpl_walk:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LOADWALK)
                                            ; falls into the commit
; --- load_commit_prog: commit a freshly loaded program -----------------------
; The shared completion tail of both program loaders. The tape reader (sub2/tapeprog.asm
; ctp_done) reaches it through p1cb as its tail; disk_prog_load (LOAD "file") falls
; into it from dpl_walk.
; Entered with CLPTR = the store cursor just past the last line.
; Leaves CF clear = loaded, run it: the success half of the CF contract both callers
; publish. `relink`'s own carry is not a result and may not be passed off as one, which
; is what the `or a` is for.
load_commit_prog:
                ; --- write the $0000 end-of-program marker and set PRGEND ---
                ld      hl,(CLPTR)
                ld      (PRGEND),hl         ; end marker sits at the store cursor
                ld      (hl),0
                inc     hl
                ld      (hl),0
                ; (TXTTAB is left as it stands -- the load went there)

                ; --- relink: recompute every line's absolute link pointer ---
                ; The saved links were absolute addresses on the saving machine;
                ; relink (program.asm) recomputes them from the loaded bytes, so
                ; the program is now byte-identical to one typed in.
                call    relink
                call    hstke               ; LOAD, once (stke_when3.out)
                or      a                   ; CF clear: the success half of the CF
                ret                         ; contract -- loaded, run it

err_prog_mem    equ     err_mem             ; shares sl_oom's "out of memory"
                                            ; (program.asm): identical bytes.

; --- err_verify: the CLOAD? mismatch text -------------------------------------
; Printed by the tape reader's ctp_verify_error (sub2/tapeprog.asm, through p1cb
; to print_msg) and named by err_msgtab[20] (basic/missing.asm), so it stays here.
err_verify:     db      "Verify error",0

; --- cas_ascii_load: LOAD of an ASCII (SAVE"CAS:",A) cassette program --------
; Reached from do_tape_prog's header dispatch (sub2/tapeprog.asm, through p1cb, as its
; tail) when byte 0 is $EA (ASCII) instead of $D3 (tokenised). Mirrors disk ascii_load
; (files.asm): LOAD replaces the current program (new_prog), then the file is
; tokenised + stored line-by-line by the shared MERGE reader (ascii_read_lines,
; files.asm) -- the same path disk ASCII LOAD/MERGE use. The only cassette-specific
; part is the byte source: ascii_read_lines is re-pointed (ARL_GETBYTE) at
; cal_getbyte (below), a TAPIN wrapper, instead of the default fat_io_getbyte.
;
; Entry: cas_open_match has already consumed the full 16-byte header (10x $EA + 6-char
; name) and matched the requested name; cas_ascii_setup then primes data block 1.
;
; Block-buffered byte source (spec §4): TAPIN is a real-time read -- the tape keeps
; moving whether or not the CPU polls -- so tokenising between two TAPINs desyncs the
; next byte. ascii_read_lines does a full dispatch_line/tokenise/store_line per line,
; far more than enough to desync (a 34-byte file corrupted after line 1 when read
; unbuffered). So cal_getbyte serves bytes instantly from a 256-byte buffer, refilled
; (cal_refill) by a tight TAPIN*256 loop only at a block boundary -- exactly how a real
; MSX slurps a block then tokenises during the inter-block leader gap. Symmetric with
; fat_io_getbyte serving from the 512-byte FSECTOR_BUF on disk.
;
; Double-buffered (CAL_BUF / CAL_BUF2, sysvars.inc CAL_CURHI), not single: a single
; buffer's refill-on-drain calls TAPION for block N+1 only once block N is fully
; drained, i.e. after ascii_read_lines has tokenised every line block N held. The tape
; keeps playing throughout that tokenise work (requirement 2 below), so a block with
; slow-to-tokenise lines (long ones: nested parens, several keywords) lets the tape run
; past block N+1's leader before TAPION is even called -- TAPION then locks onto
; whatever cycles happen to be at the current, too-late position, which on a
; well-formed tape is misaligned data rather than a leader, and the very first TAPIN
; of that "block" fails. (A single buffer truncated a 21-line, 4-block program after
; line 50, and after line 110 once the first failure was fixed.)
;
; So every block is read one block ahead of when ascii_read_lines actually needs it:
; cas_ascii_setup primes block 1 into one buffer, then immediately (before any
; tokenising) primes block 2 into the other. Thereafter, cal_getbyte drains whichever
; buffer CAL_CURHI names, and on the byte that drains it, swaps to the other one
; (already pre-fetched -- an instant swap, no TAPION on the byte-serve path) and kicks
; off refilling the just-freed buffer with the block after next. A block's own TAPION
; therefore always fires when the block before its predecessor drains -- one whole
; block's tokenise time earlier than a single buffer gives it (see sysvars.inc's
; CAL_CURHI comment and docs/spec-cas-ascii-saveload.md).
;
; Two requirements on cal_refill:
;  (1) State lives in RAM, not on the stack, across TAPIN. TAPIN clobbers every
;      register and does not preserve a caller value pushed on the stack across it -- a
;      `push hl`/`pop hl` of the buffer pointer around TAPIN reads back the whole block
;      as $00 (confirmed: the exact same tokenised block ctp_body reads byte-perfect
;      came back all-zero through a stack-guarded loop). So the fill keeps its position
;      in CAL_CNT (RAM) and recomputes the address each byte -- the same "state in RAM
;      across a BIOS tape call" discipline do_tape_prog's ctp_body uses (it guards CLPTR
;      in RAM, not the stack; sub2/tapeprog.asm). The fill target (which buffer) lives
;      in RAM too (CAL_CURHI), for the same reason.
;  (2) The data-block TAPION must be prompt, for every block, not just block 1.
;      Deferring it past new_prog + the ascii-reader entry makes it miss the block
;      leader and fail to relock. Block 1 is primed in cas_ascii_setup, right after the
;      header skip, back-to-back like do_tape_prog; block 2 is primed immediately after
;      block 1, just as promptly. cal_getbyte's steady-state read-ahead (below) keeps
;      every later block just as prompt, one block early.
;
; cal_refill ends with TAPIOF, so the tape waits while a block is tokenised and TAPION
; restarts it at the next block's leader; the timing argument above assumes the tape
; keeps playing, and the double buffer and requirement (2) are kept as harmless margin.
; ascii_read_lines stops at the first Ctrl-Z ($1A) -- which every producer puts in the
; last real block (§0.1) -- so the reader stops before ever draining the final block,
; and the read-ahead is never asked for a non-existent block on a well-formed tape.
; `,R`/RUN is unchanged -- the caller (ls_load's LOAD"CAS:",R / ls_cload) applies
; RUNFLAG exactly as the tokenised path's `ret`.
cas_ascii_load:
                ; The program goes at `Found:`, before the data blocks are read: on the VG-8020 a
                ; Ctrl-STOP after it is an untrapped `Device I/O error` (no handler left, no line),
                ; and before it (the search) a trapped `19 in 20` (basic_probe_casrbrk's ab2).
                call    new_prog            ; LOAD replaces the current program
                ld      a,1                 ; ... so an error from here on is a
                ld      (DIRECTF),a         ; direct-mode one
                call    cas_ascii_setup     ; skip the rest of the header + prime block 1
                jp      c,dpl_dio           ; header / block-1 unreadable -> 19
                                            ; (`jp`: the $67D0 pin below puts dpl_dio out of `jr` range)
                call    cas_ascii_drive     ; read+tokenise+store via the tape source
                jp      c,dpl_direct        ; non-numbered line -> 57
                ret                         ; caller handles ,R / returns to the REPL.
                                            ; CF is already clear here (the `jp c` above did not
                                            ; take), so the ASCII success path needs no `or a`

; --- FRESTR ($67D0, MSX2 TH ch.2): free a temporary string, for code outside BASIC ---
; A Disk BASIC handler frees its string argument's temporary through it. The body is
; zb_frestr (basic/files.asm).
                ds      $67D0 - $, $00
frestr_ent:     jp      zb_frestr           ; $67D0

; --- cas_ascii_setup: prime data blocks 1 and 2 of an $EA cassette file -------
; The whole 16-byte header (id + name) is consumed upstream by cas_open_match, so this
; primes the first data block -- then, for the double buffer (see cas_ascii_load), the
; second, just as promptly, before any caller processing. Shared by cas_ascii_load
; (LOAD), merge_cas and oo_dev_cas (all of which reach it via cas_open_match).
; Leaves CAL_CURHI = CAL_BUF (block 1 is what gets served first), CAL_CNT = 0,
; and CAL_NEEDFILL reporting whether CAL_BUF2 holds a genuine block 2 (0) or the
; file was only ever one block long (1 -- fine, ascii_read_lines's Ctrl-Z stops
; it inside block 1 well before a block 2 would ever be asked for).
;   out: CF set = data block 1 read failed.
cas_ascii_setup:
                ; The body (prime block 1, then block 2 at once) is the casget tenant's op 1
                ; (sub/casmatch.asm), beside the sub ROM's own cal_refill; it answers A = $FF when
                ; block 1 is unreadable, and `rra` turns that back into this label's CF.
                ld      l,1
                call    casget_call
                rra                         ; $FF -> CF set, 0 -> CF clear
                ret

; --- cas_ascii_drive: run ascii_read_lines off the tape byte source, then stop
; the motor. Shared by cas_ascii_load (LOAD) and merge_cas (MERGE"CAS:"). The
; getbyte indirection (ARL_GETBYTE) is pointed at cal_getbyte for the read and is not
; put back: every reader points it itself first.
;   out: CF from ascii_read_lines (set = a non-blank, non-numbered line).
cas_ascii_drive:
                ld      hl,cal_getbyte
                ld      (ARL_GETBYTE),hl
                call    ascii_read_lines    ; tokenise + store; CF set = bad line
                push    af                  ; preserve the ascii_read_lines result CF
                ; (ARL_GETBYTE is not restored: every reader points it itself first --
                ; files.asm init_filechan's note.)
                call    TAPIOF              ; motor off (file fully read), as ctp_done
                pop     af
                ret     c
                ; The source ran dry before the Ctrl-Z. A tape ASCII file always ends in $1A (SAVE
                ; pads its last block), so cal_getbyte's mark 3 means the read was cut -- Ctrl-STOP in
                ; the data (TAPION / TAPIN return CF). The VG-8020 says `Device I/O error`
                ; (scratchpad/casrbrk_diag.out). Raised here, never from inside the reader.
                ld      a,(CAL_NEEDFILL)
                cp      3                   ; CF <=> not marked
                ccf                         ; CF <=> marked
                ret     nc                  ; not marked: a clean read
                jr      dpl_dio
; cal_gb_past -- cal_getbyte asked at the latched terminal EOF: answered here, no
; crossing, and MARKED (2 -> 3+): a reader that asks past the end never met the
; file's Ctrl-Z (cas_in_getbyte stops at it too), so the data stopped early.
cal_gb_past:
                inc     (hl)
                scf
                ret

; --- cal_getbyte: cassette ASCII-load byte source (D2 indirection target) ----
; Serves the next byte from whichever buffer CAL_CURHI names, at position
; CAL_CNT (0..255), instantly — no tape I/O — so the tokenise/store work
; ascii_read_lines does between calls is harmless. The byte that DRAINS a buffer
; (position wraps 255->0) swaps CAL_CURHI to the other one, which the double
; buffer guarantees is already pre-fetched (an instant swap, no TAPION on this
; path) — then kicks off refilling the just-freed buffer with the block after
; next, so a fresh block is always one full block ahead of when it's needed
; (requirement 2; see the header comment above and sysvars.inc's CAL_CURHI).
; The drained byte is parked in CAL_SAVE across that refill (requirement 1).
;   out: A = byte, CF clear; or CF set = no more data at all.
cal_getbyte:
                ; A put-back byte comes first. read_into_strscr returns the byte after a closing quote
                ; on a tape field (the VG-8020 leaves it for the next read). It rides in two cells this
                ; reader already owns, so no RAM is added (a dedicated cell would come out of program
                ; RAM on the diskless machines, which are the ones that use tape; ram-map-check's A17
                ; guards it): CAL_NEEDFILL bit 7 = held (the cell's own values are 0..2), CAL_SAVE =
                ; the byte (it parks a byte only inside a drain, never between two reads). A tape open
                ; writes CAL_NEEDFILL := 0, which drops a stale one.
                ld      hl,CAL_NEEDFILL
                bit     7,(hl)
                jr      z,cgb_tape
                res     7,(hl)
                ld      a,(CAL_SAVE)
                or      a                   ; CF clear: a byte
                ret
cgb_tape:
                ld      a,(hl)
                cp      2
                jr      nc,cal_gb_past      ; terminal EOF, latched by a prior drain
                ; Serving the byte -- and the buffer swap + the read-ahead refill on the byte that
                ; drains one -- is the casget tenant's op 0 (sub/casmatch.asm). A crosses back as the
                ; byte, and subrom_call's own `or a` is exactly this routine's "CF clear = a byte"
                ; answer, so the tail needs no conversion. The tape timing requirements above still
                ; hold: the refill runs back-to-back with the drain, one CALSLT later.
                ld      l,0
casget_call:
                call    sc_inl1             ; A = the tenant's answer, CF clear
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CASGET)
                ret

; --- cas_in_getbyte: OPEN"CAS:" FOR INPUT byte source (ARL_GETBYTE target) ----
; Wraps cal_getbyte with the sequential-file EOF rule: a Ctrl-Z ($1A) in the data
; is end-of-file (§0.1 / MSX2 TH — the same soft-EOF that ends an ASCII program,
; but here INPUT#/LINE INPUT# must STOP on it rather than treat it as a data byte,
; since a data file has no line structure). Returns CF on either a real refill
; failure (cal_getbyte CF) or the Ctrl-Z. read_into_strscr (via arl_getbyte) then
; ends the field/line exactly as it does on a disk fat_io_getbyte EOF.
;   out: A = byte, CF clear; or CF set = end of file.
cas_in_getbyte:
                call    cal_getbyte
                ; cal_getbyte's CF is the marked past-the-end (its serve path never sets it): the data
                ; stopped before the file's Ctrl-Z (cig_eof, below), i.e. a read cut by Ctrl-STOP. The
                ; VG-8020 raises 19 in the LINE INPUT # line (basic_probe_casrbrk's ib8).
                ; arl_set_src re-installs this hook at every INPUT #, so raising from here strands
                ; nothing.
                jr      c,dpl_dio
                cp      $1A
                jr      z,cig_eof           ; Ctrl-Z -> end of file
                or      a                   ; CF clear = valid byte (A = the byte)
                ret
cig_eof:
                scf
                ret

; cal_refill is not resident: cal_getbyte's refill and cas_ascii_setup reach it through
; the casget tenant (sub/casmatch.asm), which uses the sub ROM's copy in
; basic/cal-refill-body.inc.

; --- disk_prog_load: load a tokenised BASIC program from disk ----------------
; The disk analogue of do_tape_prog. The FCB at DISK_FCB is fully built (drive
; code + 8.3 name) by parse_disk_fcb. This opens the file through the disk ROM's
; BDOS FCB layer, requires the on-disk tokenised-BASIC marker ($FF), streams the
; in-memory line-link image into the stored-program area at TXTBASE, closes the
; file, relinks, and returns — leaving a loaded, current program. The caller
; decides whether to RUN it (LOAD,R) so this is reusable by RUN"filename".
;
; On-disk tokenised-BASIC format (MSX-BASIC file formats, an allowed public
; language reference; see PROVENANCE.md §disk
; LOAD): a leading marker byte $FF (BASIC_DISK_ID), then the in-memory program
; image — the same line-link chain do_tape_prog reads:
;   [link:2 LE][lineno:2 LE][tokens...][00] per line, ending in a $0000 link word.
; This is distinct from the BSAVE binary's $FE disk marker.
;
; Unlike the tape path (which has no clean end-of-data and must stop exactly at
; the $0000 end-link), the disk reader has both a real EOF (fat_io_getbyte CF=EOF)
; and the $0000 end-link. The $0000 link is the authoritative end (we stop there
; and close); an EOF encountered mid-line is a truncated/corrupt file -> error.
;
; Uses fat.asm's loader-side FAT12 engine over the standard $4010 DSKIO entry
; (disk-ROM-independent): fat_io_open (mount + find + prime) and fat_io_getbyte
; (the file byte stream). Mirrors do_tape_prog's ctp_line/ctp_body/ctp_done
; line-for-line, but sourcing bytes from fat_io_getbyte. No Close on the read side.
; CF-out contract (docs/spec-basic-runtail.md §3.2): CF clear = a program is loaded;
; CF set = the load failed and has already reported. The callers that run what was
; loaded (do_run, do_load's ,R arm) refuse on CF, so RUN"missing" runs nothing
; (measured on the CF-3300: docs/runtail-msx1-characterization.md §4).
;
; The contract is stated on this routine's own exits, not inside load_error.
; load_error is `jp`ed to from ~50 sites across files/save/print/field/format/bload/
; cload, several of which resume into their caller on purpose (see save.asm's
; bsave_opt4 header). An `scf` in load_error would change the returned CF for every
; one of them. So the failure exits below funnel through dpl_err, which calls
; load_error and sets CF itself.
disk_prog_load:
                ; (1) disk ROM slot must have been recorded by the INIT scan.
                call    diskslot_test
                jr      z,dpl_err           ; no disk ROM: no primitive has
                                            ; run, so DISKOP_OP would be stale;
                                            ; dpl_err does not read it
                ; (2) Hand the whole load to disk.rom. Mount, directory search, FAT walk and the
                ; entire byte loop live where the reference keeps them, reached through one claimed
                ; cell (spec-diskcode-eviction.md §6.6m; "we do as the reference does", §6.7). Main's
                ; side of the contract is the three lines below plus a decode: it evaluates the
                ; filespec, says which verb is asking, and commits the program that comes back.
                ;
                ; The selector goes in first: FOPEN_SEL aliases DISKOP_OP, and $FE5D is reached on
                ; paths that are not ours, so hk_dpload answers CF=0 to anything that is not exactly
                ; FOPEN_SEL_LOAD ($4C, outside DISKOP_SEL_*'s 0..7 range). Other verbs add a value
                ; each here and an arm there (§6.6n).
                ;
                ; Why chan_gate and not a bare `call H_FOPEN`: the cell is `F7 <slot> <lo> <hi> C9`;
                ; unclaimed it is a bare `ret` and the call returns with CF as we left it. chan_gate is
                ; the one place that reads that answer -- CF=0 -> ERR 5, trappable, which is what the
                ; reference gives a diskless machine. diskslot_test above still runs first, so the
                ; diskless path is unchanged.
                ld      a,FOPEN_SEL_LOAD
                call    fopen_cross           ; claimed -> disk.rom ran the whole
                                            ; load, and CLPTR/CLINK are seeded
                ; (3) decode what it did. DISKOP_STATUS, not A: that is what
                ; every other hook in hook_tab answers through (hk_files,
                ; hk_kill, hk_copy) and main already decodes it that way.
                ; (A = DISKOP_STATUS, Z iff 0 -- fopen_cross)
                jp      z,dpl_walk          ; 0 = read in place -> walk, relink, commit
                dec     a
                jp      z,df_notfound       ; 1 = not found -> ERR 53, and it
                                            ; raises: both references stop here, and
                                            ; do_run must not run the old program
                dec     a
                jr      z,ascii_load        ; 2 = not tokenised -> main re-opens
                                            ; from offset 0 and tokenises
                dec     a
                jr      nz,dpl_oom          ; 4 = out of memory
                ; 3 = mount / I-O. `call`, not `jp`: disk_error raises the mapped code when disk.rom
                ; recorded one in DISKOP_ERR (the shared DSKIO mapping) and otherwise falls to the
                ; non-raising `load error`, which must still return with CF set, the CF-out contract
                ; in this routine's header.
                call    disk_error
                scf
                ret
; The tokenised load loop is hk_dpload's, in disk.rom. Main keeps the shared commit
; (load_commit_prog, via dpl_walk), dpl_err, dpl_oom and ascii_load -- the ASCII path
; is main's because tokenising is. Not-found is disk.rom's DISKOP_STATUS = 1, decoded
; straight to df_notfound; DISKOP_OP carries the selector, so reading it as a FAT
; primitive code would be a stale-cell bug.

; dpl_err -- take the normal error path. Reached on an unexpected EOF mid-program, a
; wrong marker, an Open after the file vanished, a missing disk slot, or any
; ascii_load failure. (No Close: read side has no dirty state.)
; `call` + `scf`, not `jp`: this is the CF-set half of the CF-out contract above, and
; load_error's own return carry belongs to its other ~50 callers.
;
; Shared with the tape reader (sub2/tapeprog.asm: its ctp_bad_file reaches here through
; p1cb): every tape content-fault exit lands here (docs/spec-basic-castail.md §3.2),
; and the tape BIOS failures (search / TAPION / TAPIN) go to dpl_dio below, which
; raises 19 as the VG-8020 does. The `dpl_` prefix is therefore not disk-only.
;
; The not-found test is deliberately not here. It would read DISKOP_OP, which only
; `fatprim_bounce` writes, so on a cassette failure the cell is stale from whatever
; disk statement ran last and a broken tape would answer `File not found` (the
; VG-8020 and CF-3300 say `Device I/O error`; castail-acceptance's cas-run-brk). A
; caller that lands here gets the unchanged `load error` + CF set, never a message
; derived from DISKOP_OP.
dpl_err:
                call    load_error
                scf
                ret
; dpl_direct -- an ASCII program with a line that has no line number. Both references
; print `Direct statement in file` (57) with no line and run no handler, for LOAD and
; MERGE, from tape and from disk -- and for a BSAVE binary LOADed as a program, which
; trips the same reader guard (scratchpad/casdirect_diag.out, _disk.out, _bin.out). The
; verb has already left the run when its reader fails (LOAD at `Found:`, MERGE at
; command level), so a plain raise is direct-mode and untrapped by itself; setting
; DIRECTF and using raise_error_forced moved no row
; (scratchpad/casdirect_knives_run1.out).
dpl_direct:
                ld      a,57                ; Direct statement in file
                jp      raise_error
; dpl_dio -- a tape BIOS failure (TAPION / TAPIN / the header search returning CF: an
; I/O error or Ctrl-STOP) raises 19, `Device I/O error`, as the VG-8020 does
; (probes/basic/basic_probe_casbrk.py): typed, it prints that; under ON ERROR a LOAD /
; CLOAD / RUN "CAS:" broken mid-search reads `19 in 20`. Motor off first. The content
; faults (an unrecognised file id, CLOAD? of an ASCII file, a non-numbered line) and
; the disk arms stay on dpl_err: no row has measured them.
dpl_dio:
                call    TAPIOF
                ld      a,19                ; Device I/O error
                jp      raise_error
; dpl_oom — store overflow: leave a clean (empty) program, report "out of memory".
; Mirrors ctp_oom for the disk store-overflow case -- and is ctp_oom's tail: the
; tape reader (sub2/tapeprog.asm) reaches it through p1cb. (No Close: read side is clean.)
dpl_oom:
                call    new_prog            ; leave a clean (empty) program
                ld      a,$CC               ; out-of-memory landmark (as store_line)
                ld      (ERRMARK),a
                ld      hl,err_prog_mem
                call    print_msg
                scf                         ; CF set: a store overflow is a failed
                ret                         ; load too -- RUN"file" must not then run the
                                            ; empty program new_prog just left

; --- ascii_load — LOAD of an ASCII (SAVE",A") program ------------------------
; Reached from disk_prog_load when the first byte is not the $FF tokenised marker.
; LOAD replaces the current program (unlike MERGE, which keeps it): clear it,
; re-open the stream from offset 0 (the marker probe consumed byte 0), then
; tokenise + store each line via the shared MERGE reader (ascii_read_lines,
; files.asm). Returns to disk_prog_load's caller, which honours ,R (RUNFLAG) /
; the implicit RUN"name" exactly as the tokenised path's `ret` does. A file that
; is not line-numbered ASCII (e.g. a BSAVE binary mis-routed here) trips the
; reader's non-numbered-line guard -> load_error. Clean-room: public ASCII format,
; no reference ROM read. See basic/docs/spec-ascii-saveload.md §4.
ascii_load:
                call    new_prog            ; LOAD replaces the current program
                ; The re-open crosses to the disk side. The disk ROM already has this file open --
                ; hk_dpload read its first byte to decide the format -- so what main needs is a
                ; rewind, and asking the disk side to open it again is the rewind. Same selector and
                ; same byte source MERGE uses, because on the reference ASCII LOAD and MERGE are one
                ; mechanism: an identical 47-cell set, counts differing by at most 1 on nine of them
                ; (§8.6a).
                call    dsk_aopen           ; mount + find + prime, on the disk side
                jr      c,dpl_err           ; file vanished between opens -> error
                call    dsk_ascii_drive     ; tokenise + store; CF set = bad line
                jr      c,dpl_direct        ; non-numbered line / not an ASCII program
                                            ; -> 57, as on the CF-3300
                ret                         ; caller handles ,R / returns to the REPL
                                            ; (CF is clear here: the `jp c` above did not fire)

; --- autoexec_run: cold-start AUTOEXEC.BAS auto-run (disk/docs/autoexec-bas-spec.md) ---
; Called once from interp.asm's `init`, between the startup banner (show_title)
; and the REPL (jp repl). Public spec (MSX2 Technical Handbook, Ch.3 MSX-DOS,
; boot procedure, an allowed source): "When MSX-DOS is not invoked and DISK-BASIC
; starts, if a BASIC program named AUTOEXEC.BAS exists, it will be carried out."
; Absent / empty -> silent, normal startup (black-box characterised on
; National_CF-3300; see disk/docs/autoexec-bas-spec.md §2).
;
; This is the do_run disk pattern (do_run, above) minus the command parser, plus
; a silent presence probe up front: disk_prog_load's own not-found path raises
; (right for a typed RUN"missing", wrong for a boot-time probe that must stay
; quiet on the common no-AUTOEXEC.BAS case). The probe answers "no disk" / "not
; found" / "empty" quietly, and only a confirmed non-empty file reaches
; disk_prog_load.
; The presence probe is disk.rom's (hk_auto, through H_FOPEN with FOPEN_SEL_AUTO): it
; stages "AUTOEXECBAS" in DISK_FCB_NAME, mounts, finds and tests the size with that
; ROM's own FAT, where the CF-3300 keeps its disk BASIC. What stays here is the gate
; (diskslot_test first, so a diskless machine never meets chan_gate's ERR 5 for an
; unclaimed cell), and the load + RUN through main's own loader.
autoexec_run:
                call    diskslot_test       ; no disk ROM: silent skip (the same
                ret     z                   ; gate disk_prog_load uses)
                ld      a,FOPEN_SEL_AUTO
                call    fopen_cross         ; A = disk.rom's verdict, Z iff "run it"
                ret     nz                  ; absent / empty / no disk: silent
                ; found and non-empty -> load the tokenised program, then RUN it (clear_vars +
                ; control-flow reset), and fall through to the caller's `jp repl`. disk_prog_load
                ; opens it again on the disk side (hk_dpload: mount + find + the byte loop). A load
                ; failure is reported in there exactly as for RUN "file"; when it returns (CF set) the
                ; trailing run_prog still runs (spec §3 point 5).
                call    disk_prog_load
                jp      run_prog

; Page-1 siting: this code fills the space ahead of the $6CF3 pin, whose pad grows with
; every byte removed ahead of it. It sits here, before OPEN, so that oo_storemode's
; `jr oo_hdr_tail` across the pad does not lengthen. ctl_reloc and fch_modes_ptr are
; whole and entered only by label, with no `jr` across their edges (tools/pin_plan.py
; chunks()).
; fch_modes_ptr -- HL = &FCH_MODES[A]. A = channel. Clobbers A and HL only.
;
; The 8-bit page-local form costs 1 byte more than the obvious
; `ld e,a / ld d,0 / ld hl,FCH_MODES / add hl,de`, and buys DE preservation: callers
; that read E after the index (fch_do_close_ch's fdcc_disk `ld a,e`, and the CLOSE arm)
; do not have to depend on A == E holding at every call site.
; Relies on FCH_MODES not straddling a page boundary -- the same assumption
; fch_mode_class (basic/expr.asm) relies on.
fch_modes_ptr:
                add     a,FCH_MODES & $FF
                ld      l,a
                ld      a,FCH_MODES >> 8
                adc     a,0
                ld      h,a
                ret

; --- ctl_reloc: move the live block out of the new frame's way --------------
; Reached by a tail jump from ctl_alloc (basic/str-engine.asm), which has already set
; CSP to the frame's base (docs/spec-basic-spmerge.md §9).
;   in:  HL = the base (== the new frontier), DE = the frame size
;   out: HL = the base, CF = 0, and `ret` goes to ctl_alloc's own caller
;
; `SP` lives in this region, so a frame would otherwise land below whatever return
; addresses are in flight, and the next `ret` would pop the frame. So the block
; between `SP` and the frontier moves down by `size` and the frame takes the space
; it vacated: nothing that can `ret` is left above the frame.
;
; The block is small. Frames are only ever pushed at a statement boundary, where the
; expression evaluator has already unwound -- so it is the statement handler's own
; chain (gosub_push's `push bc` / `push hl`, a return address or two), about ten bytes,
; and it does not grow as expressions get deeper (§9.3: it is not an O(depth) copy of
; the whole stack).
;
; Sited in page 1, not beside ctl_alloc: the low region has little free space and this
; is ~40 B. The two regions share one budget but have separate ceilings, and the split
; costs one `jp` because the jump is a tail -- a `call` here would put a return
; address on the very stack this routine relocates.
ctl_reloc:
                add     hl,de               ; HL = the old frontier
                ld      b,h
                ld      c,l
                ld      hl,0
                add     hl,sp               ; HL = SP
                ld      a,c
                sub     l
                ld      c,a
                ld      a,b
                sbc     a,h
                ld      b,a                 ; BC = frontier - SP = the block length
                jr      c,ctr_done          ; SP is above the frontier: the machine
                                            ; stack and the pool are disjoint, so
                                            ; there is nothing between them to move.
                ; No empty-block test: `ldir` with BC=0 would copy 65536 bytes, but a zero length
                ; cannot occur. ctl_alloc is always called, so its caller's return address is already
                ; on the stack below the frontier, which makes the block at least two bytes.
                or      a
                sbc     hl,de               ; HL = SP - size = where the block goes
                di                          ; SP moves before the copy, so an
                                            ; interrupt landing between the two would
                                            ; push into the block being copied.
                                            ; A bare `ei` below is correct because every
                                            ; ctl_alloc caller runs with interrupts ON:
                                            ; gosub_push and the FOR push are statement
                                            ; level, and the trap record runs from
                                            ; check_traps, which rp_trapchk calls from
                                            ; the run loop -- the ISR itself only sets
                                            ; TRAPPEND and never allocates.
                ; the block between SP and the old frontier moves whole: frames and
                ; return addresses with it
                ; z80flow: ld-sp same
                ld      sp,hl
                ; SAVSTK points into the block, so it moves with it (§3 hazard 3). It is a saved SP --
                ; the depth an abort or RESUME unwinds to, and the word at it is the return address the
                ; abort's tail `ret` consumes. The block slides down by `size`, so an unadjusted SAVSTK
                ; would address the byte that used to be there and the `ret` would take a wrong word.
                ; Measured without this adjustment: an untrapped error at top level printed correctly,
                ; but the same error inside a GOSUB -- one live frame, so one relocation -- rebooted
                ; the machine.
                ld      hl,(SAVSTK)
                sbc     hl,de               ; CF is already clear -- the `sbc` that made
                                            ; the destination cannot borrow (SP > size)
                ld      (SAVSTK),hl
                ld      hl,0
                add     hl,sp               ; HL = the destination again `ld sp,de`
                                            ; is not a Z80 instruction (HL/IX/IY only),
                                            ; so the destination has to be in HL here.
                                            ; `ldir` never touches SP.
                ex      de,hl               ; DE = destination
                add     hl,de               ; HL = source (destination + size == SP)
                ldir                        ; forward copy; destination < source, so the
                                            ; overlap runs the safe way
                ei
ctr_done:
                ld      hl,(CSP)            ; the frame's base
                or      a                   ; CF = 0
                ret
