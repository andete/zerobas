; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/mclread_probe.out (how the references read 370 strings) and
; evidence/vcbstate_probe.out (what they leave in the published cells, also while PLAY waits). No disassembly.
;
; mcl.asm -- DRAW and PLAY, in our overflow ROM's page 1: one reader for the strings of both, and their commands.
;
; Entered from main's ex_draw and ex_play: C = the statement's token, HL = the text, in and out. Main's routines are called through p1cb; a raise there never comes back, from any depth.
;
; The published cells: MCLTAB, the commands of the statement that runs; MCLFLG, 0 for DRAW and $FF for PLAY; MCLLEN and MCLPTR, what is
; left of the string. X keeps the string it leaves on the stack: MCLPTR, then MCLLEN with a 1 below it; a word 0 ends them.

; C = the statement's token.
mcl_tenant:
                ld      a,c
                cp      DRAW_TOKEN
                jp      z,dr_draw
                jp      pl_play

MCL_LFTQ        equ     $00F6
MCL_PUTQ        equ     $00F9
MCL_STRTMS      equ     $0099
MCL_BREAKX      equ     $00B7
MCL_SETATR      equ     $011A
MCL_GETVC2      equ     $0153
MCL_NAME_MAX    equ     40                  ; a variable behind = or X, with the ; behind it
PL_ROOM         equ     8                   ; free bytes in its queue that a voice wants before each command

; A command table: the letter, the value without a number (0: the command reads what follows itself), the routine. 0 ends it.
; A routine gets the letter in C and the number in DE; C-flag: there was none, DE is the table's value.
dr_table:
                db      'U',1
                dw      dr_u
                db      'D',1
                dw      dr_d
                db      'L',1
                dw      dr_l
                db      'R',1
                dw      dr_r
                db      'E',1
                dw      dr_e
                db      'F',1
                dw      dr_f
                db      'G',1
                dw      dr_g
                db      'H',1
                dw      dr_h
                db      'M',0
                dw      dr_m
                db      'B',0
                dw      dr_b
                db      'N',0
                dw      dr_n
                db      'A',255
                dw      dr_a
                db      'C',255
                dw      dr_c
                db      'S',255
                dw      dr_s
                db      'X',0
                dw      mcl_x
                db      0,0                 ; any other character
                dw      err_illegal
pl_table:
                db      'R',4
                dw      pl_rest
                db      'N',255
                dw      pl_n
                db      'O',4
                dw      pl_o
                db      'L',4
                dw      pl_l
                db      'T',120
                dw      pl_t
                db      'V',8
                dw      pl_v
                db      'S',1
                dw      pl_s
                db      'M',255
                dw      pl_m
                db      'X',0
                dw      mcl_x
                db      0,0                 ; any other character: a note, or an error
                dw      pl_note

; ===========================================================================
; The reader
; ===========================================================================
; mcl_next runs the commands of the string in MCLLEN / MCLPTR. It returns to what is below the word 0 on the stack.
; z80flow: stack-effect var
mcl_next:
                ld      a,(MCLFLG)
                or      a
                jr      z,mcl_fetch
                call    pl_room
                jp      c,pl_wait
mcl_fetch:
                call    mcl_getc
                jr      z,mcl_pop
                ld      c,a
                ld      hl,(MCLTAB)
mcl_find:
                ld      a,(hl)
                inc     hl
                or      a
                jr      z,mcl_found
                cp      c
                jr      z,mcl_found
                inc     hl
                inc     hl
                inc     hl
                jr      mcl_find
mcl_found:
                ld      a,(hl)
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      hl,mcl_next
                push    hl
                push    de                  ; the `ret`s below go to the command
                or      a
                ret     z
                ld      e,a
                ld      d,0
                call    mcl_getc
                scf
                ret     z
                cp      'A'
                jr      c,mcl_given
                cp      'Z'+1
                jr      nc,mcl_given
                call    mcl_unget
                scf
                ret
mcl_given:
                call    mcl_val
                or      a
                ret

; The end of a string: back to the one that X left.
mcl_pop:
                pop     bc
                ld      a,c
                or      a
                ret     z
                pop     hl
                ld      (MCLPTR),hl
                ld      a,b
                ld      (MCLLEN),a
                jr      mcl_next

