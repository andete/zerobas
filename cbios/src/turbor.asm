; C-BIOS: what only the MSX turbo R has: its two CPUs and its PCM sound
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
                jp      chgcpu_out

;--------------------------------
; The start-up, once the work area is clear.
cpu_init:
                ld      a,$02           ; the Z80 runs, the turbo LED is off
                ld      (CHGCPU_LED),a
                out     (PAUSE_LED),a
                ld      a,$A0           ; soft boot; bit 5 stays 1 from here on
                out     (SYSFLAGS),a
                ld      a,(EXPTBL)
                ld      (MAINSLOT),a
                ; and on into the copy

;--------------------------------
; In DRAM mode the hardware shows the last 64 KB of RAM in the place of the main
; ROM (its last four 16 KB segments: the first two) and of slot 3-1's pages 0
; and 1 (the other two): the sub-ROM and what is behind it. So the ROMs are
; copied there, before anything can pick that mode. RAM is in slot 3-0.
; Interrupts are off.
dram_copy:
                ld      hl,dram_copy_ram
                ld      de,DRAM_COPY_AT
                ld      bc,dram_copy_end - dram_copy_ram
                ldir
                jp      DRAM_COPY_AT
DRAM_COPY_AT:   equ     $F55E           ; BUF: the rest of page 3 keeps what it holds over a reset

; Runs in RAM; only relative jumps.
dram_copy_ram:
                ld      a,(SSL_REGS)
                cpl
                push    af
                in      a,(PSL_STAT)
                push    af
                ld      a,$05           ; slot 3: 3-1 in pages 0 and 1, 3-0 behind it
                ld      (SSL_REGS),a
                ld      a,$F0           ; first slot 0 in pages 0 and 1
                out     (PSL_STAT),a
                ld      a,$FC           ; the fourth segment from the end
                ld      hl,0
dram_copy_lp:
                out     (MAP_REG3),a       ; page 2
                ld      de,$8000
                ld      bc,$4000
                ldir
                inc     a
                bit     7,h
                jr      z,dram_copy_lp
                or      a
                jr      z,dram_copy_done
                ld      l,a
                ld      a,$FF           ; then slot 3
                out     (PSL_STAT),a
                ld      a,l
                ld      hl,0
                jr      dram_copy_lp
dram_copy_done:
                inc     a               ; page 2 has segment 1 again
                out     (MAP_REG3),a
                pop     af
                out     (PSL_STAT),a
                pop     af
                ld      (SSL_REGS),a
                ret
dram_copy_end:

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
; H.RUNC, where the disk ROM starts a disk: a disk without MSX-DOS 2 starts on
; the Z80. When there is none, the start-up goes on in DRAM mode. Jumped to, not
; called: the hook finds the stack as on the other models.
cpu_h_runc:
                ld      a,$80
                call    chgcpu
                call    H_RUNC
                ld      a,$82
                call    chgcpu
                jp      cpu_h_runc_end

;--------------------------------
; The PCM's ports. PCM_DATA is the D/A converter, $80 for silence. PCM_CTRL:
; bits 1-0: sound out; bit 2: filter; bit 3: input on; bit 4: hold the input;
; reading bit 7: the input is at or above the D/A converter's level.
PCM_DATA:       equ     $A4
PCM_CTRL:       equ     $A5
PCM_PLAYS:      equ     $03
PCM_RECORDS:    equ     $0C
SYSTIMER:       equ     $E6             ; counts up every 3.911 us
PCM_PERIOD:     equ     $1049           ; one display line, 228/14 of those, times 256

; In both calls IXH is A at entry, IXL is F at entry, HL the address (with E
; the bits above it in VRAM), D:BC the length left, HL' the time of the next
; sample and DE' the time between two, both in SYSTIMER counts times 256.

