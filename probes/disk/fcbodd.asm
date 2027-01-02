; Copyright (c) 2027 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code; published BDOS calls on files that probes/disk/fcbodd_probe.py put on the disk; prints codes of characters.
; For each code in the table: one BDOS call with a name that has the code at one place. Prints the codes for which the call fails.
; Arguments: the place (0, 1, or 2: behind the first half of a kanji) and the call: S SFIRST, O FOPEN, C FCLOSE of an open file, Z FSIZE, D FDEL, R FREN from such a name, N FREN to such a name.
; A third letter: a key first, then only code 1.
        org     $100
        ld      sp,$C000
        ld      a,($82)
        sub     '0'
        ld      (plc),a
        ld      a,($83)
        ld      (kind),a
        ld      de,$C100
        ld      c,$1A
        call    5
        ld      a,($80)
        cp      4
        ld      c,8
        call    nc,5
        ld      hl,codes
lp:     ld      a,(hl)
        cp      $FF
        jp      z,done
        ld      (c0),a
        push    hl
        call    one
        pop     hl
        inc     hl
        ld      a,($80)
        cp      4
        jp      c,lp
done:   ld      e,'z'
        ld      c,2
        call    5
        rst     0
; one call
one:    ld      hl,tmpl
        ld      de,fcb
        ld      bc,37
        ldir
        ld      a,(kind)
        cp      'C'
        jp      z,opn
        cp      'N'
        jp      z,new
        ld      hl,fcb+1
        call    put
        ld      a,(kind)
        ld      c,$11
        cp      'S'
        jp      z,go
        ld      c,$0F
        cp      'O'
        jp      z,go
        ld      c,$23
        cp      'Z'
        jp      z,go
        ld      c,$13
        cp      'D'
        jp      z,go
        ld      hl,plain                ; R: to Rnn.CCC
        ld      de,fcb+17
        ld      bc,11
        ldir
        ld      hl,fcb+18
        call    num
        jp      ren
new:    ld      hl,plain                ; N: from Wnn.CCC to the name with the code, extension DDD
        ld      de,fcb+1
        ld      bc,11
        ldir
        ld      a,'W'
        ld      (fcb+1),a
        ld      hl,fcb+2
        call    num
        ld      hl,tmpl+1
        ld      de,fcb+17
        ld      bc,8
        ldir
        ld      hl,$4444
        ld      (fcb+25),hl
        ld      a,l
        ld      (fcb+27),a
        ld      hl,fcb+17
        call    put
opn:    ld      hl,plain                ; C: FOPEN of Wnn.CCC, then FCLOSE with the code in the name
        ld      de,fcb+1
        ld      bc,11
        ldir
        ld      a,'W'
        ld      (fcb+1),a
        ld      hl,fcb+2
        call    num
        ld      de,fcb
        ld      c,$0F
        call    5
        ld      hl,fcb+1
        call    put
        ld      c,$10
        jp      go
ren:    ld      c,$17
go:     ld      de,fcb
        call    5
        or      a
        ret     z
        ld      hl,txt
        call    num
        ld      a,(txt)
        ld      e,a
        ld      c,2
        call    5
        ld      a,(txt+1)
        ld      e,a
        ld      c,2
        call    5
        ld      e,' '
        ld      c,2
        jp      5
; the code at its place in the name at HL
put:    ld      a,(plc)
        ld      e,a
        ld      d,0
        add     hl,de
        ld      a,(c0)
        ld      (hl),a
        ld      a,(plc)
        cp      2
        ret     nz
        dec     hl
        ld      (hl),$83
        ret
; the code as two digits at HL
num:    ld      a,(c0)
        rrca
        rrca
        rrca
        rrca
        call    dig
        ld      a,(c0)
dig:    and     15
        add     a,'0'
        cp      ':'
        jp      c,d1
        add     a,7
d1:     ld      (hl),a
        inc     hl
        ret
codes:  db      1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        db      $20,$21,$22,$2A,$2B,$2C,$2E,$2F,$3A,$3B,$3D,$3F,$5B,$5D,$7F,$FF
tmpl:   db      0,"AAAAAAAABBB"
        ds      26
plain:  db      "R00     CCC"
plc:    db      0
kind:   db      0
c0:     db      0
txt:    db      0,0
fcb:    ds      40