; X<string variable>;
mcl_x:
                call    mcl_name
                pop     de                  ; mcl_next
                ld      de,(MCLPTR)
                push    de
                ld      a,(MCLLEN)
                ld      b,a
                ld      c,1
                push    bc
                push    ix
                ld      ix,p0_stk_room      ; Out of memory, if X goes too deep
                call    p1cb
                call    mcl_string
                pop     ix
                jr      mcl_next

; MCLLEN / MCLPTR := the string that the text HL gives. HL = behind it. Clobbers the rest.
mcl_string:
                ld      ix,p0_str_eval_desc
                call    p1cb
                ld      (MCLLEN),a
                ld      (MCLPTR),de
                ret

; The number that starts with A: signs, then digits or = and a variable, with a ; that belongs to it. DE = the number.
mcl_val:
                cp      '='
                jr      z,mcl_var
                cp      '-'
                jr      z,mcl_minus
                cp      '+'
                jr      nz,mcl_digits
                call    mcl_need
                jr      mcl_val
mcl_minus:
                call    mcl_need
                call    mcl_val
                jp      neg_de
; Digits only. Keeps BC.
mcl_digits:
                ld      de,0
mcl_digit:
                cp      ';'
                ret     z
                sub     '0'
                jp      c,mcl_unget
                cp      10
                jr      nc,mcl_unget
                call    de_x10
                jp      c,err_illegal        ; 65535 at most
                call    mcl_getc
                jr      nz,mcl_digit
                ret

mcl_var:
                call    mcl_name
                push    ix
                ld      ix,p0_gfx_eval_int16
                call    p1cb
                pop     ix
                ret

; A variable's name up to the ;, for main's evaluator. HL = the text.
mcl_name:
                ld      hl,GFX_DEXP
                ld      b,MCL_NAME_MAX
                call    mcl_need
                cp      'A'
                jr      c,mcl_bad
mcl_nm_char:
                ld      (hl),a
                cp      ';'
                jr      z,mcl_nm_end
                inc     hl
                call    mcl_need
                djnz    mcl_nm_char
mcl_bad:
                jp      err_illegal
mcl_nm_end:
                inc     hl
                ld      (hl),0
                ld      hl,GFX_DEXP
                ret

; A = the next character, in upper case, blanks skipped. Z: the string is at its end. mcl_need: that is an error.
; They keep the other registers.
mcl_need:
                call    mcl_getc
                ret     nz
                jr      mcl_bad
mcl_getc:
                push    hl
mcl_gc_next:
                ld      hl,MCLLEN
                ld      a,(hl)
                or      a
                jr      z,mcl_gc_end
                dec     (hl)
                ld      hl,(MCLPTR)
                ld      a,(hl)
                inc     hl
                ld      (MCLPTR),hl
                cp      ' '
                jr      z,mcl_gc_next
                cp      'a'
                jr      c,mcl_gc_end        ; NZ
                cp      'z'+1
                jr      nc,mcl_gc_high
                sub     'a'-'A'
mcl_gc_high:
                or      a
mcl_gc_end:
                pop     hl
                ret
mcl_unget:
                push    hl
                ld      hl,MCLLEN
                inc     (hl)
                ld      hl,(MCLPTR)
                dec     hl
                ld      (MCLPTR),hl
                pop     hl
                ret

; A = the number DE, if it is B to C; else Illegal function call.
mcl_range:
                ld      a,d
                or      a
                jr      nz,mcl_bad
                ld      a,c
                cp      e
                jr      c,mcl_bad
                ld      a,e
                cp      b
                ret     nc
                jr      mcl_bad

; ===========================================================================
; DRAW <string>. The published cells: GRPACX, GRPACY, the last point; DRWFLG, bit 7 after B and bit 6 after N; DRWSCL, S's number;
; DRWANG, A's. DRAW plots in ATRBYT, the colour of the last drawing statement.
; ===========================================================================
dr_draw:
                ei
                ld      ix,p0_gfx_mode_gate
                call    p1cb
                call    mcl_string
                push    hl
                ld      hl,dr_table
                ld      (MCLTAB),hl
                xor     a
                ld      (MCLFLG),a
                ld      (DRWFLG),a
                ld      hl,ls_pop_exec
                push    hl
                ld      hl,0
                push    hl
                jp      mcl_next

