; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cload.asm -- resident (main page 1) support for the cassette and disk program
; loaders, plus RUN.
;
; CLOAD and LOAD themselves and the tape reader live in the sub-ROM
; (sub/loadsave.asm, sub/tapeprog.asm). This file keeps what they call back into:
; do_run / run_prog_top, the cassette ASCII reader (cas_ascii_load, cas_file0,
; cas_in_getbyte, cas_get), the load commit (load_commit_prog, dpl_walk, disk_prog_load,
; ascii_load, autoexec_run), and ctl_reloc (tail jump from for_alloc in
; str-engine.asm; CLEAR calls it too). cascap-body.inc is included for cas_capture_name.
;
; CLOAD and LOAD"CAS:" read a tokenised BASIC program off cassette into the
; stored-program area and make it current, as if typed:
;   CLOAD ["filename"]      -- device implicitly cassette; optional quoted tape name.
;   LOAD "CAS:filename"     -- OPEN-style: "CAS:" explicit, then the optional name.
;
; Cassette file format (MSX2 Technical Handbook, cassette file format): two tape
; blocks, one TAPION each, as for BSAVE. A header block (10x file-id $D3 + 6-char
; name), then a data block holding the program image without the binary's 6-byte
; address header: lines of [link:2 LE][lineno:2 LE][tokens...][00] ending in a $0000
; link word (the layout at TXTBASE, see program.asm). The tape gives no end-of-data
; signal, so the reader stops exactly at the $0000 end-link. `relink` recomputes the
; saved absolute links after the load.
;
; Clean-room: the file-type id ($D3) and the cassette block layout are from the
; MSX2 Technical Handbook (cassette file format, an allowed source); the in-RAM
; line-link program format and TXTBASE are this project's own / oracle-confirmed
; (program.asm, sysvars.inc). TAPION/TAPIN/TAPIOF are the documented BIOS
; contract (sysvars.inc). See PROVENANCE.md. No disassembly.

; --- CLOAD / LOAD statements ---------------------------------------------------
; ls_cload / ls_load (sub/loadsave.asm) and the tape reader (sub/tapeprog.asm) call
; back into the routines below through p1cb.

; --- do_run: RUN | RUN <lineno> | RUN <name expression> ---------------------
; in: HL -> the bytes after the RUN token.
; Dispatch on the first non-space byte:
;   end / ':'      -> bare RUN
;   LINENO_TOKEN   -> RUN <lineno> ($0E + 16-bit value): dr_lineno
;   anything else  -> RUN <name>: sub/loadsave.asm's ls_run loads as LOAD <name> does,
;                     minus ,R, and runs at top level (it returns run_prog_top as the
;                     continuation). It clears CASVFY.
; Bare RUN and RUN <lineno> load nothing and stay here.
;
; The name is a string expression (docs/spec-basic-fnrun.md). The stored bytes after
; the token separate it from RUN <lineno>, identical on the VG-8020 and CF-3300:
;
;       1 RUN 30   ->  8a 20 0e 1e 00 00      RUN_TOKEN ' ' $0E + word 30
;       1 RUN A$   ->  8a 20 41 24 00         RUN_TOKEN ' ' "A$"
;
; basic/tokenise.inc emits LINENO_TOKEN ($0E) only for the number form, so a test for
; $0E separates them. A non-quote argument must not fall to `jp run_prog`: it would
; eat the argument and restart the program forever, where the CF-3300 answers
; `File not found in 30`.
ex_run:
                inc     hl                  ; HL -> args (past the RUN token)
do_run:
                call    skipsp_test ; A = the first non-space byte
                jr      z,dr_stored         ; end of statement -> bare RUN
                cp      COLON
                jr      z,dr_stored         ; `RUN : ...`      -> bare RUN
                call    is_lref             ; RUN <lineno>
                jr      z,dr_lineno         ; start at that line
                ld      c,RUN_TOKEN         ; RUN <name>: sub-ROM tenant (ls_tenant)
                jp      ex_ls               ; HL on the name
dr_stored:
                jr      run_prog_top        ; bare RUN: the stored program, at top level

