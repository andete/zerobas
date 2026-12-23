; C-BIOS MSX-MUSIC ROM
;
; Copyright (c) 2004 Albert Beevendorp.  All rights reserved.
; Copyright (c) 2004 BouKiCHi.  All rights reserved.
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

; The FM BIOS of MSX-MUSIC: seven calls for the FM sound chip YM2413 (OPLL), and
; a player that runs music data behind a program. The calls, the work area and
; the data are described in the MSX Datapack, volume 2, chapter 3.3. What that
; leaves open is as measured on the FS-A1GT, FS-A1WSX and FM-PAC, by the writes
; to the chip.
; The 64 voices are C-BIOS's own; they are not the ones of those machines.

                org     $4000

                db      "AB"
                dw      0               ; init
                dw      0               ; statement
                dw      0               ; device
                dw      0               ; basic text
                dw      0,0,0

                ds      8,0
        IF DEFINED MUSIC_CART
                db      "CBIOOPLL"      ; a cartridge: APRL would say built in
        ELSE
                db      "APRLOPLL"      ; built in
        ENDIF

OPLL_REG:       equ     $7C
OPLL_DATA:      equ     $7D
MUS_EXPTBL:     equ     $FCC1           ; which primary slots are expanded
MUS_SLTTBL:     equ     $FCC5           ; the secondary slot registers
MUS_SLTWRK:     equ     $FD09

; The work area the program gives (at most 160 bytes). IX points to it.
MW_PLAYING:     equ     0               ; $FF: a tune plays
MW_TIMES:       equ     1               ; how often still, 0 = for ever
MW_TUNE:        equ     2               ; the tune's address
MW_LIVE:        equ     4               ; parts that have not ended
MW_STOPPED:     equ     5               ; not 0 after MSTOP
MW_RHYTHM:      equ     6               ; not 0: six melody parts and the drums
MW_PARTS:       equ     8               ; ten parts: channel 0 to 8, the drums
MW_REGS:        equ     MW_PARTS+10*MP_SIZE ; the chip's registers as last written, to $38
MW_SIZE:        equ     MW_REGS+$39     ; 145

; A part. IY points to it.
MP_PTR:         equ     0               ; the next byte of its data; 0 = ended
MP_LEN:         equ     2               ; frames to the next note
MP_GATE:        equ     4               ; frames to the end of the sound, 0 = none
MP_Q:           equ     6               ; the part of a note that sounds, in eighths; 0 = all
MP_LEGATO:      equ     7               ; not 0: notes run into each other
MP_SIZE:        equ     8

;--------------------------------
                ds      $4110 - $
                jp      wrtopl
                ds      $4113 - $
                jp      iniopl
                ds      $4116 - $
                jp      mstart
                ds      $4119 - $
                jp      mstop
                ds      $411C - $
                jp      rddata
                ds      $411F - $
                jp      opldrv
                ds      $4122 - $
                jp      tstbgm

;--------------------------------
; $4110 WRTOPL
; Function : writes a register of the FM chip
; Input    : A - the register
;            E - the value
; Registers: none
wrtopl:
                push    af
                out     (OPLL_REG),a
        IF DEFINED MUSIC_MSXTR
                ld      a,2             ; 3.4 microseconds
                call    opll_wait
        ENDIF
                ld      a,e
                out     (OPLL_DATA),a
        IF DEFINED MUSIC_MSXTR
                ld      a,8             ; 23.5 microseconds
                call    opll_wait
        ELSE
                push    bc
                ld      b,6             ; 84 clock cycles, the return included
wrtopl_wait:
                djnz    wrtopl_wait
                pop     bc
        ENDIF
                pop     af
                ret

        IF DEFINED MUSIC_MSXTR
; Waits A ticks of 3.9 microseconds, less a part of one. The R800 is too fast to
; count instructions; port $E6 is the turbo R's own clock.
opll_wait:
                push    bc
                ld      c,a
                in      a,($E6)
                ld      b,a
opll_wait_lp:
                in      a,($E6)
                sub     b
                cp      c
                jr      c,opll_wait_lp
                pop     bc
                ret
        ENDIF

;--------------------------------
; $4113 INIOPL
; Function : takes a work area and resets the FM chip
; Input    : HL - the work area, an even address of 160 bytes
; Registers: all; interrupts are on afterwards
iniopl:
                di
                push    hl
                call    work_cell
                pop     de
                ld      (hl),e
                inc     hl
                ld      (hl),d
                push    de
                pop     ix
                ld      l,e
                ld      h,d
                inc     de
                ld      bc,MW_SIZE-1
                ld      (hl),0
                ldir
                xor     a
                call    voice_rom
                ld      a,$0E
                ld      e,0
                call    wrtopl
                inc     a
                call    wrtopl
                ld      bc,$0910        ; nine registers from $10
                ld      e,$20
                call    ini_nine
                ld      bc,$0920
                ld      e,$07
                call    ini_nine
                ld      bc,$0930
                ld      e,$B3
                call    ini_nine
                ei
                ret
ini_nine:
                ld      a,c
                call    opl_put
                inc     c
                djnz    ini_nine
                ret

;--------------------------------
; $4116 MSTART
; Function : starts a tune; OPLDRV plays it
; Input    : HL - the tune
;            A  - how often, 0 = for ever
; Registers: all; interrupts are on afterwards
mstart:
                di
                push    af
                push    hl
                call    work_area
                pop     hl
                pop     bc
                jr      z,mstart_end
                ld      (ix+MW_TIMES),b
                ld      (ix+MW_TUNE),l
                ld      (ix+MW_TUNE+1),h
                ld      (ix+MW_PLAYING),$FF
                ld      (ix+MW_STOPPED),0
                ld      a,(hl)          ; the first part's place is the header's size:
                sub     $12             ; $12 for nine parts, $0E for the drums and six
                ld      (ix+MW_RHYTHM),a
                jr      nz,mstart_go
                ld      a,$0E
                ld      e,0
                call    opl_put
mstart_go:
                call    tune_begin
mstart_end:
                ei
                ret

; The tune from its beginning. The volumes and voices stay as they are.
tune_begin:
                push    ix
                pop     hl
                ld      de,MW_PARTS
                add     hl,de
                ld      d,h
                ld      e,l
                inc     de
                ld      bc,10*MP_SIZE-1
                ld      (hl),0
                ldir
                ld      l,(ix+MW_TUNE)
                ld      h,(ix+MW_TUNE+1)
                ld      a,(ix+MW_RHYTHM)
                or      a
                ld      bc,$0908        ; nine parts, the first on channel 8
                jr      z,tune_parts
                push    hl
                ld      hl,drum_regs
tune_drums:
                ld      a,(hl)
                inc     hl
                cp      $FF
                jr      z,tune_drums_set
                ld      e,(hl)
                inc     hl
                call    opl_put
                jr      tune_drums
tune_drums_set:
                pop     hl
                ld      c,9             ; the drums' part
                call    tune_part
                ld      (ix+MW_LIVE),7
                ld      bc,$0605        ; and six, the first on channel 5
                jr      tune_parts_lp
tune_parts:
                ld      (ix+MW_LIVE),9
tune_parts_lp:
                call    tune_part
                dec     c
                djnz    tune_parts_lp
                ; and on into the key-offs

; Ends the sound of every melody channel; MSTOP leaves the sustain on.
keys_off:
                ld      bc,$0928
                ld      a,(ix+MW_RHYTHM)
                or      a
                jr      z,keys_off_lp
                ld      bc,$0625
keys_off_lp:
                ld      a,c
                call    opl_get
                and     $2F
                bit     0,(ix+MW_STOPPED)
                jr      nz,keys_off_put
                and     $0F
keys_off_put:
                ld      e,a
                ld      a,c
                call    opl_put
                dec     c
                djnz    keys_off_lp
                ret

; Part C begins at the place that (HL) gives in the tune. Out: HL past it.
tune_part:
                call    part_iy
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                push    hl
                ld      l,(ix+MW_TUNE)
                ld      h,(ix+MW_TUNE+1)
                add     hl,de
                ld      (iy+MP_PTR),l
                ld      (iy+MP_PTR+1),h
                ld      (iy+MP_LEN),1   ; due at the first call
                pop     hl
                ret

; IY = part C. Keeps the rest but A and DE.
part_iy:
                push    hl
                ld      a,c
                add     a,a
                add     a,a
                add     a,a
                add     a,MW_PARTS
                ld      e,a
                ld      d,0
                push    ix
                pop     hl
                add     hl,de
                push    hl
                pop     iy
                pop     hl
                ret

; The registers that turn channels 6 to 8 into five drums.
drum_regs:
                db      $0E,$20, $16,$20, $17,$50, $18,$C0
                db      $26,$05, $27,$05, $28,$01
                db      $36,$03, $37,$33, $38,$33, $FF

;--------------------------------
; $4119 MSTOP
; Function : ends the sound. TSTBGM still says a tune plays that had not ended
; Registers: all; interrupts are on afterwards
mstop:
                di
                call    work_area
                jr      z,mstop_end
                ld      (ix+MW_STOPPED),1
                ld      a,(ix+MW_RHYTHM)
                or      a
                ld      a,$0E
                ld      e,$20
                call    nz,opl_put
                call    keys_off
mstop_end:
                ei
                ret

;--------------------------------
; $411C RDDATA
; Function : reads one of the 64 voices
; Input    : A  - its number
;            HL - where its 8 bytes go
; Registers: F
rddata:
                push    bc
                push    de
                push    hl
                push    af
                ex      de,hl
                call    voice_addr
                ld      bc,8
                ldir
                pop     af
                pop     hl
                pop     de
                pop     bc
                ret

; HL = voice A. Changes A and BC.
voice_addr:
                and     $3F
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                ld      bc,voices
                add     hl,bc
                ret

; Voice A becomes the chip's free voice.
voice_rom:
                call    voice_addr
                ld      bc,7
                add     hl,bc
voice_rom_lp:
                ld      e,(hl)
                ld      a,c
                call    wrtopl
                dec     hl
                dec     c
                jp      p,voice_rom_lp
                ret

;--------------------------------
; $4122 TSTBGM
; Function : tells if a tune plays
; Output   : A - 0 if not
; Registers: AF
tstbgm:
                push    hl
                push    de
                push    ix
                call    work_area
                jr      z,tstbgm_end
                ld      a,(ix+MW_PLAYING)
tstbgm_end:
                pop     ix
                pop     de
                pop     hl
                or      a
                ret

;--------------------------------
; $411F OPLDRV
; Function : plays on by one frame; for H.TIMI
; Registers: none
opldrv:
                push    af
                push    bc
                push    de
                push    hl
                push    ix
                push    iy
                call    work_area
                jr      z,opldrv_end
                ld      a,(ix+MW_PLAYING)
                or      a
                jr      z,opldrv_end
                call    frame
                ld      a,(ix+MW_LIVE)
                or      a
                jr      nz,opldrv_end
                ; Every part has ended. The next round begins at once.
                ld      a,(ix+MW_TIMES)
                or      a
                jr      z,opldrv_again
                dec     (ix+MW_TIMES)
                jr      z,opldrv_over
opldrv_again:
                call    tune_begin
                call    frame
                jr      opldrv_end
opldrv_over:
                ld      (ix+MW_PLAYING),0
opldrv_end:
                pop     iy
                pop     ix
                pop     hl
                pop     de
                pop     bc
                pop     af
                ret

; One frame of every part: the drums, then the channels from the highest down.
frame:
                ld      c,8
                ld      a,(ix+MW_RHYTHM)
                or      a
                jr      z,frame_lp
                ld      c,9
                call    drums
                ld      c,5
frame_lp:
                call    channel
                dec     c
                jp      p,frame_lp
                ret