dr_b:
                ld      a,$80
                jr      dr_flag
dr_n:
                ld      a,$40
dr_flag:
                ld      hl,DRWFLG
                or      (hl)
                ld      (hl),a
                ret
dr_a:
                ld      bc,$0003
                call    mcl_range
                ld      (DRWANG),a
                ret
dr_s:
                jp      c,mcl_bad
                ld      bc,$00FF
                call    mcl_range
                ld      (DRWSCL),a
                ret
dr_c:
                jp      c,mcl_bad
                ld      bc,$00FF
                call    mcl_range
                call    MCL_SETATR
                ret     nc
                jp      mcl_bad

; The eight directions: up and up-left, and so many quarter turns, which come on top of A's. A quarter is (x,y) -> (y,-x).
; Each `db $21` makes the next `ld a` the operand of a `ld hl`.
dr_r:
                ld      a,3
                db      $21
dr_d:
                ld      a,2
                db      $21
dr_l:
                ld      a,1
                db      $21
dr_u:
                ld      a,0
                call    dr_minus
                ld      hl,0
                jr      dr_dir
dr_e:
                ld      a,3
                db      $21
dr_f:
                ld      a,2
                db      $21
dr_g:
                ld      a,1
                db      $21
dr_h:
                ld      a,0
                call    dr_minus
                ld      h,d
                ld      l,e
                jr      dr_dir
; DE := -DE, scaled. A is kept.
dr_minus:
                push    af
                call    dr_scale
                call    neg_de
                pop     af
                ret
; A step from the last point: HL in x, DE in y, turned by A's angle; at dr_dir A = turns of its own.
dr_step:
                xor     a
dr_dir:
                ld      b,a
                ld      a,(DRWANG)
                add     a,b
dr_turn:
                sub     1
                jr      c,dr_turned
                ex      de,hl
                push    af
                call    neg_de
                pop     af
                jr      dr_turn
dr_turned:
                ld      bc,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl
; To the point (BC,DE): a line, but not after B; it becomes the last point, but not after N.
dr_to:
                ld      hl,DRWFLG
                ld      a,(hl)
                ld      (hl),0
                add     a,a
                push    af
                push    bc
                push    de
                ld      ix,p0_gr_c_line
                call    nc,p1cb
                pop     de
                pop     bc
                pop     af
                ret     m
                ld      (GRPACX),bc
                ld      (GRPACY),de
                ret

; M x,y to a point; M with a sign in front of x: a step.
dr_m:
                call    mcl_need
                cp      '+'
                jr      z,dr_m_x
                cp      '-'
dr_m_x:
                push    af
                call    mcl_val
                push    de
                call    mcl_need
                cp      ','
                jp      nz,mcl_bad
                call    mcl_need
                call    mcl_val
                pop     bc
                pop     af
                jr      nz,dr_to
                push    bc
                call    dr_scale
                pop     hl
                push    de
                ex      de,hl
                call    dr_scale
                pop     hl
                ex      de,hl
                jr      dr_step

; DE := DE * S / 4, cut off towards 0; as it is as long as S is 0. The product is a word: $8000 counts as positive.
; Evidence: docs/spec-basic-lineerr.md, section 12.
dr_scale:
                ld      a,(DRWSCL)
                or      a
                ret     z
                ld      hl,0
                ld      b,a
dr_sc_add:
                add     hl,de
                djnz    dr_sc_add
                ex      de,hl
                bit     7,d
                jr      z,dr_sc_quarter
                call    neg_de
                bit     7,d
                jr      nz,dr_sc_quarter
                call    dr_sc_quarter
                jp      neg_de
dr_sc_quarter:
                srl     d
                rr      e
                srl     d
                rr      e
                ret