;--------------------------------
; $0186 PCMPLY
; Function : Plays sound through the PCM
; Input    : A  - bits 1-0: 0: 15.75 kHz, 1: 7.875, 2: 5.25, 3: 3.9375 kHz;
;                 bit 7: the data is in VRAM
;            HL - address; in VRAM bit 0 of E is its bit 16
;            BC - length; in VRAM D is its bits 23-16
; Output   : A  - 0, carry clear: played; 2, carry set: STOP was pressed
;            HL - the address after the last byte played (with E in VRAM)
;            BC - the length left (with D in VRAM); interrupts on
; Registers: All, but DE is kept for data in RAM
; Remark   : A byte $00 and the byte n after it are n samples of silence, 256
;            for n = 0. The Z80 hands the work to the R800.
pcmply:
                push    af
                pop     ix
                ld      iy,pcmply_r800
pcm_run:
                ld      a,S1990_CPU
                out     (S1990_REG),a
                in      a,(S1990_DATA)
                and     $20
                jr      z,pcm_jump
                ld      a,1
                call    chgcpu
                call    pcm_jump
                push    af
                xor     a
                call    chgcpu
                pop     af
                ret
pcm_jump:
                jp      (iy)

pcmply_r800:
                di
                ld      iy,0            ; IYH = 0: read VRAM
                ld      a,PCM_PLAYS
                out     (PCM_CTRL),a
                ld      a,$80
                out     (PCM_DATA),a
                call    pcm_start
                ld      a,ixh
                rlca
                jr      c,pcmply_next
                push    de
                ld      d,0
                call    pcmply_next
                pop     de
                ret
pcmply_next:
                call    pcm_stopkey
                jr      z,pcm_stopped
                ld      a,b
                or      c
                or      d
                jr      z,pcmply_end
                call    pcm_fetch
                or      a
                jr      z,pcmply_silence
                call    pcm_wait
                out     (PCM_DATA),a
                jr      pcmply_next
pcmply_silence:
                ld      a,b
                or      c
                or      d
                jr      z,pcmply_end    ; no count left: nothing to play
                call    pcm_fetch
                ld      iyl,a
pcmply_silent:
                ld      a,$80
                call    pcm_wait
                out     (PCM_DATA),a
                dec     iyl
                jr      nz,pcmply_silent
                jr      pcmply_next
pcmply_end:
                call    pcm_wait        ; the last sample's own time
; The end of both calls. F is $44 or $45, with bits 5 and 3 as at entry.
pcm_done:
                ld      ixh,0
                ld      a,$44
                jr      pcm_end
pcm_stopped:
                ld      ixh,2
                ld      a,$45
pcm_end:
                ex      af,af'
                ld      a,iyh
                or      a
                ld      a,$80
                jr      nz,pcm_end_input
                out     (PCM_DATA),a
pcm_end_input:
                ld      a,PCM_PLAYS
                out     (PCM_CTRL),a
                xor     a               ; back to the first 16 KB of VRAM
                out     (VDP_ADDR),a
                ld      a,$8E
                out     (VDP_ADDR),a
                ld      a,ixl
                and     $28
                ld      ixl,a
                ex      af,af'
                or      ixl
                ld      ixl,a
                push    ix
                pop     af
                ei
                ret

; Sets the pace, the VRAM address and the key row of STOP.
; Changes: AF, BC', DE', HL'
pcm_start:
                exx
                ld      a,ixh
                and     3
                ld      b,a
                inc     b
                ld      hl,0
                ld      de,PCM_PERIOD
pcm_start_step:
                add     hl,de
                djnz    pcm_start_step
                ex      de,hl
                ld      l,0
                in      a,(SYSTIMER)
                ld      h,a
                exx
                in      a,(GIO_REGS)
                and     $F0
                or      7
                out     (GIO_REGS),a
                ld      a,ixh
                rlca
                ret     nc

; Points the VDP at E:HL, to write when IYH is not 0.
; Changes: AF
pcm_vram:
                push    bc
                ld      a,h
                rlca
                rlca
                and     3
                ld      b,a
                ld      a,e
                add     a,a
                add     a,a
                or      b
                out     (VDP_ADDR),a
                ld      a,$8E
                out     (VDP_ADDR),a
                ld      a,l
                out     (VDP_ADDR),a
                ld      a,h
                and     $3F
                ld      b,a
                ld      a,iyh
                or      a
                ld      a,b
                jr      z,pcm_vram_read
                or      $40
