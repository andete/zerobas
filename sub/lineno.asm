; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; lineno.asm -- the ASCII line-number scanner as a page-1 sub-ROM tenant
; (SUBROM_IDX_PARSELN). See docs/spec-rom-region-evict-lineno.md and rank 4 of
; docs/rom-region-structure-review.md §7.
;
; The body calls nothing at all (no BIOS, no main low region, no main page 1, no
; CALSLT of its own), so it is legal on either island. It is cold: dl_store calls
; it once per typed or loaded numbered line, just before `tokenise`, itself a
; sub-ROM tenant.
;
; Clean-room: own code. The blank and zero-separator rules it implements were
; pinned black-box against the VG-8020 and the CF-3300
; (docs/lnblank-msx1-characterization.md); no ROM bytes lifted.

; parseln_tenant -- the marshalling shell. IN: HL -> the first digit (passed
; through subrom_call/CALSLT). OUT: PLN_NUM = the line number, PLN_PTR = HL at the
; body. Nothing rides in registers: CALSLT owns them on the way out. Cannot fail;
; dl_store's ceiling check judges the value, not this routine.
; Evidence: tools/carve_scout.py.
parseln_tenant:
                call    pln_scan
                ld      (PLN_NUM),bc
                ld      (PLN_PTR),hl
                ret

; --- pln_scan: ASCII decimal at (HL) -> BC, HL advanced past the number -------
; Accumulates BC = BC*10 + digit (16-bit; overflow saturates, see pl_sat).
; Clobbers A, HL.
;
; A blank inside the number is transparent (docs/spec-basic-lnblank.md):
; `2 0 REMX` stores line 20, `2 0 0 REMX` line 200, as measured on both the
; VG-8020 and the CF-3300 (docs/lnblank-msx1-characterization.md §1).
;
; A blank is transparent only when a digit follows it. Consuming blanks greedily
; gives the right line number but the wrong body: the reference keeps every blank
; of the run except one, so `20  REMX` stores ` REM X`. The scan looks ahead
; across the run and commits to it only when it ends in a digit.
;
; The separator eaten depends on the value, not the text. Exactly one blank
; separates the number from the body, unless the line number is zero, when none
; is eaten (`0 REMX` -> ` REM X`, `00 REMX` -> ` REM X`, `01 REMX` -> `REM X`).
; `0 0 REMX` reaches zero through a blank and still eats none. This lives here
; rather than in dl_store because it is the same decision: the run of blanks that
; did not end in a digit is where the body begins.
pln_scan:
                ld      bc,0
pl_lp:
                ld      a,(hl)
                sub     '0'
                cp      10
                jr      nc,pl_blank         ; not a digit (A = the byte - '0')
                push    hl                  ; BC = BC*10 + A
                ld      h,b
                ld      l,c
                add     hl,hl               ; 2*acc
                jr      c,pl_sat
                add     hl,hl               ; 4*acc
                jr      c,pl_sat
                add     hl,bc               ; 5*acc
                jr      c,pl_sat
                add     hl,hl               ; 10*acc
                jr      c,pl_sat
                ld      c,a
                ld      b,0
                add     hl,bc               ; + digit
                jr      c,pl_sat
                ld      b,h
                ld      c,l
                pop     hl
                inc     hl
                jr      pl_lp
pl_sat:
                ; A carry out of the BC*10+digit chain means the number passed 65535.
                ; The ceiling check in dl_store cannot see a wrapped accumulator
                ; (`99999` wraps to 34463, under the ceiling), so overflow is caught
                ; here and saturates to $FFFF, which that check rejects.
                ;
                ; The remaining digits are not consumed: the caller refuses the line
                ; and never reads HL again. The `pop` balances the push above.
                pop     hl
                ld      bc,$FFFF
                ret
pl_blank:
                ; Not a digit. Only a blank can continue the number; anything else
                ; ends it here, with HL on it (`20REMX`, `2 X=1`).
                push    hl                  ; where the run of blanks starts
                call    ldr_skipsp          ; ANY run is transparent, not just one
                sub     '0'
                cp      10
                jr      nc,pl_bl_end
                pop     af                  ; a digit follows -> the run belonged to
                jr      pl_lp               ; the number; keep the advanced HL
pl_bl_end:
                cp      256-'0'
                jr      z,pl_bl_eos
                pop     hl                  ; back to where it began
                ld      a,(hl)
                cp      ' '
                ret     nz                  ; no space there: the body begins here. A TAB is
                                            ; part of it, as on the CF-3300
                ld      a,b                 ; the number/body separator: exactly one
                or      c                   ; blank, and NONE when the value is zero
                ret     z
                inc     hl
                ret
pl_bl_eos:                                  ; only blanks to the line's end: no body, so the line
                pop     af                  ; is deleted, as on the CF-3300. HL is on the 0
                ret