; --- dr_lineno: RUN <lineno> -- restart, then begin at the named line --------
; in: HL -> the line reference (docs/spec-basic-runline.md).
;
; A bare RUN that starts elsewhere. The variables, the handler and the CONT point go before
; the line is looked for, so they are gone after `RUN 15` with no line 15 too.
; `ld sp,(SAVSTK)` is run_prog_top's half; it follows jump_line so an undefined line
; raises ERR 8 from the original depth.
dr_lineno:
                push    hl
                call    run_reset
                pop     hl
                call    jump_line
                ld      sp,(SAVSTK)         ; ...then top level, as bare RUN does
                jp      run_prog_at

; --- run_prog_top: enter run_prog at top level, from a statement context ------
; (docs/spec-basic-runtail.md §3.1; docs/runtail-msx1-characterization.md.)
;
; RUN"A:name" reaches do_run as a statement inside the enclosing line's run loop. A
; plain `jp run_prog` there would nest the loop and overwrite SAVSTK, and the
; enclosing loop would resume on garbage when the loaded program ends. The reference
; prints nothing.
;
; The REPL's bare RUN (dl_run's `jp run_prog`) runs at dispatch_line's depth, whose
; `ret` returns to the prompt. SAVSTK is that depth (recorded by dispatch_line,
; basic/program.asm), so restoring it reproduces that shape. Any GOSUB/FOR context
; between here and the prompt is discarded, as RUN means.
;
; autoexec_run does not come here directly: it hands the disk ROM's RUN"AUTOEXEC.BAS line to
; dispatch_line, as a typed line, so SAVSTK is written first.
;
; SAVSTK = 0 is a real entry state (a disk boot jumping to basicint_run before the
; prompt ran; the C-BIOS cold start leaves $0000). `ld sp,(SAVSTK)` would set
; SP = $0000, the next `ret` would take $FFFF and the machine would reboot. The
; CF-3300 runs the program. With no anchor the caller's stack stays and the program's
; `ret` goes to the prompt.
; Evidence: evidence/roboirq_fix9.out.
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

                include "basic/cascap-body.inc"     ; cas_capture_name, shared with the sub BLOAD tenant

; --- cas_open_match: resident marshalling shim ------------------------------
; docs/spec-eviction-g5-space.md. The name-match loop + cas_skip_data
; (basic/casmatch-body.inc) live in sub/casmatch.asm (SUBROM_IDX_CASMATCH). No register
; inputs: the body touches only RAM (CAS_WANT*/CAS_HDRNAME/CAS_HDRID) and BIOS
; (TAPION/TAPIN). This stub calls the tenant and converts CM_STATUS to CF.
;   out: CF clear = matched, CAS_HDRID set; CF set = not found or tape error.
; Callers are sub-ROM tenants (sub/tapeprog.asm via p1cb, sub/filestmt.asm via p0cb).
cas_open_match:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CASMATCH)
                ld      a,(CM_STATUS)
                or      a
                ret     z                   ; matched -> CF clear
                scf
                ret

; --- cas_file0: file 0 as a file on tape, for LOAD, MERGE and SAVE. PTRFIL = its block; nothing read or written yet.
cas_file0:
                xor     a
                call    ms_blkptr           ; HL = the block
                ld      de,FL_DEV
                add     hl,de
                ld      (hl),$FF            ; CAS:
                inc     hl
                inc     hl                  ; +6, the position
                xor     a
                ld      (hl),a
                ld      (CASPRV),a          ; no byte held
                ret

; --- load_commit_prog: commit a freshly loaded program -----------------------
; The tape reader's (via p1cb); a disk ROM's LOAD is adopted at NEWSTT (newstt_adopt).
;   in:  CLPTR = the store cursor just past the last line.
;   out: CF clear = loaded, run it. `relink`'s carry is not a result, hence the `or a`.
load_commit_prog:
                ; --- write the $0000 end-of-program marker and set VARTAB ---
                ld      hl,(CLPTR)
                ld      (hl),0
                inc     hl
                ld      (hl),0
                inc     hl
                ld      (VARTAB),hl
                ; (TXTTAB is left as it stands -- the load went there)

                ; --- relink: recompute every line's absolute link pointer ---
                ; (the saved links are addresses from the saving machine)
                call    relink
                call    hstke               ; LOAD, once
                or      a                   ; CF clear: loaded
                ret

