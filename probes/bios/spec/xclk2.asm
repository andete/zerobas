; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XCLK2 -- docs/msx2/sub/REDCLK.md / WRTCLK.md: the sub-ROM's REDCLK ($01F5) and WRTCLK ($01F9) through EXTROM,
; recorded as relations, so that the result does not depend on the time of day or on the battery-backed settings: a
; value is recorded XOR what the clock IC gives through its published ports ($B4 the register, $B5 the data).
; REDCLK: 72 cases, C = $00-$3F and then $40, $80, $C0, $C5, $6A, $9B, $FF, $D5 (bits 7-6 set). MODE (register 13) on
; entry = the block XOR 1, 2 or 3 in turn, with TE / AE = register AND 3. The named register is read by port before
; and after the call, and the case repeated if a tick of the clock changed it.
; WRTCLK: 30 cases: blocks 2 and 3, registers 0-12, then C = $2D, $3D (MODE as the target), $E1 and $B2 (bits 7-6 set);
; MODE on entry as above; the register is read back by port and restored.
; The capture (CAP = C001): +0 $A5 when finished; from +2 a 10-byte record per case, REDCLK's first:
;   +0 C on entry, +1 MODE on entry, +2 MODE after, +3 REDCLK: A XOR the port's value, WRTCLK: A after,
;   +4 REDCLK: F XOR the flags of AND $0F on the port's value, WRTCLK: F after, +5 B XOR $B1, +6 C after XOR C on entry,
;   +7 0 if DE and HL are kept, else 1, +8 IFF2 (read twice; entered with interrupts off), +9 WRTCLK: the bits that
;   the register holds of the value written, which is ($50 OR (register XOR $0A)).
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xclk2.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries, the clock IC's published ports.
;
; @cap C000
; @caplen 0400
; @timeout 60
EXTROM  equ     $015F
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E900
mode0   equ     $E902                   ; MODE as found
kind    equ     $E903                   ; 0 REDCLK, 1 WRTCLK
cc      equ     $E904                   ; C on entry
mode    equ     $E905                   ; MODE on entry
port1   equ     $E906                   ; the register before the call
wval    equ     $E907
rAF     equ     $E908
rBC     equ     $E90A
rIFF    equ     $E90C
rKEEP   equ     $E90D
rMODE   equ     $E90E
turn    equ     $E90F
idx     equ     $E910

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $03FF
                ld      (hl), 0
                ldir
                ld      a, 13
                out     ($B4), a
                in      a, ($B5)
                and     15
                ld      (mode0), a
                ld      hl, CAP+2
                ld      (ptr), hl
                ld      a, 1
                ld      (turn), a
                xor     a
                ld      (kind), a
                ld      (idx), a
r_next:
                ld      a, (idx)
                cp      64
                jr      c, r_c
                sub     64
                cp      8
                jr      z, r_done
                ld      e, a
                ld      d, 0
                ld      hl, rtab
                add     hl, de
                ld      a, (hl)
r_c:
                ld      (cc), a
                call    onecase
                ld      hl, idx
                inc     (hl)
                jr      r_next
r_done:
                ld      a, 1
                ld      (kind), a
                xor     a
                ld      (idx), a
w_next:
                ld      a, (idx)
                cp      30
                jr      z, w_done
                ld      e, a
                ld      d, 0
                ld      hl, wtab
                add     hl, de
                ld      a, (hl)
                ld      (cc), a
                call    onecase
                ld      hl, idx
                inc     (hl)
                jr      w_next
w_done:
                ld      a, 13
                out     ($B4), a
                ld      a, (mode0)
                out     ($B5), a
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                ei
fin:
                jr      fin

; one case: (kind), (cc)
onecase:
                ; MODE on entry: the block XOR turn, TE / AE = register AND 3
                ld      a, (cc)
                rrca
                rrca
                rrca
                rrca
                and     3
                ld      b, a
                ld      a, (turn)
                xor     b
                ld      b, a
                ld      a, (cc)
                and     3
                rlca
                rlca
                or      b
                ld      (mode), a