; Z if part C has ended or its next note is not due. Else HL = its data.
part_due:
                ld      a,(iy+MP_PTR+1)
                or      a
                ret     z
                ld      a,(ix+MW_STOPPED)
                dec     a
                ret     z
                ld      l,(iy+MP_LEN)
                ld      h,(iy+MP_LEN+1)
                dec     hl
                ld      (iy+MP_LEN),l
                ld      (iy+MP_LEN+1),h
                ld      a,h
                or      l
                jr      z,part_is_due
                xor     a
                ret
part_is_due:
                ld      l,(iy+MP_PTR)
                ld      h,(iy+MP_PTR+1)
                dec     a               ; NZ
                ret

; The part's data ends.
part_end:
                ld      (iy+MP_PTR+1),0
                dec     (ix+MW_LIVE)
                ret

; HL = the data at a length -> DE = the length, also in MP_LEN; MP_PTR past it.
; A byte of 255 adds the next one.
part_length:
                ld      de,0
part_length_lp:
                ld      a,(hl)
                inc     hl
                push    af
                add     a,e
                ld      e,a
                jr      nc,part_length_nc
                inc     d
part_length_nc:
                pop     af
                inc     a
                jr      z,part_length_lp
                ld      (iy+MP_LEN),e
                ld      (iy+MP_LEN+1),d
                ld      (iy+MP_PTR),l
                ld      (iy+MP_PTR+1),h
                ret

;--------------------------------
; Channel C.
channel:
                call    part_iy
                ; the end of the sound
                ld      l,(iy+MP_GATE)
                ld      h,(iy+MP_GATE+1)
                ld      a,h
                or      l
                jr      z,channel_data
                dec     hl
                ld      (iy+MP_GATE),l
                ld      (iy+MP_GATE+1),h
                ld      a,h
                or      l
                or      (iy+MP_LEGATO)
                jr      nz,channel_data
                ld      a,c
                add     a,$20
                call    opl_get
                and     $EF
                call    opl_again
channel_data:
                call    part_due
                ret     z
channel_lp:
                ld      a,(hl)
                inc     hl
                cp      $60
                jp      c,channel_note
                cp      $FF
                jr      z,part_end
                cp      $87
                jr      nc,channel_lp
                push    hl
                sub     $80
                jr      nc,channel_code
                ; $60-$6F the volume, $70-$7F the voice: a half of register $30 each
                ld      b,a             ; $E0-$EF, $F0-$FF
                ld      a,c
                add     a,$30
                call    opl_get
                bit     4,b
                jr      nz,channel_voice
                and     $F0
                ld      e,a
                ld      a,b
                and     $0F
                jr      channel_half
channel_voice:
                and     $0F
                ld      e,a
                ld      a,b
                add     a,a
                add     a,a
                add     a,a
                add     a,a
channel_half:
                or      e
                call    opl_again
channel_next:
                pop     hl
                jr      channel_lp

channel_code:
                cp      2
                jr      nc,channel_code2
                ; $80 sustain, $81 no sustain
                ld      b,a
                ld      a,c
                add     a,$20
                call    opl_get
                or      $20
                bit     0,b
                jr      z,channel_sus
                and     $DF
channel_sus:
                call    opl_again
                jr      channel_next
channel_code2:
                pop     hl
                ld      b,a
                sub     4
                jr      z,channel_leg   ; $84 legato off, A = 0
                dec     a
                jr      z,channel_leg1  ; $85 legato on
                ld      a,(hl)          ; the others have a byte behind them
                inc     hl
                dec     b
                dec     b
                jr      z,channel_rom
                dec     b
                jr      z,channel_own
                and     7               ; $86 the sounding part of a note
                ld      (iy+MP_Q),a
                jr      channel_lp
channel_leg1:
                inc     a
channel_leg:
                ld      (iy+MP_LEGATO),a
                jr      channel_lp
channel_rom:                            ; $82 a voice from ROM
                push    hl
                push    bc
                call    voice_rom
                pop     bc
                pop     hl
                jr      channel_lp
channel_own:                            ; $83 a voice at an address
                push    hl
                ld      h,(hl)
                ld      l,a
                ld      b,8
                xor     a
