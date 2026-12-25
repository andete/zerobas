; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; screen.asm — CLS and the end of KEY LIST.
;
;   CLS                                     clear the screen
;
; SCREEN, COLOR, WIDTH and KEY (OFF / ON / LIST / n,"text") live in the overflow ROM
; (overflow/scrstmt.asm, page 0): one CALSLT per statement, entered through ex_open's
; shared `ld c,a` byte in front of ex_sub2 (basic/program.asm), calling main back
; through p0cb (docs/spec-sub2-p0cb.md). What stays here is what is shared or
; cannot be reached any other way:
;   ex_cls                 CLS.
;   key_list               KEY LIST's print loop, overflow/scrstmt.asm's continuation.
;
; CLS is a thin wrapper over the documented C-BIOS screen entry point; this file
; programs no VDP registers itself:
;   CLS -> CLS ($00C3)
;
; Clean-room: original code. Statement *semantics* from the public MSX-BASIC
; language reference; every BIOS entry point and work-area address is traced to
; the MSX Assembly Page / MSX2 Technical Handbook / C-BIOS (see sysvars.inc and
; PROVENANCE.md). No disassembly.
;
; ex_cls is entered with HL on its statement token and continues the line via
; `jp pop_exec`. The C-BIOS entry points make no register guarantees, so HL is
; guarded across every call.

; --- ex_cls: CLS -----------------------------------------------------------
ex_cls:
                ; The statement must end here BEFORE the screen goes: `CLS 1` /
                ; `CLS=1` raise Syntax error with the screen intact on the VG-8020.
                ; Evidence: evidence/stmteq_run.out.
                call    stmt_bare_end       ; past the CLS token; Z iff 0 or ':'
                jp      nz,stmt_error
                push    hl
                xor     a                   ; CLS requires the zero flag set on entry
                call    CLS
                jp      pop_exec            ; pop hl + exec_stmt

; --- key_list: KEY LIST -------------------------------------------------------
; Reached from the overflow ROM's scr_key (overflow/scrstmt.asm) through exs_tail, with HL = the
; cursor. Each of the ten keys is a line of its 16 cells through CNVCHR, as on the
; references: a $01 with $40-$5F after it is printed as it is, any other $01 is
; dropped, and a control code, a NUL or $7F prints as a space.
; Evidence: evidence/keylist_probe.out.
key_list:
                push    hl
                ld      hl,FNKSTR
                ld      c,10
kl_key:
                ld      b,16
kl_char:
                ld      a,(hl)
                inc     hl
                call    CNVCHR
                jr      nc,kl_next          ; a graphic header: the next one tells
                jr      z,kl_plain
                push    af
                ld      a,1                 ; a graphic character, header first
                rst     $18
                pop     af
                add     a,$40
                jr      kl_out
kl_plain:
                cp      $7F
                jr      z,kl_space
                cp      ' '
                jr      nc,kl_out
kl_space:
                ld      a,' '
kl_out:
                rst     $18
kl_next:
                djnz    kl_char
                call    print_crlf
                dec     c
                jr      nz,kl_key
                jp      pop_exec            ; pop hl + exec_stmt
