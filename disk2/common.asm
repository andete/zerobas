; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; common.asm -- the first bytes of bank 0 and of bank 2, the same in both: the cartridge header, the published entries and the entries of
; BASIC's hooks. So it does not matter which of the two is in page 1 when somebody calls one. An error that BASIC raises leaves bank 2 there.
; Behind it each bank has, at the same address `tail`, its own number and its own table of jumps.

        org 4000h
        db "AB"
        dw e_init,hkent + 3 * H_STMT,0,0
        ds 4010h - $
        jp e_service            ; where a disk ROM has its driver: the kernel calls both in the same way
e_init: call to0
        jp t_init
        ds 4022h - $
        jp e_basic
; H.RUNC, the first time
e_start:
        call to0
        jp t_start
e_basic:
        call to0
        jp t_basic
; CALL SYSTEM, from bank 2
e_boot: call to0
        jp t_boot
        ds 4038h - $
        dw vertext              ; COMMAND2.COM's VER takes the text from here, with RDSLT from the slot in $F348
vertext: db "MSX-DOS kernel version 2.20",0
; Bank 0 in page 1. Keeps all registers.
to0:    push af
        xor a
        ld (BANKSEL),a
        pop af
        ret
; What the kernel wants from bank 0; the bank that was there comes back. AF is as the service leaves it.
e_service:
        ex af,af'
        ld a,(tail)
        push af
        xor a
        ld (BANKSEL),a
        ex af,af'
        call t_service
        ex af,af'
        pop af
        ld (BANKSEL),a
        ex af,af'
        ret
        ds 4094h - $
        db 0                    ; openMSX takes this byte for the choice of the switch's address: 0 is $7FF0

; One entry per hook: to the jump with the same number in bank 2. All registers but IX get there as they came, and the stack too.
hookin: ex (sp),ix              ; IX = behind the entry's CALL
        push af
        push de
        ld de,hktab - hkent - 3
        add ix,de
        ld a,2
        ld (BANKSEL),a
        pop de
        pop af
        inc sp
        inc sp
        jp (ix)
hkent:  rept HOOKN + 3
        call hookin
        endm
H_STMT  equ HOOKN               ; the entry of CALL statements
H_DBASIC equ HOOKN + 1          ; of Disk BASIC's start
H_BIN   equ HOOKN + 2           ; and of what follows the name in BSAVE and BLOAD
tail:
t_bank  equ tail                ; the bank's number
hktab   equ tail + 1            ; in bank 2: HOOKN + 3 jumps
t_init  equ tail + 1            ; in bank 0: these jumps
t_start equ tail + 4
t_basic equ tail + 7
t_boot  equ tail + 10
t_service equ tail + 13
