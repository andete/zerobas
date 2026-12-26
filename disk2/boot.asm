; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; boot.asm -- from the kernel to MSX-DOS 2: the boot sector is called, MSXDOS2.SYS is read and started (System Specification 2.1 and 2.2; what
; it finds there: evidence/dos2k_boot_probe.out, and zerobas-dos's docs/interface/dos2.md). Part of bank 0; page 1 is this ROM all the time.

BOOTSEC equ 0C000h              ; the boot sector's place; the stack comes down over its last bytes
WARMF   equ 0F340h              ; 0: MSXDOS2.SYS starts for the first time
INITXT  equ 006Ch
; in TMP: +0 BASIC's stack pointer, 0 once MSXDOS2.SYS runs; +2 its HIMEM; +4 the slot registers; +6 is the start's

; Returns when there is nothing to start.
boot:   ld a,(DRIVES)
        or a
        ret z
        ld (TMP),sp
        ld hl,(HIMEM)
        ld (TMP + 2),hl
        in a,(PSL)
        ld (TMP + 4),a
        ld a,(SSL)
        cpl
        ld (TMP + 5),a
        ei
        ld de,BOOTSEC
        ld c,1Ah
        call SYSTEM
        ld de,0
        ld hl,0100h             ; one sector, of A:
        ld c,2Fh
        call SYSTEM
        or a
        jr nz,bo_basic
        ld a,(BOOTSEC)          ; a jump: a boot sector with a program
        cp 0EBh
        jr z,bo_1
        cp 0E9h
        jr nz,bo_basic
bo_1:   ld hl,(DOSLOW)          ; MSX-DOS has the memory up to the kernel's
        ld (HIMEM),hl
        ld sp,BOOTSEC + 1FEh
        or a
        call bootsec
        call page0
        ld de,sysname
        ld a,1                  ; for reading
        ld c,43h
        call SYSTEM
        jr nz,bo_old
        push bc
        ld de,0100h
        ld hl,3F00h             ; page 1 is not RAM here
        ld c,48h
        call SYSTEM
        pop bc
        push af
        ld c,45h
        call SYSTEM
        pop af
        jr nz,bo_old
        call stddta
        ld iy,(EXPTBL - 1)
        ld ix,INITXT
        call 001Ch              ; the screen, through the slot routines that are there now
        ld hl,0
        ld (TMP),hl
        xor a
        ld (WARMF),a
        inc a
        ld (BOOTDRV),a
        ld sp,0C1F8h
        ei
        jp 0100h

bo_old: ld sp,BOOTSEC + 200h    ; no MSXDOS2.SYS: the boot sector may start its own system
        scf
        call bootsec
; Also the entry $4022, where such a boot sector goes when it finds none.
bo_basic:
        di
        ld sp,(TMP)
        ld hl,0
        add hl,sp
        ld a,h
        or l
        jr z,bo_new
        ld a,(TMP + 5)
        ld e,a
        call page3slot
        rlca
        jr nc,bo_2
        ld a,e
        ld (SSL),a
bo_2:   ld a,(TMP + 4)
        out (PSL),a
        ld hl,(TMP + 2)
        ld (HIMEM),hl
        ei
stddta: ld hl,DTA
        call down
        ex de,hl
        ld c,1Ah
        jp SYSTEM
; From MSX-DOS there is no way to BASIC yet: BASIC's memory is gone. The machine starts again.
bo_new: ld sp,BOOTSEC + 200h
        ld iy,(EXPTBL - 1)
        ld ix,0
        jp 001Ch

bootsec:
        ld de,0F368h
        ld hl,DISKVECT
        jp BOOTSEC + 1Eh

; Our RAM in page 0, with the slot routines' and the interrupt's jumps, and zeros. Interrupts are on afterwards.
page0:  di
        call page3slot
        ld c,a
        rlca
        jr nc,p0_1
        ld a,c
        rrca
        rrca
        and 3
        ld b,a
        ld a,(SSL)
        cpl
        and 0FCh
        or b
        ld (SSL),a
p0_1:   ld a,c
        and 3
        ld b,a
        in a,(PSL)
        and 0FCh
        or b
        out (PSL),a
        ld hl,0
        ld b,l
        call clear
        ld hl,sswt
        ld de,SSW
        ld bc,sswe - sswt
        ldir
        ld hl,p0tab
p0_2:   ld e,(hl)
        inc hl
        ld a,e
        or a
        jr z,p0_3
        ld d,0
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        push hl
        ld h,b
        ld l,c
        call down
        ld a,0C3h
        ld (de),a
        inc de
        ld a,l
        ld (de),a
        inc de
        ld a,h
        ld (de),a
        pop hl
        jr p0_2
p0_3:   ei
        ret
p0tab:  db 0Ch
        dw rdslt
        db 14h
        dw wrslt
        db 1Ch
        dw cslt
        db 24h
        dw enslt
        db 30h
        dw callf
        db 38h
        dw userint
        db 0

; To $0040, for slots.asm: B = the primary register to use for a moment, H = the present one; in that slot's secondary register the bits C stay and
; D is added. Out: L = the register before, NZ. Changes AF.
sswt:   ld a,b
        out (PSL),a
        ld a,(SSL)
        cpl
        ld l,a
        and c
        or d
        ld (SSL),a
        ld a,h
        out (PSL),a
        or 0FFh
        ret
sswe:

sysname:
        db "A:\MSXDOS2.SYS",0