channel_own_lp:
                ld      e,(hl)
                call    wrtopl
                inc     hl
                inc     a
                djnz    channel_own_lp
                pop     hl
                inc     hl
                jp      channel_lp

; A = the note, 0 a rest; the length follows.
channel_note:
                ld      b,a
                call    part_length
                ld      a,b
                ld      h,a             ; no end of sound after a rest
                ld      l,a
                or      a
                jr      z,channel_gate
                ld      h,d
                ld      l,e
                ld      a,(iy+MP_Q)
                or      a
                jr      z,channel_gate
                ; HL = the length * Q / 8, at least 1
                ld      hl,0
channel_mul:
                add     hl,de
                dec     a
                jr      nz,channel_mul
                ld      a,3
channel_div:
                srl     h
                rr      l
                dec     a
                jr      nz,channel_div
                ld      a,h
                or      l
                jr      nz,channel_gate
                inc     l
channel_gate:
                ld      (iy+MP_GATE),l
                ld      (iy+MP_GATE+1),h
                ld      a,b
                or      a
                ret     z
                ; block = (note - 1) / 12, 2 bytes per pitch in the octave
                dec     a
                ld      b,-2
channel_octave:
                inc     b
                inc     b
                sub     12
                jr      nc,channel_octave
                add     a,12
                add     a,a
                ld      e,a
                ld      d,0
                ld      hl,pitches
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      a,(hl)
                or      b
                or      $10
                ld      b,a             ; key on, block, the pitch's bit 8
                ld      a,c
                add     a,$10
                call    opl_put
                ld      a,c
                add     a,$20
                call    opl_get
                and     $20
                or      b
                jr      opl_again

; Register A as last written. Out: A = its value, HL = its place, D = the register.
opl_get:
                ld      d,a
                add     a,MW_REGS
                push    ix
                pop     hl
                add     a,l
                ld      l,a
                jr      nc,opl_get_nc
                inc     h
opl_get_nc:
                ld      a,(hl)
                ret

; Writes A to the register opl_get read.
opl_again:
                ld      (hl),a
                ld      e,a
                ld      a,d
                jp      wrtopl

; Writes E to register A and remembers it.
opl_put:
                push    hl
                push    de
                push    af
                call    opl_get
                ld      (hl),e
                pop     af
                pop     de
                pop     hl
                jp      wrtopl

;--------------------------------
; The drums: a byte of $80 up sets the volume of the drums its low five bits
; name, any other one strikes them. $FF ends.
drums:
                call    part_iy
                call    part_due
                ret     z
drums_lp:
                ld      a,(hl)
                inc     hl
                cp      $FF
                jp      z,part_end
                or      a
                jp      m,drums_volume
                ld      b,a
                call    part_length
                ; The drums that strike again go off first.
                ld      a,$0E
                call    opl_get
                ld      e,a
                ld      a,b
                or      $E0
                xor     $1F
                and     e               ; not the ones that strike
                ld      e,a
                ld      a,b
                or      $1F
                and     e               ; bits 5 to 7 only as the new byte has them
                push    af
                call    opl_again
                pop     af
                or      b
                jr      opl_again
drums_volume:
                ld      b,a
                ld      a,(hl)
                inc     hl
                and     $0F
                push    hl
                ld      hl,drum_volumes
drums_volume_lp:
                rr      b
                jr      nc,drums_volume_no
                push    af
                push    hl
                ld      d,(hl)          ; the register, bit 7: its high half
                ld      l,a
                bit     7,d
                ld      h,$F0
                jr      z,drums_volume_low
                ld      h,$0F
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                ld      l,a
drums_volume_low:
                push    hl
                ld      a,d
                and     $7F
                call    opl_get
                ex      (sp),hl
                and     h
                or      l
                pop     hl
                call    opl_again
                pop     hl
                pop     af
drums_volume_no:
                inc     hl
                push    af
                ld      a,(hl)
                or      a
                jr      z,drums_volume_end
                pop     af
                jr      drums_volume_lp
drums_volume_end:
                pop     af
                pop     hl
                jr      drums_lp