pcm_vram_read:
                out     (VDP_ADDR),a
                pop     bc
                ret

; Z when STOP is down, with or without CTRL.
pcm_stopkey:
                in      a,(KBD_STAT)
                and     $10
                ret

; Waits for the next sample's time.
; Changes: F, HL'
pcm_wait:
                push    af
                exx
                add     hl,de
pcm_wait_loop:
                in      a,(SYSTIMER)
                sub     h
                jp      m,pcm_wait_loop
                exx
                pop     af
                ret

; A := the byte at the address, which moves on; the length goes down.
pcm_fetch:
                ld      a,ixh
                rlca
                jr      c,pcm_fetch_vram
                ld      a,(hl)
                jr      pcm_step
pcm_fetch_vram:
                in      a,(VDP_DATA)
pcm_step:
                push    af
                inc     hl
                ld      a,ixh
                rlca
                jr      nc,pcm_step_len
                ld      a,h
                and     $3F
                or      l
                jr      nz,pcm_step_len
                or      h               ; the VDP does not carry past 16 KB in
                jr      nz,pcm_step_16k ; every screen mode
                inc     e
pcm_step_16k:
                call    pcm_vram
pcm_step_len:
                ld      a,b
                or      c
                jr      nz,pcm_step_low
                dec     d
pcm_step_low:
                dec     bc
                pop     af
                ret

;--------------------------------
; $0189 PCMREC
; Function : Records sound from the PCM's input
; Input    : A  - bits 1-0: the rate, as for PCMPLY; 0 needs DRAM mode
;                 bit 2: silence is stored as $00 and its length
;                 bits 6-3: 1-15: wait for a sample 8 times that from $80
;                 bit 7: store in VRAM
;            HL, BC, D, E - as for PCMPLY
; Output   : A  - 0, carry clear: recorded; 1, carry set: rate 0 without DRAM
;                 mode; 2, carry set: STOP was pressed
;            HL, BC, D, E - as for PCMPLY, but D is 0 for data in RAM
; Registers: All
; Remark   : A sample $00 is stored as $01: $00 starts a run of silence. A run
;            is 2 to 256 samples of $80 (stored as 0).
pcmrec:
                push    af
                pop     ix
                ld      iy,pcmrec_r800
                jp      pcm_run

pcmrec_r800:
                di
                ld      a,PCM_RECORDS
                out     (PCM_CTRL),a
                ld      a,$80
                out     (PCM_DATA),a
                out     (PCM_DATA),a
                ld      a,ixh
                and     3
                jr      nz,pcmrec_ok
                ld      a,S1990_CPU
                out     (S1990_REG),a
                in      a,(S1990_DATA)
                and     $60
                jr      z,pcmrec_ok
                ld      a,PCM_PLAYS
                out     (PCM_CTRL),a
                push    bc
                ld      bc,$0101        ; A = 1, F = $01
                push    bc
                pop     af
                pop     bc
                ei
                ret
pcmrec_ok:
                ld      iyh,$18         ; not 0: write VRAM
                ld      a,ixh
                rlca
                jr      c,pcmrec_start
                ld      d,0
pcmrec_start:
                call    pcm_start
                ld      iyl,4           ; four samples for the input to settle
pcmrec_settle:
                call    pcm_sample
                dec     iyl
                jr      nz,pcmrec_settle
                call    pcm_stopkey
                jp      z,pcm_stopped
                ld      iyh,$1C         ; and one with the filter on
                call    pcm_sample
                ld      a,ixh
                and     $78
                jr      z,pcmrec_next
                ld      iyl,a           ; the threshold
pcmrec_quiet:
                call    pcm_stopkey
                jp      z,pcm_stopped
                call    pcm_sample
                push    bc
                ld      b,a
                sub     $80
                jr      nc,pcmrec_level
                neg
