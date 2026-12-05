; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, moved out of basic/save.asm, basic/bload.asm and basic/cload.asm; the
; provenance stated there applies (cassette format: MSX2 Technical Handbook). No disassembly.
; loadsave.asm -- zerobas-sub PAGE 1 (SUBROM_IDX_LOADSAVE, 32) since D-SUB2RETIRE's
; p1cb slice (2026-11-03; zerobas-sub2 page 0 before): the program SAVE / LOAD
; statements SAVE, CSAVE, BSAVE, LOAD, CLOAD, BLOAD and the name arm of RUN (D-P0CB
; slice C2, docs/spec-sub2-p0cb.md §5). Moved out of main page 1 (basic/save.asm,
; basic/cload.asm, basic/bload.asm) and main's low region (tape_parse_cut,
; basic/main.asm) on 2026-10-21. Only what these verbs alone reach moved: the
; PARSE -- the name and its device, the option tails (`,R` / `,S` / `,A`, BLOAD's
; offset, BSAVE's addresses and fourth slot, CSAVE's speed) -- and the decision
; each statement makes at its end.
;
; THE TAPE PROGRAM READER IS THIS ROM'S: do_tape_prog (sub/tapeprog.asm; it moved
; to the sub ROM's page 1 WITH this file -- a page-1 tenant cannot call sub2), moved
; out of main after the TAPIN timing study (D-P0CB, 2026-10-24) -- its loop is
; real-time; in sub2 it paid one p0cb (the TAPIN) per program byte, here TAPIN is
; a plain BIOS `call` (page 0 is main's); ls_cload / ls_load / ls_run `call` it.
; It was main's, run whole through ONE p0cb, until then.
; THE OTHER LOADERS AND THE WRITERS STAY IN MAIN, and are reached through p1cb:
;   disk_prog_load   autoexec_run (main's init) calls it too.
;   sv_tenant / bload_sub   the sub-ROM tape engines (sub/save.asm, sub/bload.asm)
;                    are reached through an INLINE-byte call (sc_inl1), which a
;                    p1cb'd caller cannot hand over: IX is p1cb's target. So each
;                    keeps a main wrapper that carries its byte.
;   load_commit_prog, cas_ascii_load, cas_write_ea_header, cas_ascii_finish,
;   list_all, fopen_cross ...   shared with OPEN / CLOSE / LIST / disk.rom.
;
; Entered from main's ex_ls (basic/program.asm) through subrom_call: main's six
; entry labels share ONE byte, `ld c,a` in front of ex_ls -- exec_stmt hands a
; handler A = its token, and CALSLT hands this tenant A = the slot id, so the
; token rides in C. RUN's name arm is the exception -- main keeps bare RUN and
; RUN <line> (basic/cload.asm do_run) and sends only a NAME here, with C =
; RUN_TOKEN. Main sends no other token (until D-SUB2RETIRE it came through sub2's
; trap_tenant -> file_tenant chain, which forwarded what it did not own here).
;   in   HL = the cursor ON the statement token (exec_stmt's contract) -- for
;             RUN, on the first non-space byte AFTER it (do_run's skipsp_test)
;        A = C = the token
;   out  DE = the main address to continue at, HL = what it expects (below)
; ex_ls then does `push de / ret` with the stack exactly as the statement was
; entered, so a continuation behaves as main's `jp` to it did. The continuations:
;   exec_stmt       HL = the cursor   (SAVE / BSAVE to disk: `ks_nz_diskerr`)
;   disk_error      nothing; raises a pending DSKIO code, else PRINTS `load
;                   error` and RETURNS to the statement's caller
;   end_line_end    nothing; the line (and a run) ends -- LOAD without ,R,
;                   CLOAD, SAVE "CAS:", SAVE ,A
;   run_prog_top    nothing; LOAD ,R and RUN <name> run the loaded program
;   load_handoff    nothing (it reads FN_RESUME); BLOAD, and ,R's call into the
;                   loaded code -- the $6CF3 pin's lh_back is behind it
;   bp_ret          a bare `ret`: what main's handler did with `ret` / `ret c` --
;                   a load that FAILED and already reported (D-RUNTAIL / D-CASTAIL
;                   defect B), and the tape writes' `jp sv_tenant`, whose `ret z`
;                   returned from the handler
; None of them is ever reached through p1cb: execution must not go on INSIDE
; this CALSLT (a loaded program would run with page 1 on this ROM).
;
; Every other main routine is reached through p1cb (sub/sub.asm, page 1: p0cb's
; twin, main's PAGE 1 mapped back through CLPRIM) with its `p0_` alias from
; basic-resident-abi.inc -- the alias names the main address, whichever page it is
; in. RST: page 0 is MAIN's here, so an `rst` would reach main's vectors -- but
; tools/check_tenant_closure.py refuses any `rst` in the sub build (a page-0
; tenant's would land in the sub ROM's own), so CHRGTR is `call p0_chrgtr`
; (main-LOW, basic/islands.asm: H.CHRG then RAM reads only, no page-1 code) and
; the one OUTDO goes through p1cb (main's outdo ends `jp pchar`, main PAGE 1).
; A raise reached through p1cb never returns -- raise_error resets SP and runs
; main's error path with main's page 1 mapped -- exactly as the `jp` it replaces
; never returned. The one HOOK call (SAVE ,A's `call H_CHCLOSE`) goes through p1cb
; as well, so disk.rom's handler is entered with main's page 1 mapped, as before.
; The shared tails ls_syntax (stmt_error, ERR 2), ls_illegal (gb_illegal, ERR 5),
; ls_dio (dpl_dio, ERR 19), ls_fail_ifc (ERR 5), ls_exec and ls_disk_error are
; this file's own copies of sub/filestmt.asm's fs_* (a page-1 tenant cannot
; reach sub2); ls_pop_exec, ls_trsyntax and ls_raise joined them for scrstmt.asm
; and pgmedit.asm (D-SUB2RETIRE step 2d).
; The code is otherwise main's, statement for statement, and each arm keeps the
; original's order of checks, so the errors and their order are the ones the
; save / load / tape gates already pin. The history behind each check is in git
; (basic/save.asm, cload.asm and bload.asm before D-P0CB slice C2); what is kept
; here is the measured rule each one encodes.

; --- the dispatch -------------------------------------------------------------
ls_tenant:                                  ; C = the token (A = the slot id)
                ld      a,c
                cp      SAVE_TOKEN
                jp      z,ls_save
                cp      CSAVE_TOKEN
                jp      z,ls_csave
                cp      BSAVE_TOKEN
                jp      z,ls_bsave
                cp      LOAD_TOKEN
                jp      z,ls_load
                cp      CLOAD_TOKEN
                jp      z,ls_cload
                cp      BLOAD_TOKEN
                jp      z,ls_bload
                ; FALL THROUGH: RUN_TOKEN (do_run's name arm) -- main sends no other
                ; (SCREEN / COLOR / WIDTH / KEY, which this used to forward to
                ; sub2's scr_tenant, go to sub2 straight from file_tenant now)

; ===========================================================================
; RUN <name expression>   (main's do_run, from its fname_dev on)
; ===========================================================================
; A tokenised or ASCII program from disk or tape, then RUN at TOP LEVEL
; (run_prog_top: D-RUNTAIL). A load that FAILED has already reported and runs
; NOTHING -- not the resident program (D-RUNTAIL / D-CASTAIL defect B). The `,R`
; tail is accepted and harmless (pcr_load); running is implicit. CAS_VERIFY is
; cleared HERE rather than before do_run's dispatch: only the tape reader reads
; it, and bare RUN / RUN <line> load nothing.
ls_run:                                     ; HL on the first non-space byte
                xor     a
                ld      (CAS_VERIFY),a      ; RUN"CAS:" is a real load, never verify
                call    ls_fname_dev        ; Z = "CAS:" (HL past it), else the disk
                jr      z,lrn_cas
                call    ls_fcb              ; DISK_FCB; HL resumes in the text
                call    ls_pcr_load         ; the only '"' is fname_expr's own
                ld      ix,p0_disk_prog_load
                call    p1cb                ; CF = failed, already reported
                jr      lrn_loaded
lrn_cas:
                ld      ix,p0_cas_capture_cut
                call    p1cb                ; -> CAS_WANT + CAS_WANT_ON (D-CASDOT)
                ld      hl,(FN_RESUME)      ; D-FNRUN: resume past the EXPRESSION
                call    ls_pcr_load         ; (+ a harmless ,R: run is implicit)
                call    do_tape_prog        ; tokenised OR $EA ASCII; CF = failed
                                            ; (sub/tapeprog.asm, this ROM's own)
lrn_loaded:
                jr      c,ls_ret            ; failed and reported: run NOTHING
ls_run_top:                                 ; main's `jp run_prog_top`: a CONTINUATION
                ld      de,p0_run_prog_top
                ret

; ===========================================================================
; LOAD <name>[,R]   (main's do_load)
; ===========================================================================
; The name is a string EXPRESSION (D-FNEXPR2); "CAS:" (or no disk: D-NODISKVERBS)
; is the tape, else the disk. LOAD RETURNS TO COMMAND LEVEL (D-MERGERET: the
; statement stream is gone), or with ,R runs the program at top level.
ls_load:
                inc     hl                  ; past the LOAD token (main's ex_load)
                xor     a
                ld      (CAS_VERIFY),a      ; LOAD is a real load, never CLOAD? verify
                call    ls_fname_dev
                jr      nz,lld_disk         ; no "CAS:" prefix -> disk (HL restored)
                ld      ix,p0_cas_capture_cut
                call    p1cb                ; -> CAS_WANT + CAS_WANT_ON; a . ends the name
                ld      hl,(FN_RESUME)      ; the ,R tail lives in the PROGRAM TEXT
                call    ls_pcr_load
                call    do_tape_prog        ; CF = failed, already reported
                jr      lld_loaded
lld_disk:
                call    ls_fcb              ; DISK_FCB; HL resumes in the text
                call    ls_pcr_load         ; ,R tail only -- no quote in the text
                ld      ix,p0_disk_prog_load
                call    p1cb                ; CF = failed, already reported
lld_loaded:                                 ; main's dl_loaded
                jr      c,ls_ret            ; failed: ,R must not run what was resident
                ld      a,(RUNFLAG)
                or      a
                jr      nz,ls_run_top       ; ,R: RUN the loaded program, at TOP LEVEL
ls_end_line:                                ; main's `jp end_line_end`: a CONTINUATION
                ld      de,p0_end_line_end
                ret
ls_ret:                                     ; main's handler `ret` (bp_ret is one)
                ld      de,p0_bp_ret
                ret

; ===========================================================================
; CLOAD["name"]  /  CLOAD?["name"]   (main's do_cload)
; ===========================================================================
; The device is the tape. `CLOAD?` tokenises to CLOAD + PRINT ('?') and is the
; VERIFY form. The name is a string EXPRESSION (D-CSAVEEXPR: `CLOAD 5` is 13) and
; HONOURED (Tier-3); no name = the next file. CLOAD SEARCHES FOR A TOKENISED FILE
; (D-CASTYPE: bit 7 of CAS_WANT_ON). It ends the LINE, load or verify alike
; (D-CLOADPROG); a failed load has already reported and only returns.
ls_cload:
                inc     hl                  ; past the CLOAD token (main's ex_cload)
                xor     a
                ld      (CAS_VERIFY),a      ; default: a real load (not CLOAD?)
                ld      ix,p0_skip_spaces
                call    p1cb
                cp      PRINT_TOKEN         ; CLOAD? -> compare-mode verify
                jr      nz,lcl_name
                inc     hl                  ; past the '?' (PRINT_TOKEN)
                ld      a,1
                ld      (CAS_VERIFY),a      ; compare, do not store
                xor     a
                ld      (CAS_VMIS),a        ; fresh verify (no mismatch yet)
                ld      ix,p0_skip_spaces
                call    p1cb
lcl_name:                                   ; A = (HL): a name, or a terminator
                or      a
                jr      z,lcl_noname        ; bare CLOAD / CLOAD? -> next tape file
                cp      COLON
                jr      z,lcl_noname        ; CLOAD : ... -> bare form
                ld      ix,p0_fname_expr
                call    p1cb                ; HL -> the staged '"'-terminated copy
                ld      ix,p0_cas_capture_name
                call    p1cb                ; -> CAS_WANT + CAS_WANT_ON=1 (no ,R)
                jr      lcl_load
lcl_noname:
                xor     a
                ld      (CAS_WANT_ON),a     ; no name -> load the next tape file
lcl_load:
                ld      hl,CAS_WANT_ON
                set     7,(hl)              ; D-CASTYPE: a tokenised ($D3) file only
                call    do_tape_prog        ; sub/tapeprog.asm
                jr      c,ls_ret            ; failed: already reported
                jr      ls_end_line         ; D-CLOADPROG: the line ends

; ===========================================================================
; BLOAD <name>[,R|,S][,offset]   (main's do_bload)
; ===========================================================================
; The name is evaluated here (D-FNEXPR2: str_eval is main's) and crosses STAGED
; in STRSCR; the whole tail is parsed here too, BEFORE the device is touched
; (D-BLOADOFS). The sub-ROM tenant (sub/bload.asm) decides the device, reads a
; tape, and for a disk file answers BL_STAT = FOPEN_SEL_BLOAD, which disk.rom
; loads through fopen_cross. BL_STAT / the status: 0 loaded -> load_handoff (the
; ,R call into the loaded code, and the rest of the line); 1 -> disk_error (ERR
; 70 on an empty drive, else `load error`, printed); n -> raise ERR n.
ls_bload:
                inc     hl                  ; past the BLOAD token (main's ex_bload)
                ld      ix,p0_fname_expr
                call    p1cb                ; HL -> the staged '"'-terminated copy
                ld      (BL_PTR),hl         ; staged name ptr -> tenant
                call    ls_pcr_bload        ; D-BLOADOFS: the whole tail, HERE
                ld      ix,p0_fch_park
                call    p1cb                ; D-ASAVECHAN2: park the live channel
                xor     a                   ; D-CASFCB: a tape BLOAD's search skips
                ld      ix,p0_cas_bufp_set  ;  other files through channel #0's
                call    p1cb                ;  buffer
                ; 📼 D-BLOADSTK (2026-10-23): the LOAD runs in main, not under this
                ; tenant's CALSLT. Run from here (p0cb -> bload_sub -> its sub-ROM
                ; call) a tape BLOAD sat ~26 B deeper than the VG-8020's, inside RAM a
                ; no-CLEAR loader fills ($F072 against $F08C, scratchpad/bloadstk_*.out),
                ; and the load wrote over live return addresses. main's bload_cont
                ; makes the call and decides on BL_STAT, as this did.
                ld      de,p0_bload_cont    ; a CONTINUATION
                ret

; ===========================================================================
; SAVE <name>[,A]   (main's do_save)
; ===========================================================================
; The name is a string EXPRESSION (D-FNEXPR2). Disk: tokenised unless `,A`;
; the end of the statement is required BEFORE any write (D-SAVECOLON: junk is
; ERR 2 and nothing is created), then disk.rom writes it through fopen_cross and
; the rest of the line runs. Tape: ALWAYS ASCII ($EA), `,A` or not (D-CASSAVE).
ls_save:
                inc     hl                  ; past the SAVE token (main's ex_save)
                ld      ix,p0_fname_expr
                call    p1cb                ; HL -> the staged '"'-terminated copy
                ; D-SAVEDEV (2026-10-29): SAVE to the printer, the screen and the
                ; graphics screen. Measured on the VG-8020 (no disk) and the
                ; CF-3300 alike: the run ENDS first, then `SAVE "LPT:"` lists the
                ; program to the printer, `SAVE "CRT:"` to the screen (as LIST),
                ; and `SAVE "GRP:"` is ERR 5 -- in 65535, the run already over.
                ; Here all three were 56 (and tape names before D-NODEV).
                ld      de,p0_dev_lpt
                ld      ix,p0_dev_cmp
                call    p1cb                ; Z iff "LPT:" (HL past it; else unchanged)
                jp      z,lsv_lpt
                ld      de,p0_dev_crt
                ld      ix,p0_dev_cmp
                call    p1cb
                jp      z,lsv_crt
                ld      de,p0_dev_grp
                ld      ix,p0_dev_cmp
                call    p1cb
                jp      z,lsv_grp
                call    ls_fname_cas
                jp      z,lsv_cas           ; matched "CAS:" -> tape (HL past the prefix)
                call    ls_fcb              ; DISK_FCB; HL -> the tail
                ld      ix,p0_skip_comma
                call    p1cb
                jr      z,lsv_ascii_flag    ; SAVE"name",<flag> -> check for ,A
                dec     hl                  ; stmt_bare_end opens with rst $10
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; Z iff 0 or ':'
                jp      nz,ls_syntax        ; junk: ERR 2, nothing written
                push    hl                  ; the statement's end, for exec_stmt
                ld      a,FOPEN_SEL_SAVE    ; D-SAVEPORT: disk.rom writes it
lsv_cross:                                  ; BSAVE's disk arm joins here (main's sv_cross)
                ld      ix,p0_fopen_cross
                call    p1cb                ; unclaimed -> ERR 5; A = DISKOP_STATUS, Z iff 0
                pop     hl                  ; flags survive the pop
                jp      nz,ls_disk_error    ; main's ks_nz_diskerr: 3 = mount / full /
                jp      ls_exec             ; write / I-O; 0 = written, the line runs on
lsv_ascii_flag:
                call    ls_flag_a
                ; SAVE ,A to disk (main's ascii_save): the LIST walk into the
                ; file, with NO channel live -- which is how disk.rom tells this
                ; stream from an OPEN's (D-ASAVEDOUT)
                ld      ix,p0_fch_park
                call    p1cb                ; D-ASAVECHAN
                ld      a,FOPEN_SEL_MAKE
                ld      ix,p0_fopen_cross
                call    p1cb                ; unclaimed -> ERR 5; Z iff created
                jp      nz,ls_disk_error    ; the pending code (a continuation)
                xor     a
                ld      (PRDEV),a           ; 0 = the disk sink (D-ASAVEDEV)
                inc     a
                ld      (PRDEST),a          ; 1 = pchar -> the file
                ld      ix,p0_list_all
                call    p1cb                ; list_ALL: a preceding LIST range must not
                                            ; cut the save short (D-LSTRNG)
                ld      a,$1A               ; Ctrl-Z soft-EOF (ASCII program terminator)
                ld      ix,p0_outdo         ; main's RST 18h: OUTDO ends `jp pchar`,
                call    p1cb                ; main PAGE 1 -- so not `rst $18` here
                xor     a
                ld      (PRDEST),a          ; restore the screen sink before Close
                ld      ix,H_CHCLOSE        ; disk.rom: the partial sector + the entry
                call    p1cb                ; (a HOOK: its CALLF is main's RST 30h)
                ei                          ; a CALLF returns DI (cg_back's note)
                jp      ls_end_line         ; D-KWSAVEEND: the run stops, as LIST's does
; --- D-SAVEDEV: the three device arms (see ls_save) ----------------------
lsv_lpt:
                ld      b,1                 ; PRDEST 1 + PRDEV 1: the printer (LLIST's)
                jr      lsv_list
lsv_crt:
                ld      b,0                 ; PRDEST 0: the screen (LIST's)
lsv_list:
                push    bc
                call    lsv_dev_tail        ; `,A` or the end of the statement, else 2
                pop     bc
                ld      a,1
                ld      (DIRECTF),a         ; the run ends FIRST (as a tape SAVE's)
                ld      a,b
                ld      (PRDEST),a
                ld      (PRDEV),a
                ld      ix,p0_list_all
                call    p1cb                ; the whole program, as SAVE ,A writes it
                xor     a
                ld      (PRDEST),a          ; the screen sink back
                ld      (PRDEV),a           ; the default device back
                jp      ls_end_line
lsv_grp:
                call    lsv_dev_tail
                ld      a,1
                ld      (DIRECTF),a         ; the run is over: ERR 5 in 65535
                jp      ls_fail_ifc         ; ERR 5
lsv_dev_tail:
                ld      hl,(FN_RESUME)      ; past the name EXPRESSION, in the text
                ld      ix,p0_skip_comma
                call    p1cb
                jp      z,ls_flag_a         ; `,A`, its end checked (a tail call)
                dec     hl                  ; stmt_bare_end opens with rst $10
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; Z iff 0 or ':'
                jp      nz,ls_syntax        ; junk: ERR 2
                ret
lsv_cas:
                call    ls_tape_parse_cut   ; TSV_NAME; a . ends the name (D-CASDOT)
                ld      hl,(FN_RESUME)      ; D-FNEXPR2: resume past the EXPRESSION
                ld      ix,p0_skip_comma
                call    p1cb
                jr      z,lsv_cas_flag      ; SAVE"CAS:name",<flag> -> check for ,A
                or      a
                jr      z,ls_cas_ascii_save
                cp      ':'
                jp      nz,ls_syntax        ; D-TAPETAIL: junk after the name is 2
                jr      ls_cas_ascii_save   ; D-CASSAVE: no flag -> ASCII, as ,A does
lsv_cas_flag:
                call    ls_flag_a
                ; FALL THROUGH
; ls_cas_ascii_save -- main's cas_ascii_save: SAVE"CAS:" as an ASCII listing. The
; $EA header block, then the LIST walk through the tape sink (PRDEV 3 ->
; cas_wbyte, 256-byte blocks), then the Ctrl-Z and the pad. D-CASWBRK: a tape SAVE
; in a program leaves the run BEFORE it writes (DIRECTF = 1: a break is `19 in
; 65535`). D-NODISKVERBS: it ENDS the run (CSAVE does not).
ls_cas_ascii_save:
                ld      a,1
                ld      (DIRECTF),a
                xor     a                   ; D-CASFCB: through channel #0's buffer
                ld      ix,p0_cas_bufp_set
                call    p1cb
                ld      ix,p0_cas_write_ea_header
                call    p1cb                ; $EA header block (name in TSV_NAME)
                jp      c,ls_dio            ; D-CASWBRK: Ctrl-STOP -> 19, raised
                ld      a,1
                ld      (PRDEST),a          ; route pchar (LIST's emit) to a sink
                ld      a,3
                ld      (PRDEV),a           ; sink 3 = cassette (cas_wbyte)
                ld      ix,p0_list_all
                call    p1cb
                ld      ix,p0_cas_ascii_finish
                call    p1cb                ; Ctrl-Z EOF + pad the final block (flush)
                xor     a
                ld      (PRDEST),a          ; restore the screen sink
                ld      (PRDEV),a           ; restore the default (disk) device
                jp      ls_end_line

; ls_flag_a -- main's sav_flag_a: the `,A` of SAVE"...",A, disk and tape alike.
; in: HL at the ','. out: HL past the 'A', the end of the statement checked;
; else a TRAPPABLE ERR 2 (D-SAVETAIL), and `SAVE "X.BAS",A:PRINT 1` is legal
; (D-SAVECOLON: end of STATEMENT, not of line).
ls_flag_a:
                call    p0_chrgtr           ; past the ','
                ld      ix,p0_upcase
                call    p1cb                ; accept ,a as well
                cp      'A'
                jp      nz,ls_syntax        ; only ,A is supported
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past the 'A'
                jp      nz,ls_syntax        ; trailing junk after ,A
                ret

; ===========================================================================
; BSAVE <name>,start,end[,exec|,S]   (main's do_bsave)
; ===========================================================================
; The name is a string EXPRESSION; the addresses are expressions, each behind a
; REQUIRED comma (D-SAVETRAP: a missing one is a trappable 2). Disk: the fourth
; slot is `,S` (VRAM) or the exec expression (D-BSAVEVAR), the statement must END
; before the open (no file is written on junk), then disk.rom writes it
; (FOPEN_SEL_BSAVE) through SAVE's tail. Tape: `,exec` only (D-TAPETAIL: S is
; the exec VARIABLE there), then the sub-ROM's tape engine.
ls_bsave:
                inc     hl                  ; past the BSAVE token (main's ex_bsave)
                xor     a
                ld      (VRAM_FLAG),a       ; default RAM source; ",S" sets it below
                call    ls_fname_dev
                jr      z,lbs_cas           ; matched "CAS:" -> tape (HL past the prefix)
                call    ls_fcb              ; DISK_FCB; HL -> the tail
                call    ls_comma_eval       ; ,start
                ld      (CURPTR),de         ; the source walk cursor
                ld      (EXECPTR),de        ; default exec = start
                call    ls_comma_eval       ; ,end
                ld      (DSV_END),de        ; the last data byte (inclusive)
                call    ls_opt4             ; A = 0 none / 1 ",S" / 2 exec in DE
                or      a
                jr      z,lbs_open          ; no 4th arg -> exec defaulted to start
                cp      2
                jr      z,lbs_set_exec      ; expression -> exec address
                ld      a,1                 ; ",S" -> stream data from VRAM
                ld      (VRAM_FLAG),a
                jr      lbs_open
lbs_set_exec:
                ld      (EXECPTR),de
lbs_open:
                ld      ix,p0_mxf_require_end
                call    p1cb                ; HL on the 0 / ':'; else ERR 2, no file
                push    hl                  ; the cursor, for lsv_cross's pop
                ld      ix,p0_fch_park
                call    p1cb                ; D-ASAVECHAN: park the live channel
                ld      a,FOPEN_SEL_BSAVE   ; disk.rom's hk_dpbsave
                jp      lsv_cross           ; SAVE's tail: the crossing + decode
lbs_cas:
                call    ls_tape_parse_cut   ; TSV_NAME; a . ends the name (D-CASDOT)
                ld      hl,(FN_RESUME)      ; resume past the EXPRESSION
                call    ls_comma_eval       ; ,start
                ld      (CURPTR),de
                ld      (EXECPTR),de        ; default exec = start
                call    ls_comma_eval       ; ,end
                ld      (TSV_END),de
                call    ls_opt4_cas         ; A = 0 none / 2 exec in DE
                or      a
                jr      z,lbs_cas_open      ; no 4th arg
                ld      (EXECPTR),de
lbs_cas_open:
                ld      a,SV_OP_BSV_CAS     ; BSAVE -> tape
; 🔴 D-CSAVEREST (2026-11-14): THE STATEMENT GOES ON AFTER THE SAVE. Its continuation was
; ls_ret -- a handler `ret`, which ends the LINE: `20 CSAVE "X":PRINT "[C]"` (and BSAVE
; "CAS:") skipped the PRINT, where the VG-8020 runs it (casbaud-acceptance's first cut).
; Now the cursor is kept across the engine and the line continues at exec_stmt. Only CSAVE
; and BSAVE "CAS:" come here; SAVE "CAS:" ENDS the run on both machines, by its own path.
ls_sv_tenant:                               ; main's `jp sv_tenant`: the tape engine,
                push    hl                  ; the cursor: past the statement
                ld      ix,p0_sv_tenant     ; which raises 19 on a break and otherwise
                call    p1cb                ; returns
                pop     hl
                ld      de,p0_exec_stmt     ; the line goes on (main's exec_stmt)
                ret

; ls_opt4 -- main's bsave_opt4: the disk BSAVE's 4th slot.
; out: A = 0 none (HL at the terminator) / 1 ",S" (HL past the S) / 2 the exec
; (DE = value, HL past it); or ERR 2 raised. An `S` is ALWAYS the flag: `,SX`
; is 2 on the CF-3300 (D-BSAVEVAR); any other start is the exec expression.
ls_opt4:
                ld      ix,p0_skip_comma
                call    p1cb
                jr      z,lo4_have
lo4_none:
                xor     a                   ; no 4th argument (A=0, CF clear)
                ret
lo4_have:
                call    p0_chrgtr           ; past the comma
                ld      ix,p0_upcase
                call    p1cb
                cp      'S'
                jr      nz,lo4_expr         ; anything else starts the exec expression
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; Z iff the statement ends here
                jp      nz,ls_syntax        ; `,SX` / `,S+1`: 2 on the CF-3300
                ld      a,1                 ; A = 1: ",S" flag
                or      a                   ; CF clear
                ret
; ls_opt4_cas -- main's bsave_opt4_cas: the tape BSAVE's 4th slot, ,exec only
ls_opt4_cas:
                ld      ix,p0_skip_comma
                call    p1cb
                jr      nz,lo4_none         ; no 4th argument
                call    p0_chrgtr           ; past the comma
lo4_expr:
                ld      ix,p0_eval_addr
                call    p1cb                ; DE = exec, an ADDRESS (D-TAPETAIL)
                ld      ix,p0_check_expr_errors
                call    p1cb                ; a string 13, past 65535 6
                ld      a,2                 ; A = 2: expression
                or      a                   ; CF clear
                ret

; ls_comma_eval -- main's expect_comma_eval: a REQUIRED ',' (ERR 2, raised and
; trappable: D-SAVETRAP), then the expression. DE = value, HL advanced.
ls_comma_eval:
                ld      ix,p0_req_comma
                call    p1cb                ; past the comma, or ERR 2
                ld      ix,p0_eval
                jp      p1cb                ; DE = value, HL advanced

; ===========================================================================
; CSAVE "name"[,speed]   (main's do_csave)
; ===========================================================================
; Tokenised ($D3) to tape, through the sub-ROM's tape engine. The name is NOT
; optional (D-CSAVENAME): bare `CSAVE` / `CSAVE:` are 24, `CSAVE,2` is 2. It is
; a string EXPRESSION (D-CSAVEEXPR) and raw (no dot cut). CSAVE does NOT end the
; run (tapetail's csaveok).
ls_csave:
                inc     hl                  ; past the CSAVE token (main's ex_csave)
                call    ls_skipsp
                jr      z,lcs_noname        ; bare CSAVE -> Missing operand
                cp      COLON
                jr      z,lcs_noname        ; `CSAVE:` -> Missing operand
                cp      ','
                jp      z,ls_syntax         ; `CSAVE,2` -> Syntax error (measured)
                ld      ix,p0_fname_expr
                call    p1cb                ; HL -> the staged '"'-terminated copy
                call    ls_tape_parse_name  ; fills TSV_NAME from the staged copy
                ld      hl,(FN_RESUME)      ; resume just past the expression
                call    ls_csav_speed       ; optional ,1/,2 speed; raises 5 / 2 itself
                ld      a,SV_OP_SAV_CAS     ; CSAVE -> tape, tokenised (D-CASSAVE)
                jp      ls_sv_tenant        ; (jp: the call-for-rst sites put it past jr)
lcs_noname:
                ld      ix,p0_loc_missing   ; ERR 24
                jp      p1cb

; ls_csav_speed -- main's csav_speed: the optional ,speed of CSAVE. 1 = 1200,
; 2 = 2400 baud: the active LOW word ACT_LOW ($F406) is set to the reference word
; (TAPOON's cas_seed seeds the tables). > 255 or not 1/2 is 5, junk after it 2
; (D-TAPETAIL, VG-8020). In: HL past the name. Out: HL advanced.
ls_csav_speed:
                call    ls_skipsp
                ret     z                   ; end of statement -> no speed
                cp      COLON
                ret     z                   ; ':' separator -> no speed
                cp      ','
                jp      nz,ls_syntax        ; junk after the name
                inc     hl                  ; past the comma
                ld      ix,p0_eval
                call    p1cb                ; DE = speed value, HL past it
                ld      a,d
                or      a
                jp      nz,ls_illegal       ; > 255 -> 5
                ld      a,e
                dec     a                   ; 1 / 2 -> 0 / 1
                cp      2
                jp      nc,ls_illegal       ; only ,1 / ,2: `CSAVE "X",3` is 5
                call    cas_sel             ; D-CASBAUD: all 5 B of the set, as SCREEN ,,,n
                call    ls_skipsp                ; HL is past the speed
                ret     z                   ; clean end
                cp      COLON
                ret     z
                jp      ls_syntax           ; junk: `CSAVE "X",1,2` is 2

; ===========================================================================
; the shared parse helpers
; ===========================================================================
; ls_skipsp -- ✂️ D-CASBAUD (2026-11-14): `ld ix,p0_skipsp_test / call p1cb` stood six
; times here (sub page 1, 2 B free); a `jp p1cb` tail returns to the CALLER's site, as the
; inline `call` did (p1cb's CLPRIM returns to whatever is on the stack). Z = end of
; statement, A = the first non-space, HL past the spaces.
ls_skipsp:
                ld      ix,p0_skipsp_test
                jp      p1cb
; cas_sel -- 🔴 D-CASBAUD (2026-11-14): A = 0 (1200) / 1 (2400) -> the 5-byte cassette set
; (LOW, HIGH, HEADER) into the active slots at $F406, as both references do for SCREEN
; ,,,n and CSAVE ,n (scratchpad/cstables.out: ,,,2 copies CS240 whole). zerobas set the LOW
; word alone (CSAVE) or nothing (SCREEN). The tables are seeded at boot (D-CASSEED).
; HL kept; A, F, BC, DE clobbered.
cas_sel:
                push    hl
                ld      hl,CS240_LOW
                or      a
                jr      nz,css_cp
                ld      hl,CS120_LOW
css_cp:
                ld      de,ACT_LOW
                ld      bc,5
                ldir
                pop     hl
                ret
; ls_fname_dev -- main's fname_dev (D-NGRAM16): the filename EXPRESSION, then
; "is it the tape?". out: Z = "CAS:" (HL past it) -- or no disk ROM at all
; (D-NODISKVERBS; a `d:` name raises 56 there); NZ = the disk (HL restored).
; fname_expr JUMPS OUT on a non-string name, and both of its exits raise, so
; the frame this call adds is discarded with the rest.
ls_fname_dev:
                ld      ix,p0_fname_expr
                call    p1cb                ; HL -> the staged '"'-terminated copy
ls_fname_cas:                               ; SAVE joins here: its name is staged and
                                            ; its device arms checked (D-SAVEDEV)
                ld      de,p0_dev_cas       ; main's data: dev_cmp reads it
                ld      ix,p0_dev_cmp
                call    p1cb                ; Z + HL past the prefix iff it matched
                ret     z                   ; "CAS:" -> the tape arm
                ld      ix,p0_nodisk_dev
                jp      p1cb                ; no disk -> Z (tape), `d:` -> 56, else NZ

; ls_pcr_load -- main's pcr_load: LOAD / RUN's option tail, `,R` or nothing.
; An unknown flag, junk after it and `,S` (BLOAD's option, not LOAD's) are a
; TRAPPABLE 2 (D-LOADTAIL). Out: RUNFLAG (and VRAM_FLAG = 0).
ls_pcr_load:
                call    ls_pcr_noquote
                jp      c,ls_syntax         ; unknown option or junk after it
                ld      a,(VRAM_FLAG)
                or      a
                jp      nz,ls_syntax        ; ,S
                ret
; ls_pcr_noquote -- main's pcr_noquote: one optional flag, ,R or ,S, then only a
; terminator. in: HL past the name (FN_RESUME). out: CF on any error; else CF
; clear, RUNFLAG = 1 iff ,R, VRAM_FLAG = 1 iff ,S.
ls_pcr_noquote:
                xor     a
                ld      (RUNFLAG),a         ; default: no ,R handoff
                ld      (VRAM_FLAG),a       ; default: RAM load
                call    ls_skipsp
                jr      z,lpn_ok            ; end of statement -> plain load
                cp      COLON
                jr      z,lpn_ok            ; statement separator -> plain load
                cp      ','
                jr      nz,lpn_err          ; junk after the name -> error
                call    p0_chrgtr           ; past the comma
                ld      ix,p0_upcase
                call    p1cb                ; accept ,r / ,s as well
                cp      'R'
                jr      z,lpn_run
                cp      'S'
                jr      z,lpn_vram
                jr      lpn_err             ; unrecognized flag -> error
lpn_run:
                ld      a,1
                ld      (RUNFLAG),a
                jr      lpn_flag_end
lpn_vram:
                ld      a,1
                ld      (VRAM_FLAG),a
lpn_flag_end:
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past the letter; Z iff the end
                jr      z,lpn_ok
lpn_err:
                scf
                ret
lpn_ok:
                or      a                   ; CF clear = success
                ret

; ls_pcr_bload -- main's pcr_bload: BLOAD's tail `[,R|,S][,offset]` (D-BLOADOFS),
; parsed BEFORE the disk is touched. The offset is an ADDRESS (-32768..65535,
; wrapping; a string 13, 70000 6), added to start, end and exec by the tenant.
; Out: RUNFLAG, VRAM_FLAG, BL_OFS, FN_RESUME (past the tail, for load_handoff).
ls_pcr_bload:
                ld      hl,0
                ld      (BL_OFS),hl         ; no offset
                ld      hl,(FN_RESUME)
                xor     a
                ld      (RUNFLAG),a
                ld      (VRAM_FLAG),a
                call    ls_skipsp
                jr      z,lpb_done          ; `BLOAD "f"`
                cp      COLON
                jr      z,lpb_done
                cp      ','
                jp      nz,ls_syntax
                call    p0_chrgtr           ; past the comma
                ld      ix,p0_upcase
                call    p1cb
                ld      de,RUNFLAG
                cp      'R'
                jr      z,lpb_flag
                cp      'S'
                jr      nz,lpb_ofs          ; not a flag: the offset itself
                ; 📼 D-BLDS (2026-11-07): ON TAPE `,S` IS NOT THE FLAG. The VG-8020 loads
                ; `BLOAD "CAS:X",S` with S=16 sixteen bytes higher -- `S` is the offset
                ; EXPRESSION there (a variable named S), as BSAVE's is on tape
                ; (scratchpad/blds_diag.out); the `,S` VRAM flag is disk-only. So the
                ; device is asked first: the tape (CAS:, or a bare name with no disk)
                ; parses `S` as the offset, anything else keeps the flag.
                push    hl
                ld      hl,(BL_PTR)         ; the staged name
                call    ls_fname_cas        ; Z = the tape (DE, A, IX clobbered)
                pop     hl
                jr      z,lpb_ofs
                ld      de,VRAM_FLAG
lpb_flag:
                ld      a,1
                ld      (de),a
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past the letter; Z iff the end
                jr      z,lpb_done
                cp      ','
                jp      nz,ls_syntax
                inc     hl                  ; past the comma
lpb_ofs:
                ld      ix,p0_eval_addr
                call    p1cb                ; DE = the offset, wrapped to 16 bits
                ld      ix,p0_check_expr_errors
                call    p1cb                ; a string 13, past 65535 6
                ld      (BL_OFS),de
                call    ls_skipsp
                jr      z,lpb_done
                cp      COLON
                jp      nz,ls_syntax
lpb_done:
                ld      (FN_RESUME),hl
                ret

; ls_tape_parse_cut -- main's tape_parse_cut (SAVE"CAS:" / BSAVE"CAS:"):
; ls_tape_parse_name, then main's cas_name_cut (TSV_NAME is CAS_WANT, D-TSVOVL:
; a '.' and what follows become spaces; a '.' first is 56). CSAVE's name is raw
; and calls ls_tape_parse_name alone.
ls_tape_parse_cut:
                call    ls_tape_parse_name
                ld      ix,p0_cas_name_cut
                jp      p1cb
; ls_tape_parse_name -- main's tape_parse_name: up to 6 name chars to TSV_NAME,
; space-padded. in: HL at the first char of the STAGED copy (RAM, '"'-ended).
; out: HL on the closing '"' (or a NUL). Clobbers A, B, DE. A RAM-only leaf.
ls_tape_parse_name:
                ld      de,TSV_NAME
                ld      b,6
ltpn_loop:
                ld      a,(hl)
                or      a
                jr      z,ltpn_pad          ; end of line -> pad remaining
                cp      '"'
                jr      z,ltpn_pad          ; closing quote -> pad remaining
                ld      (de),a
                inc     hl
                inc     de
                djnz    ltpn_loop
ltpn_skip:                                  ; 6 chars consumed: skip to the '"'
                ld      a,(hl)
                or      a
                ret     z                   ; unterminated string -> stop
                cp      '"'
                ret     z                   ; closing quote found
                inc     hl
                jr      ltpn_skip
ltpn_pad:                                   ; HL on '"' or NUL: pad with ' '
                ld      a,b
                or      a
                ret     z                   ; nothing to pad
ltpn_fill:
                ld      a,' '
                ld      (de),a
                inc     de
                djnz    ltpn_fill
                ret

; --- the shared tails (sub/filestmt.asm's fs_*, copied: a page-1 tenant cannot
; reach sub2). Since D-SUB2RETIRE step 2d they serve this page's other statement
; tenants too: sub/scrstmt.asm and sub/pgmedit.asm (ls_pop_exec, ls_trsyntax,
; ls_raise and ls_end_line are theirs). -----------------------------------------
ls_pop_exec:                                ; main's `jp pop_exec` (scrstmt.asm's)
                pop     hl
ls_exec:                                    ; main's `jp exec_stmt`
                ld      de,p0_exec_stmt
                ret
ls_disk_error:                              ; main's `jp disk_error`: a continuation
                ld      de,p0_disk_error
                ret
; ls_fcb -- main's pdfcb_resume (DISK_FCB built, HL resumes in the text), then
; D-WILDSAVE (2026-11-07, typed session S14_diskbin): a WILDCARD name is `Bad file
; name` (56) on the CF-3300 for RUN, LOAD, SAVE (and ,A) and BSAVE, before any disk
; work and even when a file matches (scratchpad/wildsave_snap_cf.out,
; scratchpad/wildload_snap_cf.out); zerobas made `P???????.BAS` and loaded the first
; match. KILL, NAME, FILES and COPY take wildcards and call pdfcb_resume directly.
ls_fcb:
                ld      ix,p0_pdfcb_resume
                call    p1cb
                push    hl
                ld      hl,DISK_FCB_NAME
                ld      bc,11
                ld      a,'?'               ; the parser turns '*' into '?'s
                cpir
                pop     hl
                ret     nz
                ld      a,56
                jr      ls_raise
ls_syntax:                                  ; stmt_error, ERR 2
                ld      ix,p0_stmt_error
                jp      p1cb                ; raises; never returns
ls_illegal:                                 ; gb_illegal: ERR 5
                ld      ix,p0_gb_illegal
                jp      p1cb
ls_dio:                                     ; dpl_dio: motor off, ERR 19
                ld      ix,p0_dpl_dio
                jp      p1cb
ls_trsyntax:                                ; pl_syntax (trap_syntax): a TRAPPABLE
                ld      a,2                 ; ERR 2 -- scrstmt.asm's SCREEN arity
                jr      ls_raise            ; (sub/filestmt.asm's fs_trsyntax until 2d)
ls_fail_ifc:                                ; SAVE "GRP:": ERR 5 (fs's fo_fail_ifc)
                ld      e,5
                ld      a,e
ls_raise:                                   ; A = the ERR code (sub/pgmedit.asm's;
                ld      ix,p0_raise_error   ; sub/filestmt.asm's fs_raise until 2d)
                jp      p1cb