err_prog_mem    equ     err_mem             ; shares sl_oom's "Out of memory"
                                            ; (program.asm): identical bytes.

; --- cas_ascii_load: LOAD of an ASCII (SAVE"CAS:",A) cassette program --------
; Reached through p1cb from the tape reader's header dispatch when the id byte is $EA
; instead of $D3. Mirrors disk ascii_load: new_prog, then the shared MERGE reader
; (ascii_read_lines, files.asm) tokenises and stores line by line; only the byte source
; differs (cas_in_getbyte, in ARL_GETBYTE). ,R/RUN is the caller's.
; Entry: cas_open_match has consumed the 16-byte header and matched the name.
;
; A file on tape comes in blocks of 256 bytes, each with a leader of its own, so a block is read whole into the file's
; buffer (cas_get) and the motor stops after it: the tape waits while a line is tokenised. ascii_read_lines stops at the
; Ctrl-Z, which every writer puts in the last block, so no block is asked for that is not there.
cas_ascii_load:
                ; The program goes at `Found:`, before the data blocks are read. On the VG-8020 a
                ; Ctrl-STOP after it is an untrapped `Device I/O error`; before it (the search), a
                ; trapped `19 in 20`.
                call    new_prog            ; LOAD replaces the current program
                call    curlin_direct       ; ... so an error from here on is a direct-mode one
                call    cas_ascii_drive     ; read+tokenise+store via the tape source
                jp      c,dpl_direct        ; non-numbered line -> 57
                ret                         ; caller handles ,R / returns to the REPL; CF is clear here

; newstt_go -- NEWSTT ($4601) for code outside BASIC (basic/vars.asm). That code may have loaded a program first
; (a disk ROM's H.BINL sets VARTAB and has the lines relinked at $4253); newstt_line (basic/field.asm) follows
; CURLIN. Then the statement runs.
newstt_go:
                push    hl
                ld      hl,(ARYTAB)
                ld      de,(VARTAB)
                rst     $20
                call    c,relink            ; one that left that out: the variables still begin inside its text
                call    newstt_line
                pop     hl
                call    exec_stmt           ; HL on ':' -> the next statement; on the end -> back here
                jp      rp_ran              ; as after rp_exec's own `call exec`
nsg_dir:                                    ; a direct line (newstt_line): run, then the prompt
                call    exec_stmt
                jp      repl

; A Disk BASIC handler frees its string argument's temporary through it (MSX2
; Technical Handbook ch.2). Body: zb_frestr (basic/files.asm).
                ds      $67D0 - $, $00
frestr_ent:     jp      zb_frestr           ; $67D0

; --- cas_ascii_drive: the ASCII program on tape, its header read, into the program (LOAD, MERGE). A read that fails is
; Device I/O error (cas_get).
;   out: CF from ascii_read_lines (set = a non-blank, non-numbered line).
cas_ascii_drive:
                call    cas_file0
                ld      hl,cas_in_getbyte
                ld      (ARL_GETBYTE),hl
                call    ascii_read_lines    ; (the motor stops after every block)
                push    af
                call    out_scr             ; no file is in use any more
                pop     af
                ret

; cas_get -- the next byte of the tape's file whose block is at HL: A, CF clear; CF set = the end, a Ctrl-Z, which
; stays the next byte. As MS-BASIC keeps it: +6 = the position in the 256-byte buffer behind the header, 0 = the next
; block has to be read first; CASPRV = a byte that was read and given back, 0 = none (so a zero byte given back is
; lost). A failing read (Ctrl-STOP) is Device I/O error. cas_in_getbyte: the file PTRFIL names. Clobbers BC, DE, HL.
; Evidence: evidence/tapecells_probe.out.
cas_in_getbyte:
                ld      hl,(PTRFIL)