pcmrec_level:
                cp      iyl
                ld      a,b
                pop     bc
                jr      c,pcmrec_quiet
                jr      pcmrec_have
pcmrec_next:
                ld      a,b
                or      c
                or      d
                jp      z,pcm_done
                call    pcm_stopkey
                jp      z,pcm_stopped
                call    pcm_sample
pcmrec_have:
                cp      $80
                jr      nz,pcmrec_put
                ld      a,ixh
                and     4
                ld      a,$80
                jr      z,pcmrec_put
                ld      a,b             ; a run needs room for two bytes
                or      d
                jr      nz,pcmrec_run
                ld      a,c
                dec     a
                ld      a,$80
                jr      z,pcmrec_put
pcmrec_run:
                ld      iyl,1           ; the length of the run
pcmrec_silent:
                call    pcm_stopkey
                jr      z,pcmrec_run_stop
                call    pcm_sample
                cp      $80
                jr      nz,pcmrec_run_end
                inc     iyl
                jr      nz,pcmrec_silent
                call    pcmrec_put_run  ; 256
                jr      pcmrec_next
pcmrec_run_end:
                push    af
                call    pcmrec_put_run
                pop     af
                ld      iyl,a
                ld      a,b
                or      c
                or      d
                jp      z,pcm_done
                ld      a,iyl
pcmrec_put:
                call    pcm_store
                jr      pcmrec_next
pcmrec_run_stop:
                call    pcmrec_put_run
                jp      pcm_stopped

pcmrec_put_run:
                ld      a,iyl
                dec     a
                ld      a,$80
                jr      z,pcm_store     ; one sample is stored as it is
                xor     a
                call    pcm_store
                ld      a,iyl
; Stores A at the address, which moves on; the length goes down.
pcm_store:
                push    af
                ld      a,ixh
                rlca
                jr      c,pcm_store_vram
                pop     af
                ld      (hl),a
                jp      pcm_step
pcm_store_vram:
                pop     af
                out     (VDP_DATA),a
                jp      pcm_step

; Waits for its time, then measures the input by trying the bits from high to
; low; the D/A converter holds $80 before and after.
; Input  : IYH - PCM_CTRL while it holds the input
; Output : A - the sample, 1-255
; Changes: F, BC', HL'
pcm_sample:
                call    pcm_wait
                exx
                ld      a,iyh
                out     (PCM_CTRL),a
                ld      bc,$0080        ; B = the bits kept, C = the one tried
pcm_sample_bit:
                in      a,(PCM_CTRL)
                rlca
                jr      nc,pcm_sample_drop
                ld      a,b
                or      c
                ld      b,a
pcm_sample_drop:
                srl     c
                jr      z,pcm_sample_end
                ld      a,b
                or      c
                out     (PCM_DATA),a
                jr      pcm_sample_bit
pcm_sample_end:
                ld      a,$80
                out     (PCM_DATA),a
                ld      a,iyh
                and     $EF
                out     (PCM_CTRL),a
                ld      a,b
                exx
                or      a
                ret     nz
                inc     a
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

; The built-in MSX-MIDI's part of the interrupt handler, before H_KEYI. A waiting
; byte or the timer's flag calls its hook on any interrupt, whether or not its
; own interrupt is switched on. The hooks' handlers take the cause away: they
; read the byte, or write to port $EA. As the FS-A1GT does it: A is the status
; bit, and the hooks run at the stack depth of H_KEYI.
MIDI_STAT:      equ     $E9             ; bit 1: a byte is waiting; bit 7: the timer
H_MDIN:         equ     H_OKNO          ; the turbo R's use of two of BASIC's hooks
H_MDTM:         equ     H_FRQI
midi_int:
                in      a,(MIDI_STAT)
                and     $02
                call    nz,H_MDIN
                in      a,(MIDI_STAT)
                and     $80
                call    nz,H_MDTM
                call    H_KEYI
                jp      keyint_vdp

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
