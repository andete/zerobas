; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; read.asm -- READ, included in front of the fixed address $4601 (basic/vars.asm).
; CLEAN-ROOM: our own code; the behaviour is measured on the reference machines from the outside.
; Basis: basic/PROVENANCE.md.

; --- ex_read: READ <var> [, <var> ...] ---
; Fill each variable from the next DATA item, read where it stands in the program, as typed.
;
; A target is any variable or array element (docs/spec-basic-readvar.md, docs/spec-basic-arylv.md), as LET and
; INPUT take it. Its type decides: a number goes through VAL's parse, a string is taken by reference.
ex_read:
                ld      de,(DATPTR)
exr_lp:                                     ; HL = the variable, DE = where reading goes on
                push    de
                call    req_letter          ; READ needs a variable
                call    tgt_parse
                ex      (sp),hl             ; [the text cursor]
                call    data_item
                jr      nc,exr_bad          ; no item left
                push    hl                  ; [the item's end]
                ex      de,hl               ; HL = the item, B = its length
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      z,exr_str
                call    val_read            ; the item as VAL reads it (`1.5`, `2E3`, `&H10`, 40000)
                jr      c,exr_nan
                push    hl                  ; [where the number ended]
                call    inp_store           ; coerced as LET does (`99999` into A% is Overflow)
                pop     hl
                call    nr_char
                pop     de                  ; the item's end
                push    de
                or      a
                sbc     hl,de
                jr      nz,exr_syn          ; `12X` stores 12, then is a Syntax error, as on the VG-8020 (evidence/readamp_run.out)
                jr      exr_next
exr_str:
                ld      a,b
                call    mk_rvdesc
                call    tgt_store_desc      ; the variable points into the program
exr_next:
                pop     de
                pop     hl
                call    skip_comma          ; more variables to fill?
                jr      z,exr_lp
                ld      (DATPTR),de         ; only now: an error leaves the position where the
                ret                         ; statement found it, as on the VG-8020
exr_nan:
                cp      6                   ; Overflow (`1E99`) is raised as it is
                jr      z,exr_raise
exr_syn:
                ld      hl,(DATLIN)         ; `12X`, `"5"`, `HELLO`: a Syntax error in the DATA line. It is
                ld      (CURLIN),hl         ; the current line from here on, as on the VG-8020
                ld      a,2                 ; (evidence/data_error_line.out)
                jr      exr_raise
exr_bad:
                ld      a,4                 ; Out of DATA
exr_raise:                                  ; no `pop` -- raise_error resets SP
                jp      raise_error