cas_get:
                ex      de,hl
                ld      hl,CASPRV
                ld      a,(hl)
                ld      (hl),0
                or      a
                jr      nz,cg_got
                ld      hl,6
                add     hl,de               ; HL = the position's address
                ld      a,(hl)
                push    hl
                inc     hl
                inc     hl
                inc     hl                  ; the buffer
                or      a
                call    z,cal_refill
                pop     hl
                jr      c,dpl_dio
                ld      e,(hl)
                inc     (hl)
                inc     hl
                inc     hl
                inc     hl
                ld      d,0
                add     hl,de
                ld      a,(hl)
cg_got:
                cp      $1A
                scf
                jr      z,cas_hold
                or      a                   ; CF clear
                ret
; cas_hold -- A = the byte to read again. Flags and A kept.
cas_hold:
                ld      (CASPRV),a
                ret

                include "basic/cal-refill-body.inc"  ; cal_refill

; --- disk_prog_load: LOAD / RUN of a program from disk ------------------------
; DISK_FCB holds the drive and the 8.3 name (parse_disk_fcb). File 0 is opened with H.NULO as MS-BASIC opens
; it (ms_load_open); a tokenised file goes to the disk ROM's H.BINL, which loads it and never returns here
; (docs/archive/disk/disk-basic-hooks.md, "Hooks that never return"); an ASCII one is read here, line by line.
; CF-out contract for the ASCII path (docs/spec-basic-runtail.md §3.2): CF clear = loaded, CF set = failed
; and reported; the callers that run the program refuse on CF.
disk_prog_load:
                call    ms_load_open        ; NULO; its errors (53, 56, ...) raise there
                jr      z,ascii_load        ; not tokenised
                ; A tokenised program: H.BINL loads it in place and ends the statement through a direct-mode
                ; `:RUN` (FILNAM+0 = $FF) or `:CLEAR` (0), which newstt (basic/vars.asm) adopts. Unclaimed:
                ; Bad file name, as the reference.
                ld      a,(RUNFLAG)
                neg                         ; 1 -> $FF
                ld      (FILNAM),a
                ld      a,56
                or      a                   ; the word under H.BINL's return is an AF, as MS-BASIC pushes it: a real
                push    af                  ; disk ROM loads with Z clear and answers 61 (MERGE) with Z set
                call    H_BINL              ; PTRFIL = file 0's block (ms_load_open)
                pop     af
                jp      raise_error

; dpl_direct -- an ASCII program with a line that has no line number. Both references
; print `Direct statement in file` (57) with no line, for LOAD and MERGE from tape and
; disk, and for a BSAVE binary LOADed as a program. (A MERGE's `ON ERROR GOTO` gets it, ERL 65535.) The verb has
; already left the run when its reader fails, so a plain raise is direct-mode and
; untrapped.
; Evidence: evidence/casdirect_diag.out, evidence/casdirect_knives_run1.out.
dpl_direct:
                ld      a,57                ; Direct statement in file
                jp      raise_error
; dpl_dio -- a tape BIOS failure (TAPION / TAPIN / the header search returning CF: I/O
; error or Ctrl-STOP) raises 19, `Device I/O error`, as the VG-8020. Under ON ERROR a
; LOAD / CLOAD / RUN "CAS:" broken mid-search reads `19 in 20`. Motor off first. Content
; faults (unrecognised file id, CLOAD? of an ASCII file, a non-numbered line) and the
; disk arms have their own errors.
; Evidence: probes/basic/basic_probe_casbrk.py.
dpl_dio:
                call    TAPIOF
                ld      a,19                ; Device I/O error
                jp      raise_error
; dpl_oom -- store overflow: report "Out of memory" with an empty program. Also the tape
; reader's out-of-memory tail (through p1cb). No Close.
dpl_oom:
                call    new_prog            ; leave a clean (empty) program
                ld      hl,err_prog_mem
                call    print_msg
                scf                         ; CF set: a failed load, so RUN"file" does not run the empty program
                ret

; --- ascii_load -- LOAD of an ASCII (SAVE",A") program ------------------------
; Reached from disk_prog_load for a file NULO did not find tokenised. LOAD replaces the
; current program (MERGE does not): new_prog, then tokenise + store each line through the
; shared MERGE reader (dsk_ascii_drive, files.asm). A file with a non-numbered line (e.g. a BSAVE
; binary) trips the reader's guard -> dpl_direct. The caller honours ,R (RUNFLAG) or the
; implicit RUN"name". Clean-room: public ASCII format, no reference ROM read. See
; basic/docs/spec-ascii-saveload.md §4.
ascii_load:
                call    new_prog            ; LOAD replaces the current program
                call    dsk_ascii_drive     ; tokenise + store; CF set = bad line
                jr      c,dpl_direct        ; non-numbered line / not ASCII -> 57, as on the CF-3300
                ret                         ; caller handles ,R / returns to the REPL; CF is clear here

; --- autoexec_run: cold-start AUTOEXEC.BAS auto-run ---
; Called once from interp.asm's boot_run, before `jp repl`. A disk ROM's hand-over at the cold H.RUNC has written
; BUF+10 as every disk ROM does: RUN"AUTOEXEC.BAS when the file is there, RUN with the quote zeroed when not
; (docs/concepts/disk-rom-host.md, step 1); without one, boot_main zeroed the quote. Main runs the line as a typed
; line, only when the quote is there, so a cartridge's BASIC program does not run twice.
; Evidence: evidence/AE_autoexec_ref.out.
autoexec_run:
                ld      a,(LINEBUF + 13)
                cp      '"'
                ret     nz                  ; no AUTOEXEC.BAS
                ld      hl,LINEBUF + 10
                ld      de,LINEBUF
                ld      bc,17               ; RUN"AUTOEXEC.BAS and its 0
                ldir
                jp      dispatch_line


; --- ctl_reloc: move the live block out of the new frame's way --------------
; Tail-jumped from for_alloc (basic/str-engine.asm), which has set CSP to the frame's
; base (docs/spec-basic-spmerge.md §9).
;   in:  HL = the base (== the new frontier), DE = the frame size
;   out: HL = the base, CF = 0, and `ret` goes to for_alloc's own caller
;
; `SP` lives in this region, so a frame would land below the return addresses in flight
; and the next `ret` would pop the frame. The block between `SP` and the frontier moves
; down by `size` and the frame takes the space it vacated.
;
; The block is small (§9.3): frames are pushed at a statement boundary, where the
; expression evaluator has unwound, so it is the handler's own chain (a pushed word
; or two, a return address or two), about ten bytes.
;
; for_alloc jumps here rather than calling: a `call` would push a return address onto
; the block being relocated.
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
                ; No empty-block test: `ldir` with BC=0 would copy 65536 bytes, but the block is at
                ; least two bytes (for_alloc's caller's return address is below the frontier).
                or      a
                sbc     hl,de               ; HL = SP - size = where the block goes
                di                          ; SP first: an interrupt must not push into the block
                ; The bare `ei` below is correct: ex_for runs with interrupts on
                ; (statement-level pushes; the ISR only sets
                ; TRAPPEND). The block between SP and the old frontier moves whole.
                ; z80flow: ld-sp same
                ld      sp,hl
                ; SAVSTK points into the block, so it moves with it (§3 hazard 3). It is a saved
                ; SP, the depth an abort or RESUME unwinds to; the abort's tail `ret` pops the word
                ; at it, so an unadjusted SAVSTK would pop a wrong word.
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

; --- bload_sub: tenant wrapper ---------------------------------------------
; The parse and the decision on the tenant's BL_STAT run in sub/loadsave.asm,
; which calls back through p0cb. The wrapper stays here because the tenant is
; reached through an INLINE byte that a p0cb'd caller cannot hand over (IX is
; p0cb's target). bload_cont is the continuation ls_bload returns in DE: the
; load and the status decision run here, off the sub-ROM's CALSLT; load_handoff is
; where bload_cont goes on, for the same reason, and the pinned $6CF3 lands on
; its lh_back.
;   out: BL_STAT (0 loaded / 1 load error / n ERR n)
bload_sub:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_BLOAD)
                ret
