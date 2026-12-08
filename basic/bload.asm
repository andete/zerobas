; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; bload.asm -- the resident (main page 1) half of the BLOAD statement.
;
; The argument parse lives in sub/loadsave.asm (ls_bload), and the cassette /
; disk-name work in the sub-ROM BLOAD tenant (sub/bload.asm), built from
; basic/bload-body.inc. Here: bload_sub (the wrapper that calls the tenant),
; bload_cont (the continuation ls_bload returns: runs the tenant, crosses to
; disk.rom for a disk file, and decides on BL_STAT), load_handoff (the `,R` call
; into the loaded program, which must not run inside a CALSLT), build_83_name,
; and load_error / err_io. parse_disk_fcb (pdfcb-body.inc) is included here as
; the resident copy, because other statements call it.
;
; Derived only from basic-spec/docs/spec-bload-r.md and spec-tokenise.md (this
; project's own black-box oracle observations) + the MSX2 Technical Handbook.
; No disassembly.
;
; Entry: ls_bload (sub/loadsave.asm), HL -> the BLOAD token. spec-tokenise.md:
; the arguments are kept verbatim as ASCII, i.e. `"CAS:",R` followed by 0x00.
;
; Device-string grammar:
;   "CAS:"            -> tape path
;   "A:name"/"B:name" -> disk path, explicit drive letter (case-insensitive)
;   "name"            -> disk path, defaults to drive A
; A disk filename needs no new token: the arguments stay verbatim ASCII in the
; crunch stream, so the tokeniser is untouched.

; The shared bodies (bload-body.inc, pdfcb-body.inc) call the interpreter's
; helpers under bl_-prefixed names so each side can bind them: resident these are
; zero-byte EQUs onto the real routines; in the tenant they bind to page-1-local
; clones (sub/bload.asm).
bl_upcase       equ     upcase
bl_load_error   equ     load_error

; --- bload_sub: tenant wrapper ---------------------------------------------
; The parse and the decision on the tenant's BL_STAT run in sub/loadsave.asm,
; which calls back through p0cb. The wrapper stays here because the tenant is
; reached through an INLINE byte that a p0cb'd caller cannot hand over (IX is
; p0cb's target). bload_cont is the continuation ls_bload returns in DE: the
; load, the disk crossing (FOPEN_SEL_BLOAD -> fopen_cross -> disk.rom hk_dpbload)
; and the status decision run here, off the sub-ROM's CALSLT; load_handoff is
; where bload_cont goes on, for the same reason, and the pinned $6CF3 lands on
; its lh_back.
;   out: BL_STAT (0 loaded / 1 load error / FOPEN_SEL_BLOAD a disk file / n ERR n)
bload_sub:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_BLOAD)
                ret

; bload_cont -- ls_bload's continuation: the load and the decision on its status,
; run once the sub-ROM's frame is off the stack. Run from the tenant, a tape load
; went ~26 B deeper than the VG-8020's (SP $F072 against $F08C) into RAM a
; no-CLEAR loader may fill. BL_STAT: 0 loaded -> load_handoff; 1 -> disk_error
; (printed); FOPEN_SEL_BLOAD -> disk.rom loads it first; n -> ERR n.
bload_cont:
                call    bload_sub           ; the sub-ROM BLOAD tenant (+ absent raise)
                ld      a,(BL_STAT)
                cp      FOPEN_SEL_BLOAD     ; a DISK file: its name is in DISK_FCB_NAME
                jr      nz,blc_stat
                call    fopen_cross         ; disk.rom loads it; A = its status
blc_stat:
                or      a
                jp      z,load_handoff      ; plain BLOAD returns; ,R calls EXECPTR
                cp      1
                jp      z,disk_error        ; a load error: printed (a continuation)
                jp      raise_error         ; A = the tenant's ERR code

; parse_disk_fcb stays resident: nine callers outside bload.asm use it (do_files,
; do_kill, do_name, do_open, do_run, ex_merge, bsv_is_disk, sav_is_disk,
; dl_is_disk). The tenant gets its own copy via bload-body.inc.
                include "basic/pdfcb-body.inc"

; load_handoff -- shared ,R exec handoff.
load_handoff:
                ; The tenant parses the `,R`/`,S` tail and leaves the cursor past it
                ; in FN_RESUME; plain BLOAD continues there, so `BLOAD "Y.BIN":PRINT 1`
                ; prints as on the CF-3300.
                ; `,R` CALLS the program, and when it returns the rest of the line
                ; runs -- `BLOAD"CAS:T",R:PRINT"[OK]"` prints [OK] on the VG-8020,
                ; direct and in a program, whatever the code does to HL/DE/BC. A
                ; `jp (hl)` would let the program's `ret` go back past the statement
                ; and end the line silently. The cursor rides the STACK across the
                ; call, not FN_RESUME: the loaded code may use RAM that is our
                ; workspace but free on the reference.
                ; Evidence: scratchpad/colon_probe.py.
                ld      hl,(FN_RESUME)
                push    hl                  ; the statement cursor, kept on the stack
                ld      hl,(EXECPTR)
                ld      a,(RUNFLAG)
                or      a
                call    nz,lh_runr          ; ,R: run it; it RETURNS here (lh_runr
                                            ; syncs VARTAB first, basic/missing.asm)
lh_back:                                    ; $6CF3's target: a game that pops our
                                            ; return and jumps there lands here with
                                            ; the cursor on top, as after a `ret`
                pop     hl
                jp      lh_adopt            ; the rest of the line runs, ,R or not --
                                            ; after adopting a VARTAB the code moved
lh_jphl:
                ; BLOAD ,R: user machine code in RAM, entered with HL = its own address and
                ; nothing else handed over (a program relying on more is outside this contract)
                ; z80flow: targets external reads=HL
                jp      (hl)

; --- build_83_name: resident marshalling shim -------------------------------
; The body (build_83_name..bn_star_fill, basic/fcbname-body.inc) lives in the
; sub-ROM page-1 tenant sub/fcbname.asm (SUBROM_IDX_FCBNAME); see
; docs/spec-basic-interrupt-traps.md §10.4. Marshal the one register input
; (HL = source ptr) and the two outputs (HL advanced -> closing quote, CF =
; reject) through RAM: subrom_call clobbers every register and forces CF=0 on
; return, so neither HL nor CF can ride back directly. BN_PTR carries the
; pointer both ways; BN_STAT carries CF back.
;   in:  HL -> first filename char.  out: HL -> closing '"', CF = reject.
build_83_name:
                ld      (BN_PTR),hl         ; source ptr -> tenant
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FCBNAME)
                ld      hl,(BN_PTR)         ; tenant wrote back the advanced ptr
                ld      a,(BN_STAT)
                rra                         ; BN_STAT bit0 -> CF (1 = reject)
                ret

; --- error path: stop the tape, drop a marker, report, return to the prompt -
; Reached when a cassette BIOS call fails (CF set), the file is not binary, or
; the arguments do not parse. Under bare C-BIOS this fires immediately: its
; TAPION/TAPIN are stubs that always set CF (observable as $EE at ERRMARK).
load_error:
                call    TAPIOF
                ld      a,$EE
                ld      (ERRMARK),a
                ld      hl,err_io
                jp      print_msg
err_io:
                db      "load error",0