drum_volumes:                           ; hi-hat, cymbal, tom, snare, bass drum
                db      $37+$80, $38, $38+$80, $37, $36, 0

;--------------------------------
; HL = the word in SLTWRK for this ROM's slot, page 1. Changes AF and DE.
work_cell:
                in      a,(PSL_STAT)
                rrca
                rrca
                and     3
                ld      e,a             ; the primary slot
                ld      d,0
                ld      hl,MUS_EXPTBL
                add     hl,de
                ld      a,(hl)
                rlca
                jr      nc,work_cell_1  ; not expanded
                ld      hl,MUS_SLTTBL
                add     hl,de
                ld      a,(hl)
                and     $0C             ; the secondary slot * 4
                or      e
                ld      e,a
work_cell_1:
                ; 32 bytes per primary slot, 8 per secondary slot, 2 per page
                ld      a,e
                and     3
                rrca
                rrca
                rrca
                ld      d,a
                ld      a,e
                and     $0C
                add     a,a
                or      d
                add     a,2
                ld      e,a
                ld      d,0
                ld      hl,MUS_SLTWRK
                add     hl,de
                ret

; IX = the work area. Z if INIOPL has not given one. Changes AF, DE and HL.
work_area:
                call    work_cell
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                push    de
                pop     ix
                ld      a,d
                or      a
                ret

;--------------------------------
; An octave's pitches, C up to B, for an octave's first note at 1, 13, 25 ...
pitches:
                dw      $0AB,$0B5,$0C0,$0CC,$0D8,$0E5
                dw      $0F2,$101,$110,$120,$131,$143