; ===========================================================================
; PLAY <string>[,<string>[,<string>]].
;
; A voice block (37 bytes, IX, the number in VOICEN and QUEUEN): 2 the rest of the string, its length and address, 0 when the voice is
; at its end; 7 the length of the last packet and 8 the packet; 15 octave, 16 length, 17 tempo; 18 the volume, or bit 4 and the shape,
; and bit 6 after a new M; 19 M.
; The voices take turns: one goes on until its queue has less than PL_ROOM bytes free, then the next one. As on the references, a voice
; that waits inside X's string does not return to the string around it. PRSCNT: how many voices are at their end, one without a string
; at once, and bit 7 after the first round, which starts the music.
; ===========================================================================
PLV_LEN         equ     2
PLV_PACKET      equ     8
PLV_OCT         equ     15
PLV_NOTEL       equ     16
PLV_TEMPO       equ     17
PLV_VOL         equ     18
PLV_ENV         equ     19
PL_X_KEPT        equ     2                   ; so many X may a voice be in when it has to wait

pl_play:
                ei
                push    hl
                ld      a,3
pl_clear:
                dec     a
                ld      (VOICEN),a
                push    af
                ld      l,PLV_LEN
                call    MCL_GETVC2
                ld      (hl),0
                pop     af
                jr      nz,pl_clear
                pop     hl
pl_arg:
                ld      ix,p0_req_operand
                call    p1cb
                cp      ','
                jp      z,err_syntax
                call    mcl_string
                push    hl
                call    pl_keep
                pop     hl
                call    scr_skip_comma
                jr      nz,pl_go
                inc     hl
                ld      a,(VOICEN)
                inc     a
                ld      (VOICEN),a
                cp      3
                jr      nz,pl_arg
                jp      err_syntax
pl_go:
                ld      ix,p0_stmt_must_end
                call    p1cb
                push    hl
                ld      (SAVSP),sp
                ld      hl,pl_table
                ld      (MCLTAB),hl
                xor     a
                ld      (PRSCNT),a
                dec     a
                ld      (MCLFLG),a
                ld      a,(VOICEN)          ; the voices without a string are at their end, before the first note
pl_absent:
                inc     a
                cp      3
                jr      z,pl_round
                push    af
                call    pl_mark
                pop     af
                jr      pl_absent
pl_round:
                xor     a
pl_voice:
                ld      (VOICEN),a
                ld      (QUEUEN),a
                call    pl_room
                jr      c,pl_next
                ld      l,PLV_LEN
                call    MCL_GETVC2
                ld      a,(hl)
                or      a
                jr      z,pl_next
                ld      de,MCLLEN
                ld      bc,3
                ldir
                ld      l,b
                call    MCL_GETVC2
                push    hl
                pop     ix
                ld      hl,pl_end
                push    hl
                ld      hl,0
                push    hl
                jp      mcl_fetch

; No room after a command. At the end of its string the voice is done, as the end marker needs no more than a byte; else it waits.
pl_wait:
                call    mcl_getc
                push    af
                call    nz,mcl_unget
                pop     af
                call    z,pl_done_mark
                ld      hl,4*PL_X_KEPT + 4
                add     hl,sp
                ld      de,(SAVSP)
                or      a
                sbc     hl,de
                jp      c,err_illegal
                ; z80flow: ld-sp 0
                ld      sp,(SAVSP)
                jr      pl_leave

; The voice's string is at its end.
pl_end:
                call    pl_done_mark
pl_leave:
                call    pl_save
pl_next:
                ld      a,(VOICEN)
                inc     a
                cp      3
                jr      nz,pl_voice
                ld      hl,PRSCNT
                bit     7,(hl)
                set     7,(hl)
                jr      nz,pl_started
                ld      hl,PLYCNT
                inc     (hl)
                call    MCL_STRTMS
pl_started:
                ld      a,(PRSCNT)
                cp      $83
                jr      z,pl_done
                call    MCL_BREAKX
                ei
                jp      nc,pl_round
pl_done:
                jp      ls_pop_exec
pl_one_blank:       db      ' '

; C: the voice's queue has less than PL_ROOM bytes free. Clobbers all.
pl_room:
                ld      a,(QUEUEN)
                call    MCL_LFTQ
                cp      PL_ROOM
                ret

; The end marker, for the voice's queue or for queue A.
pl_done_mark:
                ld      a,(QUEUEN)
pl_mark:
                ld      e,$FF
                call    MCL_PUTQ
                ld      hl,PRSCNT
                inc     (hl)
                ret

; The voice's block := MCLLEN / MCLPTR, for a voice that is not at its end: an empty string becomes a blank. Clobbers AF, BC, DE, HL.
pl_keep:
                ld      hl,MCLLEN
                ld      a,(hl)
                or      a
                jr      nz,pl_save
                inc     (hl)
                ld      hl,pl_one_blank
                ld      (MCLPTR),hl
pl_save:
                ld      l,PLV_LEN
                call    MCL_GETVC2
                ld      de,MCLLEN
                ex      de,hl
                ld      bc,3
                ldir
                ret

pl_o:
                ld      bc,$0108
                call    mcl_range
                ld      (ix+PLV_OCT),a
                ret
pl_l:
                ld      bc,$0140
                call    mcl_range
                ld      (ix+PLV_NOTEL),a
                ret
pl_t:
                ld      bc,$20FF
                call    mcl_range
                ld      (ix+PLV_TEMPO),a
                ret
pl_s:
                ld      bc,$000F
                call    mcl_range
                or      $10
                jr      pl_vol
pl_v:
                ld      bc,$000F
                call    mcl_range
pl_vol:
                ld      c,a
                ld      a,(ix+PLV_VOL)
                and     $40
                or      c
                ld      (ix+PLV_VOL),a
                ret
pl_m:
                ld      a,d
                or      e
                jr      z,pl_bad
                ld      l,(ix+PLV_ENV)
                ld      h,(ix+PLV_ENV+1)
                sbc     hl,de               ; (no carry)
                ret     z                   ; the same: the next note does not carry it
                ld      (ix+PLV_ENV),e
                ld      (ix+PLV_ENV+1),d
                set     6,(ix+PLV_VOL)
                ret
pl_bad:
                jp      err_illegal

; A to G [#|+|-] [length] [.]. A sharp or flat stays in the octave. The length: digits only, 0 for L's.
pl_note:
                ld      a,c
                sub     'A'
                cp      7
                jr      nc,pl_bad
                ld      c,a
                ld      b,0
                ld      hl,pl_semis
                add     hl,bc
                ld      b,(hl)
                call    mcl_getc
                jr      z,pl_n_plain
                cp      '#'
                jr      z,pl_n_sharp
                cp      '+'
                jr      z,pl_n_sharp
                cp      '-'
                jr      nz,pl_n_length
                dec     b
                dec     b
pl_n_sharp:
                inc     b
                call    mcl_getc
                jr      nz,pl_n_length
pl_n_plain:
                ld      a,';'               ; no length: 0
pl_n_length:
                call    mcl_digits
                ld      a,(ix+PLV_OCT)
                dec     a
; The note B, 1 to 12, with 0 and 13 the same as 12 and 1, A octaves up, with the length DE.
pl_tone:
                push    de
                ld      e,b
                ld      d,0
                ld      hl,pl_tones
                add     hl,de
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                or      a
                jr      z,pl_t_found
pl_t_octave:
                srl     d
                rr      e
                dec     a
                jr      nz,pl_t_octave
pl_t_found:
                ld      hl,0
                adc     hl,de               ; rounded
                pop     de
                push    hl
                call    pl_ticks
                pop     de
                ld      a,(ix+PLV_VOL)
                res     6,(ix+PLV_VOL)
                or      $80
                jr      pl_packet

; N: a note by its number; 0 a rest of the shortest length.
pl_n:
                ld      bc,$0060
                call    mcl_range
                ld      hl,0
                or      a
                jr      z,pl_n_rest
                ld      c,$FF
pl_n_octave:
                inc     c
                sub     12
                jr      nc,pl_n_octave
                add     a,13
                ld      b,a
                ld      a,c
                ld      de,0
                jr      pl_tone
pl_rest:
                ld      a,d
                or      e
                jp      z,pl_bad
                call    pl_ticks
                jr      pl_r_go
pl_n_rest:
                call    pl_dots
pl_r_go:
                ld      de,0
                ld      a,$80
; A packet: HL = the ticks, A = the volume byte, DE = the tone, 0 for a rest.
; [bytes behind the first two * 32 + ticks, high] [ticks, low] [volume] ([M, high] [low]) ([tone, high] [low])
pl_packet:
                push    de
                ex      de,hl
                call    pl_p_start
                ld      (hl),d
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),a
                inc     hl
                pop     de
                ld      b,$20
                bit     6,a
                jr      z,pl_p_tone
                ld      a,(ix+PLV_ENV+1)
                ld      (hl),a
                inc     hl
                ld      a,(ix+PLV_ENV)
                ld      (hl),a
                inc     hl
                ld      b,$60
