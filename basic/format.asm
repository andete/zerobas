; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; format.asm -- the CALL statement's main-ROM side: the name goes to the disk ROM's STATEMENT entry.
;
;   CALL name            (or the abbreviation _name)
;
; As an MS-BASIC: the name, upper case, goes to PROCNM, 0-terminated, and the expansion ROM's STATEMENT
; handler (the word at $4004 of its header) is called in its slot with HL on the text after the name. CF = 0
; back: it took the statement, HL past it. CF = 1, or no disk ROM (DRVTBL's count 0): Syntax error. The disk
; ROM's handler runs CALL FORMAT and CALL SYSTEM (disk/kernel-basent.asm stmt_hdl).
;
; Clean-room: original code. The CALL token ($CA) is oracle-locked to the VG-8020 crunch; PROCNM and the
; expansion-ROM header are the MSX2 Technical Handbook's. No disassembly. See basic/PROVENANCE.md §CALL FORMAT.

; --- ex_call / _<name> -- extended-statement dispatch -----------------------
; HL -> the CALL token (ex_call) or the '_' char (ex_call_us).
ex_call:
ex_call_us:
                inc     hl                  ; past the CALL token, or past '_'
exc_name:
                call    skip_spaces
                ld      de,PROCNM
                ld      b,15
exn_lp:
                call    is_ident_cont       ; a letter or a digit (spaces skipped, as in a name)
                jr      nc,exn_end
                call    upcase
                ld      (de),a
                inc     de
                inc     hl
                djnz    exn_lp
exn_end:
                xor     a
                ld      (de),a
                ld      a,(DISKSLOT_OK)
                or      a
                jp      z,stmt_error        ; no expansion ROM takes it
                push    hl
                ld      a,(DISKSLOT)
                ld      hl,$4004            ; the header's STATEMENT word
                push    af
                call    RDSLT
                ld      e,a
                pop     af
                push    af
                push    de                  ; RDSLT changes DE
                inc     hl
                call    RDSLT
                pop     de
                ld      d,a
                push    de
                pop     ix
                pop     iy                  ; IYh = the slot
                pop     hl
                call    CALSLT
                ei
                jp      c,stmt_error        ; not its name
                jp      exec_stmt

; --- disk_error: raise the last DSKIO failure's code, else the old face --------
; Evidence: docs/spec-basic-diskerr.md.
; Every post-tenant DSKIO-failure exit of the disk verbs comes here instead of
; load_error: with a code pending (the disk tenant's dskio_calslt mapped it, e.g.
; 70 for an empty drive) it is raised, so ON ERROR traps it and ERR/ERL read it;
; with none pending (a bad BPB after a successful read, an absent sub-ROM) the
; `load error` face is unchanged. The cassette exits keep load_error itself.
disk_error:
                call    se_pending          ; 0 without a disk ROM
                or      a
                jp      nz,raise_error
                jp      load_error