; The voices, as the chip's registers 0 to 7 have them.
voices:
                db      $11,$11,$5B,$04,$F2,$F3,$33,$35 ;  0 piano
                db      $13,$11,$5E,$05,$F3,$F3,$33,$35 ;  1 piano, brighter
                db      $61,$61,$1C,$0E,$82,$71,$25,$16 ;  2 violin
                db      $61,$61,$26,$02,$93,$82,$24,$17 ;  3 flute
                db      $22,$61,$1E,$00,$B2,$91,$15,$17 ;  4 clarinet
                db      $23,$61,$1A,$12,$B2,$91,$15,$17 ;  5 oboe
                db      $21,$61,$16,$07,$83,$91,$15,$17 ;  6 trumpet
                db      $22,$21,$20,$03,$D0,$C0,$07,$06 ;  7 pipe organ
                db      $17,$11,$18,$00,$F9,$F7,$46,$46 ;  8 xylophone
                db      $24,$22,$1E,$02,$F0,$E0,$08,$08 ;  9 organ
                db      $13,$11,$58,$05,$F5,$E4,$33,$35 ; 10 guitar
                db      $15,$11,$5A,$04,$F6,$F4,$33,$34 ; 11 dulcimer
                db      $1E,$11,$62,$01,$F6,$F3,$34,$25 ; 12 electric piano
                db      $14,$11,$14,$0D,$F4,$F4,$23,$36 ; 13 clavichord
                db      $13,$11,$10,$1C,$F3,$F4,$23,$36 ; 14 harpsichord
                db      $16,$12,$12,$1B,$F3,$F4,$23,$36 ; 15 harpsichord, thin
                db      $84,$81,$28,$00,$F5,$F3,$33,$24 ; 16 vibraphone
                db      $12,$11,$16,$0E,$F6,$F5,$34,$34 ; 17 koto
                db      $00,$00,$0E,$03,$F7,$E6,$35,$46 ; 18 big drum
                db      $60,$E0,$0A,$17,$80,$90,$04,$06 ; 19 engine
                db      $E5,$E2,$1C,$02,$60,$70,$04,$05 ; 20 saucer
                db      $07,$02,$1C,$00,$F3,$E3,$23,$33 ; 21 synth bell
                db      $09,$03,$1E,$00,$F2,$F3,$22,$32 ; 22 chime
                db      $01,$01,$12,$06,$F5,$F4,$34,$26 ; 23 synth bass
                db      $21,$61,$12,$1D,$C3,$C2,$24,$16 ; 24 synthesizer
                db      $02,$01,$10,$05,$F8,$F7,$46,$46 ; 25 synth percussion
                db      $01,$01,$0C,$17,$F9,$F8,$37,$47 ; 26 synth rhythm
                db      $01,$00,$14,$04,$F7,$F6,$36,$46 ; 27 tuned drum
                db      $15,$13,$0E,$03,$F6,$F8,$27,$47 ; 28 cowbell
                db      $0F,$0C,$00,$17,$F9,$FB,$19,$59 ; 29 closed hi-hat
                db      $0B,$01,$00,$07,$F6,$F8,$18,$48 ; 30 snare drum
                db      $00,$00,$08,$05,$F8,$F7,$27,$37 ; 31 bass drum
                db      $11,$11,$64,$03,$E2,$D3,$33,$35 ; 32 piano, soft
                db      $17,$11,$64,$03,$F5,$F3,$34,$25 ; 33 electric piano 2
                db      $17,$12,$5C,$03,$F5,$F4,$33,$34 ; 34 dulcimer 2
                db      $21,$21,$14,$06,$72,$81,$15,$17 ; 35 brass
                db      $62,$61,$2A,$01,$82,$71,$24,$17 ; 36 flute, low
                db      $15,$11,$16,$1C,$F5,$F4,$23,$36 ; 37 clavichord 2
                db      $12,$12,$12,$0E,$F4,$F4,$23,$36 ; 38 clavichord 3
                db      $14,$11,$1A,$15,$F6,$F5,$34,$34 ; 39 koto 2
                db      $21,$22,$1A,$0A,$C0,$B0,$07,$05 ; 40 pipe organ 2
                db      $11,$11,$22,$04,$F3,$E3,$24,$25 ; 41 tine piano, left
                db      $1E,$11,$28,$00,$F7,$E3,$34,$25 ; 42 tine piano, right
                db      $61,$61,$18,$15,$62,$61,$14,$05 ; 43 orchestra, left
                db      $E2,$61,$1C,$05,$62,$61,$14,$05 ; 44 orchestra, right
                db      $61,$61,$14,$1E,$91,$81,$15,$16 ; 45 synth violin
                db      $22,$21,$18,$0C,$E0,$D0,$08,$08 ; 46 synth organ
                db      $21,$61,$10,$17,$A3,$A2,$25,$17 ; 47 synth brass
                db      $21,$20,$1E,$04,$92,$81,$15,$16 ; 48 tube
                db      $13,$11,$12,$1E,$F7,$F6,$34,$45 ; 49 shamisen
                db      $A6,$E2,$20,$01,$92,$82,$23,$23 ; 50 magic
                db      $21,$21,$0C,$07,$54,$91,$34,$16 ; 51 wah
                db      $60,$E1,$1A,$05,$71,$71,$14,$14 ; 52 wandering
                db      $21,$21,$08,$1F,$E1,$E1,$15,$17 ; 53 hard guitar
                db      $23,$20,$06,$1F,$D0,$D0,$06,$07 ; 54 machine
                db      $E3,$E0,$06,$1F,$D0,$D0,$06,$07 ; 55 machine, shaking
                db      $43,$42,$14,$04,$C6,$E5,$35,$36 ; 56 comic
                db      $48,$43,$0E,$06,$A7,$D6,$26,$36 ; 57 comic effect
                db      $4C,$04,$06,$07,$F4,$F5,$25,$35 ; 58 laser
                db      $2F,$2E,$00,$1F,$F0,$F0,$08,$08 ; 59 noise
                db      $8C,$06,$1E,$01,$F4,$F4,$33,$33 ; 60 star
                db      $CE,$87,$22,$00,$F3,$F3,$32,$32 ; 61 star 2
                db      $E1,$60,$04,$1F,$90,$A0,$05,$06 ; 62 engine 2
                db      $00,$00,$3F,$00,$00,$00,$FF,$FF ; 63 silence

;--------------------------------

                include "hardware.asm"

                ds      $8000 - $,$FF

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