pl_p_tone:
                ld      a,d
                or      e
                jr      z,pl_p_send
                ld      (hl),d
                inc     hl
                ld      (hl),e
                ld      a,b
                add     a,$40
                ld      b,a
pl_p_send:
                push    bc
                call    pl_p_start
                pop     bc
                ld      a,(hl)
                or      b
                ld      (hl),a
                ld      a,b
                rlca
                rlca
                rlca
                add     a,2
                ld      (ix+PLV_PACKET-1),a
                ld      b,a
                di                          ; the player sees whole packets only
pl_p_byte:
                push    bc
                push    hl
                ld      e,(hl)
                ld      a,(QUEUEN)
                call    MCL_PUTQ
                pop     hl
                pop     bc
                inc     hl
                djnz    pl_p_byte
                ei
                ret

pl_p_start:
                push    ix
                pop     hl
                ld      bc,PLV_PACKET
                add     hl,bc
                ret

; HL = the ticks of the length DE, 0 for L's: 12000 / (T * length), and the dots behind it.
; A length makes VALTYP an integer: a USR routine that played a note gives a number.
pl_ticks:
                ld      bc,$0040
                call    mcl_range
                or      a
                jr      nz,pl_tk_given
                ld      a,(ix+PLV_NOTEL)
pl_tk_given:
                ld      b,a
                ld      a,2
                ld      (FACTYP),a
                ld      e,(ix+PLV_TEMPO)
                ld      d,0
                ld      h,d
                ld      l,d
pl_tk_times:
                add     hl,de
                djnz    pl_tk_times
                ex      de,hl
                ld      hl,12000
                ld      bc,-1
pl_tk_div:
                inc     bc
                or      a
                sbc     hl,de
                jr      nc,pl_tk_div
                ld      h,b
                ld      l,c
; Each dot adds half of what the one before it added, rounded. At least 5 ticks.
pl_dots:
                ld      d,h
                ld      e,l
pl_d_next:
                call    mcl_getc
                jr      z,pl_d_end
                cp      '.'
                jr      nz,pl_d_other
                srl     d
                rr      e
                adc     hl,de
                jr      pl_d_next
pl_d_other:
                call    mcl_unget
pl_d_end:
                ld      a,h
                or      a
                ret     nz
                ld      a,l
                cp      5
                ret     nc
                ld      l,5
                ret

pl_semis:       db      10,12,1,3,5,6,8     ; A to G
; The tones of octave 1, C to B, with the B in front and the C behind for a flat C and a sharp B. An octave up is half of it, rounded.
pl_tones:       dw      $0714,$0D5D,$0C9C,$0BE7,$0B3C,$0A9B,$0A02,$0973,$08EB,$086B,$07F2,$0780,$0714,$0D5D

; Z iff `,` is next, HL past blanks, A = (HL); BC, DE, IX kept.
scr_skip_comma:
                call    ovf_skipsp
                cp      ','
                ret

; ovf_skipsp: HL past blanks, tabs and line feeds; A = what stands there. Keeps the rest.
ovf_skipsp_inc:
                inc     hl
ovf_skipsp:
                ld      a,(hl)
                cp      ' '
                jr      z,ovf_skipsp_inc
                cp      9
                jr      z,ovf_skipsp_inc
                cp      10
                jr      z,ovf_skipsp_inc
                ret