o_again:
                call    pread
                ld      (port1), a
                ; the value to write: the register's number XOR $0A, bits 7-4 not 0
                ld      a, (cc)
                and     15
                xor     $0A
                or      $50
                ld      (wval), a
                ld      a, 13
                out     ($B4), a
                ld      a, (mode)
                out     ($B5), a
                ld      a, (cc)
                ld      c, a
                ld      b, $B1
                ld      de, $D1E1
                ld      hl, $4A5B
                ld      ix, $01F5
                ld      a, (kind)
                or      a
                ld      a, $5C
                jr      z, o_call
                ld      ix, $01F9
                ld      a, (wval)
o_call:
                call    EXTROM
                push    hl
                push    de
                push    af
                ld      (rBC), bc
                pop     hl
                ld      (rAF), hl
                ld      a, i
                jp      pe, o_on                ; IFF2 set; a 0 is read again, as an
                ld      a, i                    ; interrupt taken during LD A,I reads 0
                jp      pe, o_on
                xor     a
                jr      o_iff
o_on:
                ld      a, 1
o_iff:
                di
                ld      (rIFF), a
                pop     de
                pop     hl
                ld      bc, $4A5B
                or      a
                sbc     hl, bc
                ld      a, h
                or      l
                ex      de, hl
                ld      bc, $D1E1
                or      a
                sbc     hl, bc
                or      h
                or      l
                jr      z, o_kept
                ld      a, 1
o_kept:
                ld      (rKEEP), a
                ld      a, 13
                out     ($B4), a
                in      a, ($B5)
                and     15
                ld      (rMODE), a
                call    pread
                ld      e, a                    ; E = the register after
                ld      a, (kind)
                or      a
                jr      nz, o_rec
                ld      a, (port1)
                cp      e
                jp      nz, o_again             ; the clock ticked
o_rec:
                ld      ix, (ptr)
                ld      a, (cc)
                ld      (ix+0), a
                ld      a, (mode)
                ld      (ix+1), a
                ld      a, (rMODE)
                ld      (ix+2), a
                ld      a, (rBC+1)
                xor     $B1
                ld      (ix+5), a
                ld      a, (cc)
                ld      hl, rBC
                xor     (hl)
                ld      (ix+6), a
                ld      a, (rKEEP)
                ld      (ix+7), a
                ld      a, (rIFF)
                ld      (ix+8), a
                ld      a, (kind)
                or      a
                jr      nz, o_w
                ld      a, e
                ld      hl, rAF+1
                xor     (hl)
                ld      (ix+3), a
                ld      a, e
                and     $0F
                push    af
                pop     bc
                ld      a, (rAF)
                xor     c
                ld      (ix+4), a
                jr      o_next
o_w:
                ld      hl, (rAF)
                ld      (ix+3), h
                ld      (ix+4), l
                ld      (ix+9), e
                ; the register as found (MODE itself is set at each case)
                ld      a, (cc)
                and     15
                cp      13
                jr      z, o_next
                ld      a, (port1)
                out     ($B5), a                ; pread left its register selected
o_next:
                ld      de, 10
                add     ix, de
                ld      (ptr), ix
                ld      a, (turn)
                inc     a
                cp      4
                jr      nz, o_turn
                ld      a, 1
o_turn:
                ld      (turn), a
                ret

; A = the register (cc) by port: MODE := its block with TE and AE as in (mode); the register stays selected
pread:
                ld      a, 13
                out     ($B4), a
                ld      a, (cc)
                rrca
                rrca
                rrca
                rrca
                and     3
                ld      b, a
                ld      a, (mode)
                and     $0C
                or      b
                out     ($B5), a
                ld      a, (cc)
                and     15
                out     ($B4), a
                in      a, ($B5)
                and     15
                ret

rtab:
                db      $40, $80, $C0, $C5, $6A, $9B, $FF, $D5
wtab:
                db      $20, $21, $22, $23, $24, $25, $26, $27, $28, $29, $2A, $2B, $2C
                db      $30, $31, $32, $33, $34, $35, $36, $37, $38, $39, $3A, $3B, $3C
                db      $2D, $3D, $E1, $B2

                ds      $8000 - $, $FF
