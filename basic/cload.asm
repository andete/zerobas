; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cload.asm -- resident (main page 1) support for the cassette and disk program
; loaders, plus RUN.
;
; CLOAD and LOAD themselves and the tape reader live in the sub-ROM
; (sub2/loadsave.asm, sub2/tapeprog.asm). This file keeps what they call back into:
;   * do_run: bare RUN and RUN <lineno> (RUN <name> is the sub-ROM's ls_run), and
;     run_prog_top.
;   * tape: cas_open_match (stub into the sub-ROM name-match tenant), cas_ascii_load /
;     cas_ascii_setup / cal_getbyte / cas_in_getbyte (double-buffered reader for ASCII
;     program files), and the error text strings.
;   * the load commit: load_commit_prog, dpl_walk, disk_prog_load (disk LOAD and
;     RUN "name"), ascii_load, autoexec_run.
;   * ctl_reloc, which moves the live stack block down when a control frame is
;     allocated (tail jump from ctl_alloc in str-engine.asm; CLEAR calls it too).
; cascap-body.inc is included for cas_capture_name.
;
; CLOAD and LOAD"CAS:" read a tokenised BASIC program off cassette into the
; stored-program area and make it current, as if typed. They differ only in syntax:
;   CLOAD ["filename"]      -- device implicitly cassette; optional quoted tape name.
;   LOAD "CAS:filename"     -- OPEN-style: "CAS:" explicit, then the optional name.
;
; Cassette file format (MSX2 Technical Handbook, cassette file format): two tape
; blocks, one TAPION each, as for BSAVE. A header block (10x file-id $D3 + 6-char
; name), then a data block holding the program image without the binary's 6-byte
; address header: lines of [link:2 LE][lineno:2 LE][tokens...][00] ending in a $0000
; link word (the layout at TXTBASE, see program.asm). The tape gives no end-of-data
; signal, so the reader stops exactly at the $0000 end-link and never reads past it.
; `relink` recomputes the saved absolute links after the load.
;
; CLEAN-ROOM: the file-type id ($D3) and the cassette block layout are from the
; MSX2 Technical Handbook (cassette file format, an allowed source); the in-RAM
; line-link program format and TXTBASE are this project's own / oracle-confirmed
; (program.asm, sysvars.inc). TAPION/TAPIN/TAPIOF are the documented BIOS
; contract (sysvars.inc). See PROVENANCE.md. No disassembly.

; --- CLOAD / LOAD statements ---------------------------------------------------
; ls_cload / ls_load (sub2/loadsave.asm) and the tape reader (sub2/tapeprog.asm) call
; back into the routines below through p1cb.

; --- do_run: RUN | RUN <lineno> | RUN <name expression> ---------------------
; Entry: HL -> the bytes after the RUN token.
; Dispatch on the first non-space byte:
;   end / ':'      -> bare RUN
;   LINENO_TOKEN   -> RUN <lineno> ($0E + 16-bit value): dr_lineno
;   anything else  -> RUN <name>: sub2/loadsave.asm's ls_run loads as LOAD <name> does,
;                     minus ,R, and runs at top level (it returns run_prog_top as the
;                     continuation). It clears CAS_VERIFY; only the tape reader reads it.
; Bare RUN and RUN <lineno> load nothing and stay here.
;
; The name is a string expression (docs/spec-basic-fnrun.md). The stored bytes after
; the token separate it from RUN <lineno> (rows t.runnum / t.runvar, identical on
; vg8020, cf3300 and zb):
;
;       1 RUN 30   ->  8a 20 0e 1e 00 00      RUN_TOKEN ' ' $0E + word 30
;       1 RUN A$   ->  8a 20 41 24 00         RUN_TOKEN ' ' "A$"
;
; basic/tokenise.inc emits LINENO_TOKEN ($0E) only for the number form, so a test for
; $0E separates them. A non-quote argument must not fall to `jp run_prog`: it would
; eat the argument and restart the program forever, where the CF-3300 answers
; `File not found in 30` (row n.runvar).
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
                jr      run_prog_top        ; bare RUN: the stored program, at top level

; --- dr_lineno: RUN <lineno> -- restart, then begin at the named line --------
; HL -> the $0E LINENO_TOKEN (docs/spec-basic-runline.md).
;
; A bare RUN whose CURLINE starts elsewhere. goto_resolve (interp.asm) is GOTO's tail
; (find_line_bc, ERR 8 if undefined, GOTOTGT store); run_prog_at (program.asm) is
; run_prog with GOTOTGT already set. The operand is GOTO's: $0E + line number LE.
;
; `ld sp,(SAVSTK)` is run_prog_top's half, inlined because run_prog_at is needed. It
; follows goto_resolve so an undefined line raises ERR 8 from the original depth and
; the trap sees the real stack.
dr_lineno:
                inc     hl                  ; past $0E
                ld      c,(hl)              ; target line number, LE (GOTO's grammar)
                inc     hl
                ld      b,(hl)
                call    goto_resolve        ; find_line_bc + ERR 8 + GOTOTGT := the line
                ld      sp,(SAVSTK)         ; ...then top level, as bare RUN does
                jp      run_prog_at

; --- run_prog_top: enter run_prog at top level, from a statement context ------
; (docs/spec-basic-runtail.md §3.1; docs/runtail-msx1-characterization.md.)
;
; RUN"A:name" reaches do_run as a statement inside the enclosing line's run loop. A
; plain `jp run_prog` there nests the loop and overwrites CURLINE; when the loaded
; program ends, the enclosing loop resumes on garbage and prints
; `Illegal function call in 3346` after every RUN"file"/LOAD"file",R. The reference
; prints nothing.
;
; The REPL's bare RUN (dl_run's `jp run_prog`) runs at dispatch_line's depth, whose
; `ret` returns to the prompt. SAVSTK is that depth (recorded by dispatch_line,
; basic/program.asm), so restoring it reproduces that shape. Any GOSUB/FOR context
; between here and the prompt is discarded, as RUN means.
;
; autoexec_run keeps a plain `jp run_prog`: it runs from `init`, before the REPL, with
; SAVSTK never written and no enclosing loop.
;
; SAVSTK = 0 is a real entry state: a disk boot jumping to basicint_run before the
; prompt ran (ROBOCOP.DSK; the C-BIOS cold start leaves $0000). `ld sp,(SAVSTK)` would
; then set SP = $0000, the next `ret` takes $FFFF and the machine reboots
; (scratchpad/roboirq_fix9.out, fix13.out). The CF-3300 runs the program. With no
; anchor the caller's stack stays and the program's `ret` goes to the prompt.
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
; docs/spec-eviction-g5-space.md. The name-match loop + cas_skip_data
; (basic/casmatch-body.inc) live in sub/casmatch.asm (SUBROM_IDX_CASMATCH). No register
; inputs: the body touches only RAM (CAS_WANT*/CAS_HDRNAME/CAS_HDRID) and BIOS
; (TAPION/TAPIN). This stub subrom_calls the tenant and converts CM_STATUS to CF.
;   out: CF clear = matched, CAS_HDRID set; CF set = not found or tape error.
; Callers are sub-ROM tenants (sub2/tapeprog.asm via p1cb, sub2/filestmt.asm via p0cb).
cas_open_match:
                ; The search reads non-matching files' blocks into the tape buffer, so
                ; point it at channel #0's first. OPEN for input re-points it once the
                ; file is found (files.asm oocas).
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
; Tape I/O goes through the channel's 256-byte record buffer, as on the VG-8020: SAVE /
; LOAD "CAS:" through #0's, OPEN "CAS:" AS #n through #n's (scratchpad/casbuf_probe.out).
; The buffer is block + FCH_HDRSZ, so zerobas needs none of its own. Channel blocks only
; move on MAXFILES / CLEAR, which close every file first.
;   in: A = channel 0..MAXF. Clobbers A, BC, DE, HL, IX (fch_ctx_addr).
cas_bufp_set:
                call    fch_ctx_addr        ; HL = the channel's block
                ld      de,FCH_HDRSZ
                add     hl,de
                ld      (CAS_BUFP),hl
                ret

; --- dpl_walk: the disk LOAD's line walk, then the commit ---------------------
; disk.rom answered 0 with the file in place and END in CLPTR; the walk that sets
; CLPTR / CLINK is the sub ROM's lw_tenant (sub/loadwalk.asm).
dpl_walk:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LOADWALK)
                                            ; falls into the commit
