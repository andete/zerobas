; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: an own routine for evidence/page0basic_probe.py; published entries, slot registers and cells only.
;
; Called by USR from BASIC: it puts the RAM of page 3's slot into page 0, calls one of the slot routines there or takes an interrupt, puts
; page 0 back and leaves whether the answer was right.
                org     $C000
                jp      go
which:          db      0                   ; 0 RDSLT, 1 WRSLT, 2 CALSLT and 3 RST $30 to a BIOS entry, 4 an interrupt
rslt:           db      0                   ; $5A right, $EE wrong
mark:           db      $77
ramsl:          db      0
savsp:          dw      0
go:             di
                ld      (savsp),sp
                ld      sp,$C800
                push    ix
                push    iy
                in      a,($A8)
                ld      (olda8),a
                ld      b,a
                rlca                        ; page 3's primary into page 0
                rlca
                and     3
                ld      c,a
                ld      hl,$FCC1
                add     a,l
                ld      l,a
                ld      d,0
                bit     7,(hl)
                jr      z,nexp
                ld      a,($FFFF)
                cpl
                ld      (oldff),a
                ld      e,a
                rlca
                rlca
                and     3
                ld      d,a                 ; page 3's subslot
                add     a,a
                add     a,a
                or      c
                or      $80
                ld      (ramsl),a
                ld      a,e
                and     $FC
                or      d
                ld      ($FFFF),a
                jr      ha
nexp:           ld      a,c
                ld      (ramsl),a
ha:             ld      a,b
                and     $FC
                or      c
                out     ($A8),a             ; page 0 = RAM
                ld      a,(which)
                ld      hl,back
                push    hl
                or      a
                jr      z,t0
                dec     a
                jr      z,t1
                dec     a
                jr      z,t3
                dec     a
                jr      z,t4
; an interrupt through $0038: two ticks of JIFFY
                ld      hl,$FC9E
                ld      b,(hl)
                ei
t6:             ld      a,(hl)
                sub     b
                cp      2
                jr      c,t6
                di
                jr      ok
t0:             ld      a,(ramsl)
                ld      hl,mark
                call    $000C
                cp      $77
                jr      z,ok
                jr      bad
t1:             ld      a,(ramsl)
                ld      hl,mark
                ld      e,$78
                call    $0014
                ld      a,(mark)
                cp      $78
                jr      z,ok
                jr      bad
t3:             ld      iy,0                ; KILBUF, slot 0
                ld      ix,$0156
                call    $001C
                jr      ok
t4:             ld      hl,$1700            ; WRTVRM and RDVRM through RST $30, slot 0
                ld      a,$5C
                rst     $30
                db      0
                dw      $004D
                xor     a
                rst     $30
                db      0
                dw      $004A
                cp      $5C
                jr      z,ok
bad:            ld      a,$EE
                ld      (rslt),a
                ret
ok:             ld      a,$5A
                ld      (rslt),a
                ret
back:           di
                ld      a,(olda8)
                out     ($A8),a
                and     $C0
                rlca
                rlca
                ld      hl,$FCC1
                add     a,l
                ld      l,a
                bit     7,(hl)
                jr      z,b1
                ld      a,(oldff)
                ld      ($FFFF),a
b1:             pop     iy
                pop     ix
                ld      sp,(savsp)
                ei
                ret
olda8:          db      0
oldff:          db      0
