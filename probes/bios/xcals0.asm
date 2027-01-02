; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XCALS0 -- CALSLT and CALLF into page 0 of slot 0-1, 0-2 and 0-3, where the main ROM is in slot 0-0: the call takes the
; BIOS's own page away. Run by probes/bios/xcals0.py, which puts probes/bios/xcals0t.asm in those three places. The case runs
; from RAM ($EA00). The address is $0138, the main ROM's RSLREG (A := the slot register): where the target did not run,
; that is what the call reached. Per case 48 bytes from CAP+3:
;   +0 the slot register in the target  +1 IFF there  +2 slot 0's secondary selection there  +3,4 the caller's SP minus the
;   target's  +5..16 AF BC DE HL IX IY in the target  +17 1 when it ran  +18,19 the address it returns to
;   +20 $FCC5 there  +21 the subslot it is in  +22 interrupts taken in it  +23..34 AF BC DE HL IX IY after the call
;   +35 the slot register after  +36 IFF after  +37 slot 0's selection after  +38 $FCC5 after  +39,40 SP after minus before
;
; CLEAN-ROOM: 100% own code; published BIOS entries, the published slot registers and work-area cells.
;
; @cap C000
; @caplen 0340
; @timeout 40

DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E900
tp      equ     $E902
csp     equ     $E904
op      equ     $E906
slot    equ     $E907
iylo    equ     $E908
flg     equ     $E909
ei_     equ     $E90A
ra      equ     $E910
TREC    equ     $E920
RAMB    equ     $EA00

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0
init:
                di
                ld      hl, DONE
                ld      de, DONE+1
                ld      bc, $0340
                ld      (hl), 0
                ldir
                ld      hl, blk
                ld      de, RAMB
                ld      bc, blk_end - blk
                ldir
                jp      RAMB
; C = slot 0's secondary selection; no stack. Returns to IX. Changes A, B.
rdsec:
                in      a, ($A8)
                ld      b, a
                and     $3F
                out     ($A8), a
                ld      a, ($FFFF)
                cpl
                ld      c, a
                ld      a, b
                out     ($A8), a
                jp      (ix)
blk:
                in      a, ($A8)
                ld      (CAP), a
                ld      a, ($FCC1)
                ld      (CAP+1), a
                ld      hl, CAP+2
                ld      (ptr), hl
                ld      hl, RAMB + cases - blk
                ld      (tp), hl
next:
                di
                ld      hl, (tp)
                ld      a, (hl)
                inc     a
                jp      z, RAMB + finish - blk
                ld      de, op
                ld      bc, 5
                ldir
                ld      (tp), hl
                ld      hl, DONE                ; the case under way, for a run that does not finish
                inc     (hl)
                ld      hl, TREC
                ld      b, 24
cl:
                ld      (hl), 0
                inc     hl
                djnz    cl
                ld      a, (slot)
                ld      (RAMB + cf_slt - blk), a
                ld      hl, (iylo)              ; L: IY's low byte
                ld      h, a
                push    hl
                pop     iy
                ld      ix, $0138
                ld      a, (flg)
                ld      c, a
                ld      b, $A5
                push    bc
                ld      bc, $1357
                ld      de, $9BDF
                ld      hl, $2468
                ld      a, (op)
                or      a
                jr      nz, do_cf
                pop     af
                ld      (csp), sp
                call    RAMB + mayei - blk
                call    $001C
                jr      after
do_cf:
                ld      ix, $4321
                ld      iy, $8765
                pop     af
                ld      (csp), sp
                call    RAMB + mayei - blk
                rst     $30
cf_slt:         db      0
                dw      $0138
after:
                ld      (ra+6), hl
                push    af
                pop     hl
                ld      (ra), hl
                ld      (ra+2), bc
                ld      (ra+4), de
                ld      (ra+8), ix
                ld      (ra+10), iy
                ld      a, i
                push    af
                ld      a, i
                push    af
                di
                pop     hl
                ld      a, l
                pop     hl
                or      l
                rrca
                rrca
                and     1
                ld      e, a                    ; IFF after
                ld      hl, (csp)               ; SP: the caller's minus the target's
                push    hl
                ld      bc, (TREC+3)
                or      a
                sbc     hl, bc
                ld      (TREC+3), hl
                pop     bc
                ld      hl, 0
                add     hl, sp
                or      a
                sbc     hl, bc
                push    hl
                push    de
                ld      hl, TREC
                ld      de, (ptr)
                ld      bc, 23
                ldir
                ld      hl, ra
                ld      bc, 12
                ldir
                in      a, ($A8)
                ld      (de), a
                inc     de
                pop     bc
                ld      a, c
                ld      (de), a
                inc     de
                ld      ix, RAMB + rs_ret - blk
                jp      rdsec                   ; page 3 goes away for a moment: from the cartridge
rs_ret:
                ld      a, c
                ld      (de), a
                inc     de
                ld      a, ($FCC5)
                ld      (de), a
                inc     de
                pop     hl
                ld      a, l
                ld      (de), a
                inc     de
                ld      a, h
                ld      (de), a
                ld      hl, (ptr)
                ld      de, 48
                add     hl, de
                ld      (ptr), hl
                jp      RAMB + next - blk
mayei:                                          ; EI where the case asks for it; the flags stay
                push    af
                ld      a, (ei_)
                or      a
                jr      z, mayei_no
                pop     af
                ei
                ret
mayei_no:
                pop     af
                ret
finish:
                ld      a, $A5
                ld      (DONE), a
                jr      $
cases:                                          ; op (0 CALSLT, 1 CALLF), slot ID, IY low, F, EI
                db      0, $84, $65, $5A, 0
                db      0, $88, $65, $5A, 0
                db      0, $8C, $65, $5A, 0
                db      0, $84, $C3, $A5, 0
                db      0, $84, $65, $5A, 1
                db      0, $8C, $65, $5A, 1
                db      0, $F4, $65, $5A, 0
                db      1, $84, $65, $5A, 0
                db      1, $8C, $65, $A5, 0
                db      1, $88, $65, $5A, 1
                db      0, $84, $65, $5A, 0
                db      0, $80, $65, $5A, 0
                db      1, $80, $65, $5A, 0
                db      0, $00, $65, $5A, 0
                db      0, $80, $65, $5A, 1
                db      $FF
blk_end:
