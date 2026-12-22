; C-BIOS: the two CPUs of the MSX turbo R
;
; Copyright (c) 2026 Joost Yervante Damad.  All rights reserved.
;
; Redistribution and use in source and binary forms, with or without
; modification, are permitted provided that the following conditions
; are met:
; 1. Redistributions of source code must retain the above copyright
;    notice, this list of conditions and the following disclaimer.
; 2. Redistributions in binary form must reproduce the above copyright
;    notice, this list of conditions and the following disclaimer in the
;    documentation and/or other materials provided with the distribution.
;
; THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
; IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES
; OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
; IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT,
; INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
; NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
; DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
; THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
; (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
; THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
;

; The S1990 chip runs one CPU at a time; its register 6 picks which. The other
; one stands still and goes on after its own last instruction when it is picked
; again; the first time after power-on that is address $0000. The two share no
; registers, so CHGCPU leaves them on the stack and the stack pointer in CHGCPU_SP.
S1990_REG:      equ     $E4             ; register number
S1990_DATA:     equ     $E5
S1990_CPU:      equ     6               ; the register that picks the CPU
CPU_Z80:        equ     $60
CPU_R800:       equ     $40             ; R800, ROM mode
CPU_DRAM:       equ     $00             ; R800, DRAM mode
PAUSE_LED:      equ     $A7             ; bit 7: the turbo LED
CHGCPU_LED:     equ     $FCB1           ; the last byte written to it;
                                        ; bit 1: the Z80 runs
CHGCPU_SP:      equ     $FFFD           ; the stack pointer while CPUs change

BOOT_SP:        equ     $F0A0           ; the start-up's stack
BOOT_FRAME:     equ     BOOT_SP - 24    ; chgcpu_resume's 11 words and a return

;--------------------------------
; The start of the start-up, on either CPU and without RAM: at power-on nothing
; is mapped yet. It ends on the Z80, with the R800 standing at chgcpu_resume.
; At power-on the R800 starts at $0000 and comes through cpu_start_r800 by
; itself. After a jump to $0000 it stands at chgcpu_resume already and gets
; there through the frame; RAM is in page 3 then.
cpu_start:
                ld      hl,0            ; I = 0, carry clear: interrupts stay off
                ld      (BOOT_FRAME),hl
                ld      hl,BOOT_FRAME
                ld      (CHGCPU_SP),hl
                ld      a,S1990_CPU
                out     (S1990_REG),a
                in      a,(S1990_DATA)
                and     $20
                jr      z,cpu_start_r800
                ld      hl,cpu_start_r800
                ld      (BOOT_SP - 2),hl
                ld      a,CPU_R800
                out     (S1990_DATA),a
                jp      chkram_z80      ; the Z80 goes on here
cpu_start_r800:
                ld      hl,BOOT_FRAME   ; the resume moved it
                ld      (CHGCPU_SP),hl
                ld      hl,chkram_z80
                ld      (BOOT_SP - 2),hl
                ld      a,CPU_Z80
                jr      chgcpu_out

;--------------------------------
; The start-up, once the work area is clear.
cpu_init:
                ld      a,$02           ; the Z80 runs, the turbo LED is off
                ld      (CHGCPU_LED),a
                out     (PAUSE_LED),a
                ld      a,$A0           ; soft boot; bit 5 stays 1 from here on
                out     (SYSFLAGS),a
                ret

;--------------------------------
; $0180 CHGCPU
; Function : Changes the CPU
; Input    : A  - 0: Z80, 1: R800 in ROM mode, 2: R800 in DRAM mode;
;                 bit 7: the turbo LED follows (on for the R800)
; Output   : None; interrupts on. Another A changes nothing.
; Registers: None
; Remark   : Port $A7 cannot be read back: CHGCPU_LED keeps what it holds.
chgcpu:
                push    af
                and     $7F
                cp      3
                jr      c,chgcpu_ok
                pop     af
                ret
chgcpu_ok:
                di
                push    bc
                push    de
                push    hl
                push    ix
                push    iy
                ex      af,af'
                push    af
                ex      af,af'
                exx
                push    bc
                push    de
                push    hl
                exx
                ld      a,i
                scf                     ; interrupts on at the end
                push    af
                ld      (CHGCPU_SP),sp
                ld      hl,21
                add     hl,sp
                ld      c,(hl)          ; A at entry
                ld      hl,CHGCPU_LED
                ld      a,c
                and     3
                ld      b,a
                ld      a,(hl)
                jr      nz,chgcpu_r800
                or      $02
                bit     7,c
                jr      z,chgcpu_led
                and     $7F
                jr      chgcpu_led
chgcpu_r800:
                and     $FD
                bit     7,c
                jr      z,chgcpu_led
                or      $80
chgcpu_led:
                ld      (hl),a
                out     (PAUSE_LED),a
                ld      a,S1990_CPU
                out     (S1990_REG),a
                ld      a,CPU_Z80
                dec     b
                jp      m,chgcpu_out    ; 0
                ld      a,CPU_R800
                jr      z,chgcpu_out    ; 1
                xor     a               ; 2: CPU_DRAM
chgcpu_out:
                out     (S1990_DATA),a
; The other CPU goes on here, or this one when it was picked already.
chgcpu_resume:
                ld      sp,(CHGCPU_SP)
                in      a,(S1990_DATA)
                and     $20
                jr      z,chgcpu_regs   ; the R800 runs
                ld      a,CPU_Z80       ; the Z80 confirms itself
                out     (S1990_DATA),a
chgcpu_regs:
                im      1
                pop     af
                ld      i,a
                jr      nc,chgcpu_pop
                ei
chgcpu_pop:
                exx
                pop     hl
                pop     de
                pop     bc
                exx
                ex      af,af'
                pop     af
                ex      af,af'
                pop     iy
                pop     ix
                pop     hl
                pop     de
                pop     bc
                pop     af
                ret

;--------------------------------
; $0183 GETCPU
; Function : Tells which CPU runs
; Input    : None
; Output   : A  - 0: Z80, 1: R800 in ROM mode, 2: R800 in DRAM mode
; Registers: AF
; Remark   : F is $81 on the Z80, $01 in ROM mode and $00 in DRAM mode; on the
;            R800 its bits 5 and 3 are those of F at entry.
getcpu:
                push    bc
                push    af
                pop     bc              ; C = F at entry
                ld      a,S1990_CPU
                out     (S1990_REG),a
                in      a,(S1990_DATA)
                and     $60
                rlca
                rlca                    ; $81, $01 or $00
                ld      b,a
                add     a,a
                jr      nc,getcpu_r800
                ld      c,b
                ld      b,0
                jr      getcpu_end
getcpu_r800:
                ld      a,c
                and     $28
                or      b
                ld      c,a
                ld      a,2
                sub     b
                ld      b,a
getcpu_end:
                push    bc
                pop     af
                pop     bc
                ret

;--------------------------------
; The calls for hardware a turbo R does not have.
; $00DE GTPDL: A = $00, the other registers kept.
gtpdl:
                xor     a
                ret

; $00F3 STMOTR: nothing changes.
; $00E1 TAPION, $00E4 TAPIN, $00E7 TAPIOF, $00EA TAPOON, $00ED TAPOUT and
; $00F0 TAPOOF: the carry set for an error, the other registers kept.
tapion:
tapin:
tapiof:
tapoon:
tapout:
tapoof:
                scf
stmotr:
                ret

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