; --- load_commit_prog: commit a freshly loaded program -----------------------
; Shared tail of both program loaders: the tape reader (via p1cb) and disk_prog_load
; (falls in from dpl_walk).
;   in:  CLPTR = the store cursor just past the last line.
;   out: CF clear = loaded, run it. `relink`'s carry is not a result, hence the `or a`.
load_commit_prog:
                ; --- write the $0000 end-of-program marker and set PRGEND ---
                ld      hl,(CLPTR)
                ld      (PRGEND),hl         ; end marker sits at the store cursor
                ld      (hl),0
                inc     hl
                ld      (hl),0
                ; (TXTTAB is left as it stands -- the load went there)

                ; --- relink: recompute every line's absolute link pointer ---
                ; (the saved links are addresses from the saving machine)
                call    relink
                call    hstke               ; LOAD, once (stke_when3.out)
                or      a                   ; CF clear: loaded
                ret

err_prog_mem    equ     err_mem             ; shares sl_oom's "out of memory"
                                            ; (program.asm): identical bytes.

; --- err_verify: the CLOAD? mismatch text -------------------------------------
; Printed through p1cb by the tape reader's verify failure; named by err_msgtab[20]
; (basic/missing.asm), so it stays here.
err_verify:     db      "Verify error",0

; --- cas_ascii_load: LOAD of an ASCII (SAVE"CAS:",A) cassette program --------
; Reached through p1cb from the tape reader's header dispatch when the id byte is $EA
; instead of $D3. Mirrors disk ascii_load (files.asm): new_prog, then the shared MERGE
; reader (ascii_read_lines, files.asm) tokenises and stores line by line. Only the byte
; source differs: ARL_GETBYTE points at cal_getbyte (a TAPIN wrapper) instead of
; fat_io_getbyte.
;
; Entry: cas_open_match has consumed the 16-byte header (10x $EA + 6-char name) and
; matched the name; cas_ascii_setup then primes data block 1.
;
; Block-buffered source (docs/spec-cas-ascii-saveload.md §4): TAPIN is real-time, so
; tokenising between two TAPINs desyncs the next byte (a 34-byte file corrupted after
; line 1 when read unbuffered). cal_getbyte serves from a 256-byte buffer, refilled by
; a tight TAPIN*256 loop only at a block boundary.
;
; Double-buffered (CAL_BUF / CAL_BUF2, CAL_CURHI in sysvars.inc). A single buffer calls
; TAPION for block N+1 only after block N is drained, i.e. after every line of N was
; tokenised. With slow lines the tape runs past N+1's leader, TAPION locks onto
; misaligned data and the first TAPIN fails (a 21-line, 4-block program truncated after
; line 50). So each block is read one ahead: cas_ascii_setup primes block 1 into one
; buffer and block 2 into the other before any tokenising; cal_getbyte drains the buffer
; CAL_CURHI names, swaps to the other (pre-fetched, no TAPION on the serve path) on the
; draining byte, and refills the freed buffer with the block after next.
;
; Requirements on cal_refill:
;  (1) State lives in RAM, not on the stack, across TAPIN: it clobbers every register
;      and a pushed value reads back wrong (`push hl`/`pop hl` around TAPIN returned an
;      all-zero block). The fill position is CAL_CNT and the target buffer CAL_CURHI.
;  (2) Every data-block TAPION must be prompt: deferring it past new_prog + the reader
;      entry misses the block leader and fails to relock. Block 1 is primed in
;      cas_ascii_setup right after the header, block 2 right after it, later blocks by
;      cal_getbyte's read-ahead.
;
; cal_refill ends with TAPIOF, so the tape waits while a block is tokenised and TAPION
; restarts it at the next leader; the double buffer and (2) stay as margin.
; ascii_read_lines stops at the first Ctrl-Z ($1A), which every producer puts in the
; last real block (§0.1), so the final block is never drained and the read-ahead never
; asks for a block that does not exist. ,R/RUN is the caller's.
cas_ascii_load:
                ; The program goes at `Found:`, before the data blocks are read. On the
                ; VG-8020 a Ctrl-STOP after it is an untrapped `Device I/O error`; before
                ; it (the search), a trapped `19 in 20` (basic_probe_casrbrk's ab2).
                call    new_prog            ; LOAD replaces the current program
                ld      a,1                 ; ... so an error from here on is a
                ld      (DIRECTF),a         ; direct-mode one
                call    cas_ascii_setup     ; skip the rest of the header + prime block 1
                jp      c,dpl_dio           ; header / block-1 unreadable -> 19
                                            ; `jp`: dpl_dio is out of `jr` range (the $67D0 pin below)
                call    cas_ascii_drive     ; read+tokenise+store via the tape source
                jp      c,dpl_direct        ; non-numbered line -> 57
                ret                         ; caller handles ,R / returns to the REPL; CF is clear here

; --- FRESTR ($67D0, MSX2 TH ch.2): free a temporary string, for code outside BASIC ---
; A Disk BASIC handler frees its string argument's temporary through it. Body: zb_frestr
; (basic/files.asm).
                ds      $67D0 - $, $00
frestr_ent:     jp      zb_frestr           ; $67D0

; --- cas_ascii_setup: prime data blocks 1 and 2 of an $EA cassette file -------
; The header (id + name) is already consumed by cas_open_match. Primes block 1, then
; block 2 at once for the double buffer (see cas_ascii_load). Shared by cas_ascii_load,
; merge_cas and oo_dev_cas.
; Leaves CAL_CURHI = CAL_BUF, CAL_CNT = 0, and CAL_NEEDFILL = 0 if CAL_BUF2 holds a real
; block 2, 1 if the file is one block long (ascii_read_lines's Ctrl-Z stops it inside
; block 1).
;   out: CF set = data block 1 read failed.
cas_ascii_setup:
                ; The body is the casget tenant's op 1 (sub/casmatch.asm). It answers
                ; A = $FF when block 1 is unreadable; `rra` turns that into CF.
                ld      l,1
                call    casget_call
                rra                         ; $FF -> CF set, 0 -> CF clear
                ret

; --- cas_ascii_drive: run ascii_read_lines off the tape byte source, stop the motor.
; Shared by cas_ascii_load and merge_cas. ARL_GETBYTE is left pointing at cal_getbyte;
; every reader sets it itself first.
;   out: CF from ascii_read_lines (set = a non-blank, non-numbered line).
cas_ascii_drive:
                ld      hl,cal_getbyte
                ld      (ARL_GETBYTE),hl
                call    ascii_read_lines    ; tokenise + store; CF set = bad line
                push    af                  ; preserve the ascii_read_lines result CF
                call    TAPIOF              ; motor off (file fully read), as ctp_done
                pop     af
                ret     c
                ; The source ran dry before the Ctrl-Z. A tape ASCII file always ends in
                ; $1A, so cal_getbyte's mark 3 means a read cut by Ctrl-STOP: raise
                ; Device I/O error, as the VG-8020 (scratchpad/casrbrk_diag.out). Raised
                ; here, never from inside the reader.
                ld      a,(CAL_NEEDFILL)
                cp      3                   ; CF <=> not marked
                ccf                         ; CF <=> marked
                ret     nc                  ; not marked: a clean read
                jr      dpl_dio
; cal_gb_past -- cal_getbyte asked at the latched terminal EOF: answer without crossing
; and mark (2 -> 3+). A reader that asks past the end never met the Ctrl-Z, so the data
; stopped early.
cal_gb_past:
                inc     (hl)
                scf
                ret

; --- cal_getbyte: cassette ASCII-load byte source (ARL_GETBYTE target) ------------
; Serves the byte at CAL_CNT (0..255) of the buffer CAL_CURHI names, with no tape I/O.
; The byte that drains a buffer (position wraps) swaps CAL_CURHI to the pre-fetched
; other buffer and refills the freed one with the block after next (requirement 2 in
; cas_ascii_load). That byte is parked in CAL_SAVE across the refill (requirement 1).
;   out: A = byte, CF clear; or CF set = no more data at all.
cal_getbyte:
                ; A put-back byte comes first: read_into_strscr returns the byte after a
                ; closing quote on a tape field (as the VG-8020 leaves it for the next
                ; read). It rides in cells this reader already owns, so no RAM is added
                ; (ram-map-check's A17 guards that): CAL_NEEDFILL bit 7 = held (its own
                ; values are 0..2), CAL_SAVE = the byte (parked only inside a drain). A
                ; tape open writes CAL_NEEDFILL := 0, dropping a stale one.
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
                ; The serve and, on a draining byte, the swap + read-ahead refill are the
                ; casget tenant's op 0 (sub/casmatch.asm). A returns as the byte, and
                ; subrom_call's `or a` gives CF clear = a byte, so no conversion. The
                ; refill runs back-to-back with the drain, as the timing needs.
                ld      l,0
casget_call:
                call    sc_inl1             ; A = the tenant's answer, CF clear
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CASGET)
                ret

