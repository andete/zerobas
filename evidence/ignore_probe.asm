; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; IGN.COM: reads over an unreadable sector with a disk-error routine of our own that answers Ignore.
; Per call: the registers that come back, how often the routine was asked and with what, and per 128 bytes of the
; buffer whether it holds the file's bytes (f), our fill (.) or something else (x).
; CLEAN-ROOM: our own code, documented MSX-DOS calls only.
                org     $0100
BDOS            equ     5
BUF             equ     $8000
start:          ld      hl,hcell
                ld      ($F323),hl
                ld      hl,cases
nextc:          ld      a,(hl)
                or      a
                jp      z,0
                ld      (cfn),a
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (crs),de        ; record size
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (cst),de        ; first record / sector
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (cnt),de        ; number of records / calls
                push    hl
                ld      (spsave),sp
                xor     a
                ld      (hn),a
                ld      hl,hlog
                ld      (hp),hl
                ld      hl,BUF          ; the fill
                ld      de,BUF+1
                ld      bc,5632-1
                ld      (hl),$A5
                ldir
                ld      hl,fcb+12
                ld      b,25
clr:            ld      (hl),0
                inc     hl
                djnz    clr
                ld      de,fcb
                ld      c,$0F
                call    BDOS
                ld      hl,(crs)
                ld      a,(cfn)
                cp      $27
                jr      nz,nrs
                ld      (fcb+14),hl
nrs:
                ld      hl,(cst)
                ld      (fcb+33),hl
                xor     a
                ld      (fcb+35),a
                ld      (fcb+36),a
                ld      a,l
                ld      (fcb+32),a
                ld      de,BUF
                ld      c,$1A
                call    BDOS
                ld      a,(cfn)
                call    phex
                ld      a,(crs+1)
                call    phex
                ld      a,(crs)
                call    phex
                call    psp
                ld      a,(cfn)
                cp      $14
                jr      z,seq
                cp      $21
                jr      z,seq
                cp      $2F
                jr      z,abs
                ld      hl,(cnt)
                ld      de,fcb
                ld      c,$27
                call    BDOS
                call    regs
                jr      show
abs:            ld      de,(cst)
                ld      a,(cnt)
                ld      h,a
                ld      l,0
                ld      c,$2F
                call    BDOS
                call    regs
                jr      show
seq:            ld      a,(cnt)         ; so many calls, each with its own part of the buffer
                ld      b,a
                ld      de,BUF
seq1:           push    bc
                push    de
                ld      c,$1A
                call    BDOS
                ld      de,fcb
                ld      a,(cfn)
                ld      c,a
                call    BDOS
                call    phex
                ld      a,(cfn)
                cp      $21
                jr      nz,seq2
                ld      hl,(fcb+33)
                inc     hl
                ld      (fcb+33),hl
seq2:           pop     de
                ld      hl,(crs)
                add     hl,de
                ex      de,hl
                pop     bc
                djnz    seq1
show:           call    psp
                ld      a,(fcb+34)
                call    phex
                ld      a,(fcb+33)
                call    phex
                ld      a,(fcb+32)
                call    phex
                call    psp
                ld      hl,BUF
                ld      de,(cst)        ; the byte number of the first record, for the pattern
                ld      a,(cfn)
                cp      $2F
                jr      nz,sh0
                ld      de,0
                jr      sh1
sh0:            push    hl
                ld      hl,(crs)
                call    mul
                ex      de,hl
                pop     hl
sh1:            ld      b,40
sh2:            push    bc
                ld      c,0             ; 1 = no file byte, 2 = no fill byte
                ld      b,128
sh3:            call    pat
                cp      (hl)
                jr      z,sh4
                set     0,c
sh4:            ld      a,(hl)
                cp      $A5
                jr      z,sh5
                set     1,c
sh5:            inc     hl
                inc     de
                djnz    sh3
                ld      a,'f'
                bit     0,c
                jr      z,sh6
                ld      a,'.'
                bit     1,c
                jr      z,sh6
                ld      a,'x'
sh6:            call    pch
                pop     bc
                djnz    sh2
                call    psp
                ld      a,(hn)
                call    phex
                ld      hl,hlog
                ld      a,(hn)
                cp      7
                jr      c,rp1
                ld      a,6
rp1:            or      a
                jr      z,rp9
                ld      b,a
rp2:            push    bc
                call    psp
                ld      b,7
rp3:            ld      a,(hl)
                call    phex
                inc     hl
                djnz    rp3
                pop     bc
                djnz    rp2
rp9:            ld      a,13
                call    pch
                ld      a,10
                call    pch
                pop     hl
                jp      nextc
handler:        ld      (hsave),hl
                ld      hl,(hp)
                ld      (hl),a
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),c
                inc     hl
                ld      (hl),d
                inc     hl
                ld      (hl),e
                inc     hl
                push    de
                ld      de,(hsave)
                ld      (hl),d
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hp),hl
                pop     de
                ld      a,(hn)
                inc     a
                ld      (hn),a
                cp      30
                jr      nc,quit
                ld      hl,(hsave)
                ld      c,0             ; Ignore
                ret
quit:           ld      sp,(spsave)     ; asked again and again: out of the call
                ld      a,'Q'
                call    pch
                jp      show
regs:           push    af              ; A HL DE BC
                push    bc
                push    de
                push    hl
                call    phex
                call    psp
                pop     hl
                call    phl
                pop     hl
                call    phl
                pop     hl
                call    phl
                pop     af
                ret
phl:            ld      a,h
                call    phex
                ld      a,l
                call    phex
                jr      psp
psp:            ld      a,' '
                jr      pch
phex:           push    af
                rrca
                rrca
                rrca
                rrca
                call    pnib
                pop     af
pnib:           and     15
                add     a,$90
                daa
                adc     a,$40
                daa
pch:            push    af
                push    bc
                push    de
                push    hl
                ld      e,a
                ld      c,5
                call    BDOS
                pop     hl
                pop     de
                pop     bc
                pop     af
                ret
mul:            push    bc              ; HL := HL * DE
                ld      b,h
                ld      c,l
                ld      hl,0
mu1:            ld      a,d
                or      e
                jr      z,mu2
                add     hl,bc
                dec     de
                jr      mu1
mu2:            pop     bc
                ret
pat:            ld      a,d             ; the file's byte number DE: E + 7 * D + 1, never the fill in a whole record
                add     a,a
                add     a,a
                add     a,a
                sub     d
                add     a,e
                inc     a
                ret
cfn:            db      0
crs:            dw      0
cst:            dw      0
cnt:            dw      0
spsave:         dw      0
hsave:          dw      0
hn:             db      0
hp:             dw      hlog
hcell:          dw      handler
fcb:            db      0,"B       DAT"
                ds      25
; function, record size, first record (or sector), records
cases:
                db      $27
                dw      1,0,5120
                db      $27
                dw      1,0,30000
                db      $27
                dw      1,700,5000
                db      $27
                dw      1,4000,3000
                db      $27
                dw      128,0,43
                db      $27
                dw      512,0,10
                db      $27
                dw      512,2,11
                db      $27
                dw      100,0,55
                db      $14
                dw      128,8,12
                db      $21
                dw      128,8,12
                db      $2F
                dw      512,SECTOR,10
                db      0
hlog:
