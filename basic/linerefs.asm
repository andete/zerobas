; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; linerefs.asm -- the line numbers behind GOTO and such in the whole program, from number to address and back.
;
; CLEAN-ROOM: original code; the two forms are those observed in the program text (evidence/lineptr2_probe.out). No disassembly.

; --- lines_to_numbers: every line address in the program back to its line's number, if there is any (PTRFLG): before lines move or are written
; to a file. Keeps BC, DE, HL.
lines_to_numbers:
                ld      a,(PTRFLG)
                or      a
                ret     z
ltn_all:
                xor     a
                ld      (PTRFLG),a
                ld      a,LINEADDR_TOKEN
; prg_refs: A = LINEADDR_TOKEN: the addresses become numbers. A = LINENO_TOKEN: the numbers become addresses, the place before the line as
; GOTO leaves it; for a line that is not there `Undefined line N in M` is printed. Keeps BC, DE, HL.
prg_refs:
                push    hl
                push    de
                push    bc
                ld      c,a
                ld      hl,(TXTTAB)
prf_line:
                ld      a,(hl)
                inc     hl
                or      (hl)
                jr      z,prf_done
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the line it is in
                inc     hl
prf_text:
                call    tok_skip_to
                inc     hl
                or      a
                jr      z,prf_line
                push    bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                push    hl                  ; [its high byte]
                push    de
                cp      LINEADDR_TOKEN
                jr      z,prf_number
                call    find_line_bc
                jr      c,prf_address
                push    bc
                ld      hl,rn_undefined
                call    print_string
                pop     de
                call    list_num
                pop     hl
                push    hl
                call    print_in_hl
                pop     de
                pop     hl
                jr      prf_next
prf_address:
                dec     hl
                ld      b,h
                ld      c,l
                ld      a,LINEADDR_TOKEN
                jr      prf_put
prf_number:
                ld      h,b
                ld      l,c
                inc     hl
                inc     hl
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                ld      a,LINENO_TOKEN
prf_put:
                pop     de
                pop     hl
                push    hl
                ld      (hl),b
                dec     hl
                ld      (hl),c
                dec     hl
                ld      (hl),a
                pop     hl
prf_next:
                inc     hl
                pop     bc
                jr      prf_text
prf_done:
                pop     bc
                pop     de
                pop     hl
                ret
