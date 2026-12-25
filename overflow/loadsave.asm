; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, moved out of basic/save.asm, basic/bload.asm and basic/cload.asm; the
; provenance stated there applies (cassette format: MSX2 Technical Handbook). No disassembly.
; loadsave.asm -- zerobas-overflow PAGE 1 (OVF_IDX_LOADSAVE): the statements on the tape's own formats, CSAVE, CLOAD, and BSAVE and BLOAD
; to and from a tape. It holds what they read of the program's text; the tape itself is overflow/save.asm's, overflow/bload.asm's and
; overflow/tapeprog.asm's. OPEN, SAVE, LOAD, MERGE and RUN are main's (basic/filestmt.asm).
;
; Entered from main's ex_ls (basic/program.asm) through ovf_call.
;   in   C = the statement's token; HL = the cursor, on the token for CSAVE and CLOAD, behind the name for BSAVE and BLOAD, whose name
;        and device main has read already (FILNAM)
;   out  DE = the main address to go on at, HL = what it expects: exec_stmt (HL = the cursor), end_line_end, bload_cont
; It is never reached through p1cb: the program must not go on inside this CALSLT.
;
; Main's other routines are reached through p1cb (overflow/overflow.asm) with their p0_ names. An error raised there never returns.

ls_tenant:                                  ; C = the token (A = the slot id)
                ld      a,c
                cp      CSAVE_TOKEN
                jp      z,ls_csave
                cp      CLOAD_TOKEN
                jp      z,ls_cload
                cp      BSAVE_TOKEN
                jr      z,ls_bsave

; BLOAD "CAS:name" [,R] [,offset]
                ld      de,0
                ld      (BL_OFS),de
                xor     a
                ld      (RUNFLAG),a
                call    ls_end
                jr      z,lbl_done
                cp      ','
                jp      nz,ls_syntax
                push    hl
                call    p0_chrgtr
                ld      ix,p0_upcase
                call    p1cb
                pop     de
                cp      'R'
                jr      nz,lbl_ofs
                ld      a,1
                ld      (RUNFLAG),a
                ld      ix,p0_stmt_bare_end
                call    p1cb
                jr      z,lbl_done
                cp      ','
                jp      nz,ls_syntax
                inc     hl
lbl_ofs:
                ld      ix,p0_eval_addr
                call    p1cb
                ld      (BL_OFS),de
                call    ls_end
                jp      nz,ls_syntax
lbl_done:
                ld      (FN_RESUME),hl
                ld      de,p0_bload_cont
                ret

; BSAVE "CAS:name",start,end [,entry]
ls_bsave:
                call    ls_comma_eval
                ld      (CURPTR),de
                ld      (EXECPTR),de        ; the entry, when none is given
                call    ls_comma_eval
                ld      (TSV_END),de
                ld      ix,p0_skip_comma
                call    p1cb
                jr      nz,lbs_open
                call    ls_comma_eval
                ld      (EXECPTR),de
lbs_open:
                ld      a,SV_OP_BSV_CAS
ls_sv_tenant:
                push    hl
                ld      ix,p0_sv_tenant
                call    p1cb                ; an error is raised there
                pop     hl
ls_exec:
                ld      de,p0_stmt_ret
                ret
ls_pop_exec:
                pop     hl
                jr      ls_exec

; CLOAD [name] and CLOAD? [name]
ls_cload:
                inc     hl
                xor     a
                ld      (CASVFY),a
                call    ls_skipsp
                cp      PRINT_TOKEN         ; the ?
                jr      nz,lcl_name
                inc     hl
                ld      a,1
                ld      (CASVFY),a
                xor     a
                ld      (CAS_VMIS),a
lcl_name:
                call    ls_end
                jr      nz,lcl_named
                ld      hl,CAS_WANT         ; no name: the next one on the tape
                ld      (hl),' '
                jr      lcl_load
lcl_named:
                ld      ix,p0_cas_name
                call    p1cb
lcl_load:
                call    do_tape_prog
                ld      a,1
                ld      (PRMWANT),a         ; a prompt without H.READ, as on the reference
                ld      de,p0_end_line_end
                ret

; CSAVE name [,speed]
ls_csave:
                inc     hl
                call    ls_end
                ld      ix,p0_loc_missing
                jp      z,p1cb              ; no name: Missing operand
                cp      ','
                jp      z,ls_syntax
                ld      ix,p0_cas_name
                call    p1cb
                or      a
                jp      z,ls_illegal        ; an empty one
                call    ls_csav_speed
                ld      ix,p0_lines_to_numbers ; a file holds line numbers, no addresses
                call    p1cb
                ld      a,SV_OP_SAV_CAS
                jr      ls_sv_tenant

; ls_end -- the statement's end at HL? Z = yes; A = the character, HL past the blanks.
ls_end:
                call    ls_skipsp
                ret     z
                cp      COLON
                ret
ls_comma_eval:
                ld      ix,p0_req_comma
                call    p1cb                ; past the comma, or ERR 2
                ld      ix,p0_eval_addr
                jp      p1cb                ; DE = the address, HL advanced

; ===========================================================================
; CSAVE "name"[,speed]   (main's do_csave)
; ===========================================================================
; Tokenised ($D3) to tape, through the overflow ROM's tape engine. The name is NOT optional:
; bare `CSAVE` / `CSAVE:` are 24, `CSAVE,2` is 2. It is a string expression and raw (no dot
; cut). CSAVE does NOT end the run.
ls_csav_speed:
                call    ls_skipsp
                ret     z                   ; end of statement -> no speed
                cp      COLON
                ret     z                   ; ':' separator -> no speed
                cp      ','
                jp      nz,ls_syntax        ; junk after the name
                inc     hl                  ; past the comma
                ld      ix,p0_eval_byte_arg
                call    p1cb                ; A = the speed, HL past it
                dec     a                   ; 1 / 2 -> 0 / 1
                cp      2
                jp      nc,ls_illegal       ; only ,1 / ,2: `CSAVE "X",3` is 5
                call    cas_sel             ; all 5 bytes of the set, as SCREEN ,,,n
                call    ls_skipsp                ; HL is past the speed
                ret     z                   ; clean end
                cp      COLON
                ret     z
                jp      ls_syntax           ; junk: `CSAVE "X",1,2` is 2

; ===========================================================================
; the shared parse helpers
; ===========================================================================
; ls_skipsp -- Z = end of statement, A = the first non-space, HL past the spaces. The
; `jp p1cb` tail returns to the CALLER's site (p1cb's CLPRIM returns to whatever is on the
; stack).
ls_skipsp:
                ld      ix,p0_skipsp_test
                jp      p1cb
; cas_sel -- A = 0 (1200) / 1 (2400) -> the 5-byte cassette set (LOW, HIGH, HEADER) into
; the active slots at $F406, as both references do for SCREEN ,,,n and CSAVE ,n. The tables
; are seeded at boot. HL kept; A, F, BC, DE clobbered.
; Evidence: evidence/cstables.out.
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
ls_syntax:                                  ; stmt_error, ERR 2
                ld      ix,p0_stmt_error
                jp      p1cb                ; raises; never returns
ls_illegal:                                 ; gb_illegal: ERR 5
                ld      ix,p0_gb_illegal
                jp      p1cb
ls_dio:                                     ; dpl_dio: motor off, ERR 19
                ld      ix,p0_dpl_dio
                jp      p1cb
ls_trsyntax:                                ; trappable ERR 2 (trap_syntax)
                ld      a,2
                jr      ls_raise
ls_raise:                                   ; A = the ERR code
                ld      ix,p0_raise_error
                jp      p1cb
