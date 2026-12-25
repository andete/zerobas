; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; play.asm -- the PLAY(n) function (ev_f_play, true while the voices asked about sound). The PLAY statement is in our
; overflow ROM (overflow/mcl.asm); its music is played by C-BIOS's player (cbios/src/player.asm).
;
; CLEAN-ROOM: own code, from black-box measurements (docs/spec-basic-playfn.md). No disassembly.

pl_syntax:
                ld      a,2                 ; Syntax error, trappable
                jp      raise_error

; --- ev_f_play: the PLAY(n) FUNCTION ---------------------------------------
; `PLAY(n)` reports the background-queue state; a different surface from the PLAY
; statement. Measured on both references (docs/spec-basic-playfn.md):
;
;   PLAY(0)   -1 iff ANY of the three voices is still sounding, else 0
;   PLAY(1..3)  -1 iff THAT voice is, else 0
;   PLAY(4), PLAY(-1)               ERR 5
;   the argument truncates toward zero: PLAY(2.7) reads voice 2, PLAY(3.7) reads voice 3
;
; The state is already maintained: playsvc.asm's H.TIMI servicer clears each voice's
; MUSICF bit at OP_END, so MUSICF's bits 0/1/2 (voices A/B/C) are the answer.
; The mask is a table, not a shift loop, because n=0 means all three voices.
ev_f_play:
                inc     ix                  ; past the PLAY token
                push    ix
                pop     hl
                call    g8_open_paren       ; DE = n, HL past ')'; ERR 13 on a string
                push    hl
                pop     ix
                ld      a,$FC               ; 0..3: only the low two bits may be set
                call    gfx_chk_dom         ; A = E; ERR 5 (gfx_err5 = gb_illegal) if not
                ld      hl,pl_fn_mask
                add     hl,de               ; D is 0, checked above
                ld      a,(hl)
                ld      hl,MUSICF
                and     (hl)                ; the voices asked about that are sounding
                add     a,255               ; CF iff any of them is
                sbc     a,a                 ; $FF (playing) / $00 (idle)
                ld      e,a
                ld      d,a                 ; DE = -1 / 0, evsgn_settype's convention
                jp      evsgn_settype
pl_fn_mask:
                db      7                   ; n=0 -> ANY voice
                db      1,2,4               ; n=1..3 -> voice A/B/C