; --- cas_in_getbyte: OPEN"CAS:" FOR INPUT byte source (ARL_GETBYTE target) ----
; Wraps cal_getbyte with the sequential-file EOF rule: a Ctrl-Z ($1A) in the data is
; end of file (§0.1 / MSX2 TH), so INPUT#/LINE INPUT# stop on it instead of reading it
; as data. read_into_strscr (via arl_getbyte) then ends the field/line as on a disk EOF.
;   out: A = byte, CF clear; or CF set = end of file.
cas_in_getbyte:
                call    cal_getbyte
                ; cal_getbyte's CF is the marked past-the-end: the data stopped before
                ; the file's Ctrl-Z, i.e. a read cut by Ctrl-STOP. The VG-8020 raises 19
                ; in the LINE INPUT # line (basic_probe_casrbrk's ib8). arl_set_src
                ; re-installs this hook at every INPUT #, so raising strands nothing.
                jr      c,dpl_dio
                cp      $1A
                jr      z,cig_eof           ; Ctrl-Z -> end of file
                or      a                   ; CF clear = valid byte (A = the byte)
                ret
cig_eof:
                scf
                ret

; cal_refill is not resident: the casget tenant (sub/casmatch.asm) uses the sub ROM's
; copy (basic/cal-refill-body.inc).

