; D-COPYSLOW door experiment: call $F37D with PAGE 0 = RAM (the SDSNAT1C situation), our own trap at $0030 and an
; interrupt acknowledger at $0038. Our own bytes only; results at $D3D0.. (see door_probe.py).
SAVESP  equ $D3D0
SAVA8   equ $D3D2
SAVSUB  equ $D3D3
EXPD    equ $D3D4       ; 1 = page 3's primary slot is expanded
RES_HL  equ $D3D5
RES_AF  equ $D3D7
OKFLAG  equ $D3D9       ; $5A = $F37D returned
TRAPFL  equ $D3DA       ; $30 = our $0030 trap ran
INTCNT  equ $D3DB       ; interrupts taken through our $0038
MODE    equ $D3DC       ; 0 = page 0 RAM, 1 = page 0 left as it is (the BIOS)
MON     equ $D3C0
MOFF    equ $D3C1
        org $D000
        di
        ld (SAVESP),sp
        xor a
        ld (OKFLAG),a
        ld (TRAPFL),a
        ld (INTCNT),a
        in a,($A8)
        ld (SAVA8),a
        ld b,a
        rlca
        rlca
        and 3
        ld c,a                  ; C = page 3's primary slot
        ld e,a
        ld d,0
        ld hl,$FCC1             ; EXPTBL
        add hl,de
        ld a,(hl)
        and $80
        ld (EXPD),a
        ld a,($FFFF)
        cpl
        ld (SAVSUB),a
        ld a,(MODE)
        or a
        jr nz,callit
        ld a,b
        and $FC
        or c
        out ($A8),a             ; page 0 := page 3's primary slot
        ld a,(EXPD)
        or a
        jr z,p0set
        ld a,(SAVSUB)
        ld b,a
        rlca
        rlca
        and 3
        ld c,a
        ld a,b
        and $FC
        or c
        ld ($FFFF),a            ; page 0's subslot := page 3's
p0set:  ld hl,$0030             ; our trap at $0030
        ld (hl),$C3
        inc hl
        ld (hl),low trap
        inc hl
        ld (hl),high trap
        ld hl,int_tmpl          ; our IM 1 acknowledger at $0038
        ld de,$0038
        ld bc,int_end-int_tmpl
        ldir
callit: ld a,1
        ld (MON),a
        ld c,$0C                ; BDOS 12: version number
        call $F37D
        ld (MOFF),a
        ld (RES_HL),hl
        push af
        pop hl
        ld (RES_AF),hl
        ld a,$5A
        ld (OKFLAG),a
recover:
        di
        ld a,(EXPD)
        or a
        jr z,r1
        ld a,(SAVSUB)
        ld ($FFFF),a
r1:     ld a,(SAVA8)
        out ($A8),a
        ld sp,(SAVESP)
        ei
        ret
trap:   ld a,$30
        ld (TRAPFL),a
        ld (MOFF),a
        jr recover
int_tmpl:
        push af
        in a,($99)
        ld a,(INTCNT)
        inc a
        ld (INTCNT),a
        pop af
        ei
        ret
int_end:
