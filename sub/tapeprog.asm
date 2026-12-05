; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, moved out of basic/cload.asm; the cassette format is the MSX2
; Technical Handbook's (see cload.asm). No disassembly.
; tapeprog.asm -- the tape program reader of CLOAD, CLOAD?, LOAD "CAS:" and RUN "CAS:"
; (sub-ROM page 1; docs/spec-sub2-p0cb.md §5). Called by ls_cload / ls_load / ls_run
; (sub/loadsave.asm) once the statement is parsed.
;
; do_tape_prog finds the file, dispatches on its id ($D3 tokenised here, $EA ASCII to
; main's cas_ascii_load) and copies or compares the program image line by line.
;
; The loop is real-time: TAPIN reads a moving tape, with about 1270 T of slack per
; byte on the worst tape measured. The BIOS is mapped in this page, so TAPION / TAPIN /
; TAPIOF are plain calls and the per-byte path makes no other crossing.
;
; Stack, from the statement's SP (S): this routine runs at S-14 (ex_ls's call,
; sr_slot's push iy, the CALSLT frame), the loop at S-16 and TAPIN at S-20.
;
; CF out (docs/spec-basic-castail.md §3.2): CF set = the load failed and has already
; reported; CF clear = loaded. ls_load / ls_run then run nothing; ls_cload returns
; either way. A tape BIOS failure (the search, TAPION, TAPIN: I/O error or Ctrl-STOP)
; raises 19 through ls_dio and never returns. Content faults (an unknown file id,
; CLOAD? of an $EA file) take dpl_err's printed `load error`.
;
; TAPIN clobbers every register: the cursors live in RAM (CLPTR, CLINK), and a count
; is pushed across each TAPIN.
do_tape_prog:
                ld      ix,p0_cas_open_match
                call    p1cb                ; find the (named) file; header consumed
                jp      c,ls_dio            ; tape error / Ctrl-STOP abort: 19
                ld      a,(CAS_HDRID)
                cp      BASIC_ID            ; tokenised BASIC -> the store/compare loop
                jr      z,ctp_data_tokenised
                cp      ASCII_ID            ; ASCII program -> cas_ascii_load
                jr      nz,ctp_bad_file     ; neither id -> unrecognised file
                ; $EA ASCII: CLOAD? verifies tokenised files only (spec §B)
                ld      a,(CAS_VERIFY)
                or      a
                jr      nz,ctp_bad_file
                ld      ix,p0_cas_ascii_load
                jp      p1cb                ; its CF is this routine's (a tail)
ctp_bad_file:                               ; `load error`, printed, CF set
                ld      ix,p0_dpl_err
                jp      p1cb
ctp_data_tokenised:
                ; The program data is a separate tape block: its own TAPION.
                call    TAPION
                jp      c,ls_dio            ; -> 19

                ; --- start a fresh program: store cursor at the text base ---
ctp_begin:                                  ; (tests/test_loadbase.py enters here,
                                            ;  through tests/msxtest.py's sub bridge)
                ld      hl,(TXTTAB)         ; at the text base as it stands
                ld      (CLPTR),hl
                ld      hl,0                ; the saving machine's text base is not
                ld      (CLINK),hl          ; known (a program saved with TXTTAB at
                                            ; $C001 differs; scratchpad/txttab_saveload.out):
                                            ; 0 marks the first line, which is scanned

                ; --- the program image, up to the $0000 end link ---
                ; TAPIN gives no end of data (past the block it waits on silence),
                ; so the read stops exactly at the $0000 link.
                ;
                ; A body may hold $00 (INT2 `$1C lo hi`, &H, line references), so
                ; the length comes from the links: each saved link is the address
                ; of the next line, so body = this link - previous link - 4. Link
                ; and line number are stored as read; load_commit_prog relinks.
ctp_line:
                call    TAPIN               ; link low
                jp      c,ls_dio            ; -> 19
                push    af                  ; preserve link-low: TAPIN clobbers C
                call    TAPIN               ; link high
                jr      c,ctp_err_pop       ; drops link-low's word (ls_dio reads
                                            ; no register; the raise resets SP)
                ld      b,a                 ; B = link high
                pop     af
                ld      c,a                 ; C = link low (restored)
                                            ; BC = saved link word L_n = A_{n+1}
                ld      a,b
                or      c
                jp      z,ctp_done          ; $0000 link -> program complete

                ; body length = L_n - A_n - 4   (A_n = CLINK = previous link word)
                ld      hl,(CLINK)          ; HL = A_n
                ld      (CLINK),bc          ; advance CLINK = L_n for the next line
                ld      a,h                 ; A_n = 0 is the first line,
                or      l                   ; whose length the links cannot give --
                ld      de,$FFFF            ; DE = $FFFF: scan it (flags kept)
                jr      z,ctp_len
                ld      a,c
                sub     l
                ld      e,a
                ld      a,b
                sbc     a,h
                ld      d,a                 ; DE = L_n - A_n = full line length
                dec     de
                dec     de
                dec     de
                dec     de                  ; DE = body length (incl. its $00 term)

                ; bounds: this line's header (>=4 bytes) must fit below TXTMAX
ctp_len:
                push    de                  ; guard body length across TAPIN/stores
                ld      hl,(CLPTR)
                ld      de,(TXTCEIL)        ; the ceiling, less the
                dec     de                  ;  4-byte header
                dec     de
                dec     de
                dec     de
                or      a
                sbc     hl,de
                jr      nc,ctp_oom_pop

                ; store or compare (CLOAD?) the link word
                ld      a,c
                call    cas_put
                ld      a,b
                call    cas_put

                ; line number (2 bytes)
                call    TAPIN
                jr      c,ctp_err_pop
                call    cas_put
                call    TAPIN
                jr      c,ctp_err_pop
                call    cas_put
                pop     de                  ; DE = body length
                ld      a,d                 ; $FFFF -> the first line,
                and     e                   ; copied up to its own $00
                inc     a
                jr      z,ctp_scan

                ; token body: copy exactly DE bytes, $00s included
ctp_body:
                ld      a,d
                or      e
                jr      z,ctp_line          ; whole body copied -> next line
                push    de                  ; guard remaining count across TAPIN
                ld      hl,(CLPTR)          ; bounds check
                ld      de,(TXTCEIL)
                or      a
                sbc     hl,de
                jr      nc,ctp_oom_pop
                call    TAPIN
                jr      c,ctp_err_pop
                call    cas_put             ; store or compare the body byte
                pop     de                  ; DE = remaining count
                dec     de
                jr      ctp_body

; ctp_err_pop / ctp_oom_pop -- drop the pushed count (or link-low's AF) first.
ctp_err_pop:
                pop     de
                jp      ls_dio              ; -> 19
ctp_oom_pop:
                pop     de
                jr      ctp_oom

; ctp_scan -- copy the first line's body up to its $00, passing over
; the bytes of each constant (tok_payload: a constant may hold $00), then go on
; by link deltas from CLINK = L_1. Same bounds check and errors as ctp_body.
ctp_scan:
                ld      e,0                 ; E = constant bytes still to pass
ctps_lp:
                push    de
                ld      hl,(CLPTR)          ; bounds check (as ctp_body)
                ld      de,(TXTCEIL)
                or      a
                sbc     hl,de
                jr      nc,ctp_oom_pop
                call    TAPIN
                jr      c,ctp_err_pop
                pop     de
                ld      d,a                 ; D = the byte (cas_put keeps D, E)
                call    cas_put
                ld      a,e
                or      a
                jr      z,ctps_tok
                dec     e                   ; inside a constant: any byte, $00 too
                jr      ctps_lp
ctps_tok:
                or      d                   ; A = the byte
                jp      z,ctp_line          ; its $00: the first line is done
                call    tok_payload         ; A = its constant's length (C clobbered)
                ld      e,a
                jr      ctps_lp

ctp_done:
                call    TAPIOF              ; motor off (program fully read)
                ld      a,(CAS_VERIFY)
                or      a
                jr      nz,ctp_verify_done  ; CLOAD? -> report, do NOT mutate memory
                ; the commit (end marker, PRGEND, relink, H.STKE). CF clear.
                ld      ix,p0_load_commit_prog
                jp      p1cb

; --- ctp_verify_done: CLOAD? at the end of the tape: Ok or Verify error -------
; Memory is untouched; CAS_VMIS holds the verdict. A length change almost always
; differs in the link words. Not caught: a tape that is an exact prefix of a longer
; program in memory (spec §B).
ctp_verify_done:
                ld      a,(CAS_VMIS)
                or      a
                ret     z                   ; no difference -> Ok (memory intact)
                ; FALL THROUGH: a byte differed -> "Verify error"
; ctp_verify_error -- a CLOAD? mismatch raises error 20, `Verify error`, setting ERR
; and ERL, as the VG-8020 (scratchpad/cloadverr_run.out). The motor is already off;
; the raise's SP reset discards this frame.
ctp_verify_error:
                ld      a,20
                ld      ix,p0_raise_error
                jp      p1cb

ctp_oom:
                call    TAPIOF              ; stop the motor before reporting
                ld      a,(CAS_VERIFY)
                or      a
                jr      nz,ctp_verify_error ; CLOAD? overrun = mismatch, do NOT wipe
                ; CF set, an empty program, "Out of memory" (shared with disk LOAD)
                ld      ix,p0_dpl_oom
                jp      p1cb

; --- cas_put: store or compare one program byte at CLPTR, advance CLPTR -------
; CAS_VERIFY = 0: store A. CAS_VERIFY = 1 (CLOAD?): compare A with the byte in memory
; and set the sticky CAS_VMIS on a difference, writing nothing. CLPTR advances either
; way.
;   in: A = the byte read from tape. Preserves B, DE; clobbers A, C, HL.
cas_put:
                ld      c,a                 ; C = the byte
                ld      hl,(CLPTR)
                ld      a,(CAS_VERIFY)
                or      a
                ld      a,c                 ; A = the byte back
                jr      nz,cput_cmp
                ld      (hl),a              ; load mode: store the byte
                jr      cput_adv
cput_cmp:
                cp      (hl)                ; verify: compare vs the in-memory byte
                jr      z,cput_adv
                ld      a,1
                ld      (CAS_VMIS),a        ; mismatch -> sticky
cput_adv:
                inc     hl
                ld      (CLPTR),hl
                ret

; tok_payload comes from basic/tokpay-body.inc, included by sub/casmatch.asm.