; --- disk_prog_load: load a tokenised BASIC program from disk ----------------
; The disk analogue of the tape reader. DISK_FCB is fully built (drive code + 8.3 name)
; by parse_disk_fcb. Loads the program into the stored-program area, relinks, and
; returns with it current. The caller decides whether to RUN it (LOAD,R; RUN"filename").
;
; On-disk format (MSX-BASIC file formats, an allowed public language reference; see
; PROVENANCE.md §disk LOAD): a marker byte $FF (BASIC_DISK_ID), then the in-memory
; line-link image as on tape, ending in a $0000 link word. Distinct from the BSAVE
; binary's $FE marker.
;
; CF-out contract (docs/spec-basic-runtail.md §3.2): CF clear = a program is loaded;
; CF set = the load failed and has already reported. The callers that run the program
; (do_run, do_load's ,R arm) refuse on CF, so RUN"missing" runs nothing (CF-3300,
; docs/runtail-msx1-characterization.md §4).
;
; The contract is stated on this routine's own exits, not in load_error: load_error is
; `jp`ed to from ~50 sites, several of which resume into their caller on purpose (see
; save.asm's bsave_opt4 header), so an `scf` there would change their CF. The failure
; exits funnel through dpl_err, which calls load_error and sets CF itself.
disk_prog_load:
                ; (1) disk ROM slot must have been recorded by the INIT scan.
                call    diskslot_test
                jr      z,dpl_err           ; no disk ROM
                ; (2) Hand the whole load to disk.rom: mount, directory search, FAT walk
                ; and byte loop, reached through one claimed cell (spec-diskcode-eviction.md
                ; §6.6m, §6.7). Main evaluates the filespec, says which verb is asking, and
                ; commits the program that comes back.
                ;
                ; The selector goes in first: FOPEN_SEL aliases DISKOP_OP and $FE5D is
                ; reached on paths that are not ours, so hk_dpload answers CF=0 to anything
                ; but FOPEN_SEL_LOAD ($4C, outside DISKOP_SEL_*'s 0..7). Other verbs add a
                ; value each here and an arm there (§6.6n).
                ;
                ; chan_gate, not a bare `call H_FOPEN`: the cell is `F7 <slot> <lo> <hi>
                ; C9`; unclaimed it is a bare `ret` and CF is unchanged. chan_gate reads
                ; that answer: CF=0 -> trappable ERR 5, as the reference gives a diskless
                ; machine. diskslot_test above runs first, so the diskless path is unchanged.
                ld      a,FOPEN_SEL_LOAD
                call    fopen_cross           ; claimed -> disk.rom ran the whole
                                            ; load, and CLPTR/CLINK are seeded
                ; (3) decode DISKOP_STATUS (A, Z iff 0 -- fopen_cross), as every hook in
                ; hook_tab does (hk_files, hk_kill, hk_copy).
                jp      z,dpl_walk          ; 0 = read in place -> walk, relink, commit
                dec     a
                jp      z,df_notfound       ; 1 = not found -> ERR 53 (raises)
                dec     a
                jr      z,ascii_load        ; 2 = not tokenised -> main re-opens from offset 0
                dec     a
                jr      nz,dpl_oom          ; 4 = out of memory
                ; 3 = mount / I-O. `call`, not `jp`: disk_error raises the mapped code when
                ; disk.rom recorded one in DISKOP_ERR, else falls to the non-raising
                ; `load error`, which must still return with CF set (the CF-out contract).
                call    disk_error
                scf
                ret
; The tokenised load loop is hk_dpload's, in disk.rom. Main keeps the commit
; (load_commit_prog, via dpl_walk), dpl_err, dpl_oom and ascii_load (tokenising is
; main's). Not-found is DISKOP_STATUS = 1, decoded straight to df_notfound. DISKOP_OP
; carries the selector, so reading it as a FAT primitive code would be stale.

; dpl_err -- the normal error path: an unexpected EOF mid-program, a wrong marker, an
; Open after the file vanished, a missing disk slot, or any ascii_load failure. No Close
; (the read side has no dirty state). `call` + `scf`, not `jp`: the CF-set half of the
; CF-out contract; load_error's own carry belongs to its other callers.
;
; Also the exit for every tape content fault (the tape reader reaches it through p1cb,
; docs/spec-basic-castail.md §3.2), so `dpl_` is not disk-only. Tape BIOS failures go to
; dpl_dio.
;
; No not-found test here: it would read DISKOP_OP, which only fatprim_bounce writes, so
; a broken tape would answer `File not found` from a stale cell. Both references say
; `Device I/O error` (castail-acceptance's cas-run-brk).
dpl_err:
                call    load_error
                scf
                ret
; dpl_direct -- an ASCII program with a line that has no line number. Both references
; print `Direct statement in file` (57), with no line and no handler run, for LOAD and
; MERGE from tape and disk, and for a BSAVE binary LOADed as a program
; (scratchpad/casdirect_diag.out, _disk.out, _bin.out). The verb has already left the
; run when its reader fails, so a plain raise is direct-mode and untrapped; DIRECTF +
; raise_error_forced moved no row (scratchpad/casdirect_knives_run1.out).
dpl_direct:
                ld      a,57                ; Direct statement in file
                jp      raise_error
; dpl_dio -- a tape BIOS failure (TAPION / TAPIN / the header search returning CF: I/O
; error or Ctrl-STOP) raises 19, `Device I/O error`, as the VG-8020
; (probes/basic/basic_probe_casbrk.py). Under ON ERROR a LOAD / CLOAD / RUN "CAS:" broken
; mid-search reads `19 in 20`. Motor off first. Content faults (unrecognised file id,
; CLOAD? of an ASCII file, a non-numbered line) and the disk arms stay on dpl_err: no
; row measures them.
dpl_dio:
                call    TAPIOF
                ld      a,19                ; Device I/O error
                jp      raise_error
; dpl_oom -- store overflow: report "out of memory" with an empty program. Also the tape
; reader's out-of-memory tail (through p1cb). No Close.
dpl_oom:
                call    new_prog            ; leave a clean (empty) program
                ld      a,$CC               ; out-of-memory landmark (as store_line)
                ld      (ERRMARK),a
                ld      hl,err_prog_mem
                call    print_msg
                scf                         ; CF set: a failed load, so RUN"file" does not run the empty program
                ret

; --- ascii_load -- LOAD of an ASCII (SAVE",A") program ------------------------
; Reached from disk_prog_load when the first byte is not the $FF marker. LOAD replaces
; the current program (MERGE does not): new_prog, re-open the stream from offset 0 (the
; marker probe consumed byte 0), then tokenise + store each line via the shared MERGE
; reader (ascii_read_lines, files.asm). A file with a non-numbered line (e.g. a BSAVE
; binary) trips the reader's guard -> dpl_direct. The caller honours ,R (RUNFLAG) or the
; implicit RUN"name". Clean-room: public ASCII format, no reference ROM read. See
; basic/docs/spec-ascii-saveload.md §4.
ascii_load:
                call    new_prog            ; LOAD replaces the current program
                ; The re-open crosses to the disk side. disk.rom already has the file open
                ; (hk_dpload read its first byte to pick the format), so opening it again
                ; is the rewind. Same selector and byte source as MERGE: on the reference
                ; ASCII LOAD and MERGE are one mechanism (§8.6a).
                call    dsk_aopen           ; mount + find + prime, on the disk side
                jr      c,dpl_err           ; file vanished between opens -> error
                call    dsk_ascii_drive     ; tokenise + store; CF set = bad line
                jr      c,dpl_direct        ; non-numbered line / not ASCII -> 57, as on the CF-3300
                ret                         ; caller handles ,R / returns to the REPL; CF is clear here

; --- autoexec_run: cold-start AUTOEXEC.BAS auto-run (disk/docs/autoexec-bas-spec.md) ---
; Called once from interp.asm's `init`, between show_title and `jp repl`. Public spec
; (MSX2 Technical Handbook, Ch.3 MSX-DOS, boot procedure, an allowed source): "When
; MSX-DOS is not invoked and DISK-BASIC starts, if a BASIC program named AUTOEXEC.BAS
; exists, it will be carried out." Absent / empty -> silent, normal startup
; (black-box characterised on National_CF-3300; disk/docs/autoexec-bas-spec.md §2).
;
; The do_run disk pattern minus the parser, plus a silent presence probe:
; disk_prog_load's not-found path raises, which is wrong for a boot-time probe, so the
; probe is disk.rom's hk_auto (H_FOPEN with FOPEN_SEL_AUTO). diskslot_test runs first,
; so a diskless machine never meets chan_gate's ERR 5 for an unclaimed cell.
autoexec_run:
                call    diskslot_test       ; no disk ROM: silent skip
                ret     z
                ld      a,FOPEN_SEL_AUTO
                call    fopen_cross         ; A = disk.rom's verdict, Z iff "run it"
                ret     nz                  ; absent / empty / no disk: silent
                ; found and non-empty -> disk_prog_load (hk_dpload: mount + find + byte
                ; loop), then RUN it (clear_vars + control-flow reset) and fall through to
                ; the caller's `jp repl`. A load failure is reported inside, as for
                ; RUN "file"; when it returns (CF set) the trailing run_prog still runs
                ; (spec §3 point 5).
                call    disk_prog_load
                jp      run_prog

; Page-1 siting: this code fills the space ahead of the $6CF3 pin, whose pad grows with
; every byte removed ahead of it, and sits before OPEN so oo_storemode's
; `jr oo_hdr_tail` across the pad does not lengthen. ctl_reloc and fch_modes_ptr are
; whole and entered only by label, with no `jr` across their edges (tools/pin_plan.py
; chunks()).
; fch_modes_ptr -- HL = &FCH_MODES[A]. A = channel. Clobbers A and HL only.
;
; The 8-bit page-local form costs 1 byte more than `ld e,a / ld d,0 / ld hl,FCH_MODES /
; add hl,de` but preserves DE: callers that read E after the index (fch_do_close_ch's
; fdcc_disk `ld a,e`, the CLOSE arm) need not rely on A == E.
; Relies on FCH_MODES not straddling a page boundary, as fch_mode_class (basic/expr.asm)
; does.
fch_modes_ptr:
                add     a,FCH_MODES & $FF
                ld      l,a
                ld      a,FCH_MODES >> 8
                adc     a,0
                ld      h,a
                ret

; --- ctl_reloc: move the live block out of the new frame's way --------------
; Tail-jumped from ctl_alloc (basic/str-engine.asm), which has set CSP to the frame's
; base (docs/spec-basic-spmerge.md §9).
;   in:  HL = the base (== the new frontier), DE = the frame size
;   out: HL = the base, CF = 0, and `ret` goes to ctl_alloc's own caller
;
; `SP` lives in this region, so a frame would land below the return addresses in flight
; and the next `ret` would pop the frame. The block between `SP` and the frontier moves
; down by `size` and the frame takes the space it vacated.
;
; The block is small (§9.3): frames are pushed at a statement boundary, where the
; expression evaluator has unwound, so it is the handler's own chain (gosub_push's
; `push bc` / `push hl`, a return address or two), about ten bytes, independent of
; expression depth.
;
; Sited in page 1, not beside ctl_alloc: the low region has little free space and this
; is ~40 B. The regions share one budget but have separate ceilings. The split costs one
; `jp`, a tail: a `call` would push a return address on the stack being relocated.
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
                jr      c,ctr_done          ; SP above the frontier: nothing between them to move
                ; No empty-block test: `ldir` with BC=0 would copy 65536 bytes, but the block
                ; is at least two bytes (ctl_alloc's caller's return address is on the stack
                ; below the frontier).
                or      a
                sbc     hl,de               ; HL = SP - size = where the block goes
                di                          ; SP first: an interrupt must not push into the block
                ; The bare `ei` below is correct: every ctl_alloc caller runs with
                ; interrupts on (gosub_push and the FOR push at statement level; the trap
                ; record from check_traps via rp_trapchk; the ISR only sets TRAPPEND).
                ; The block between SP and the old frontier moves whole, frames and return
                ; addresses with it.
                ; z80flow: ld-sp same
                ld      sp,hl
                ; SAVSTK points into the block, so it moves with it (§3 hazard 3). It is a
                ; saved SP, the depth an abort or RESUME unwinds to; the abort's tail `ret`
                ; pops the word at it. Unadjusted, the `ret` takes a wrong word: an untrapped
                ; error at top level printed correctly, but inside a GOSUB (one live frame)
                ; the machine rebooted.
                ld      hl,(SAVSTK)
                sbc     hl,de               ; CF clear: the `sbc` above cannot borrow (SP > size)
                ld      (SAVSTK),hl
                ld      hl,0
                add     hl,sp               ; HL = the destination again (`ld sp,de` does not exist)
                ex      de,hl               ; DE = destination
                add     hl,de               ; HL = source (destination + size == SP)
                ldir                        ; forward copy: destination < source, so the overlap is safe
                ei
ctr_done:
                ld      hl,(CSP)            ; the frame's base
                or      a                   ; CF = 0
                ret
