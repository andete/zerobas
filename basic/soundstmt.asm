; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; soundstmt.asm -- the SOUND and BEEP statement handlers, promoted from basic/sound.asm
; (the low region) into main page 1. Both are statement-level only, reached through the
; statement table, ending in `jp`s, with no fallthrough or `jr` across the move.
; psg_silence, the PSG_* equates and the contract notes stay in basic/sound.asm, whose
; header documents both statements.
;
; Clean-room: original code, moved unchanged from basic/sound.asm. SOUND / BEEP semantics are
; from the public MSX-BASIC language reference and the black-box VG-8020 captures cited in
; sound.asm's header and docs/spec-basic-audio-beep.md (see basic/PROVENANCE.md). No
; disassembly.

; Evidence: tools/promote_scout.py.
ex_sound:
                rst    $10                ; past the SOUND token
                call    eval_byte_arg       ; A = register 0..255 (ERR6 >int16, ERR5 >255/neg)
                cp      14                  ; registers 0..13 are the writable PSG set;
                jp      nc,snd_illegal      ; 14..255 -> Illegal function call (ERR5)
                ; The register rides the stack, not C: evaluating a variable clobbers C,
                ; so `V=12:SOUND 8,V` would write the wrong register (the VG-8020 reads 12).
                push    af                  ; [register]
                call    req_comma
                call    eval_byte_arg       ; A = value 0..255 (ERR6 >int16, ERR5 >255/neg)
                ld      b,a                 ; B = value byte to write
                pop     af                  ; A = register number
                ; The latch+access below must be atomic against play_service, which
                ; also programs the PSG from the $0038 ISR: a VBLANK landing between a
                ; latch and its access would misdirect the write. DI/EI mirrors the
                ; reference WRTPSG.
                ; One latch before the test; R7's merge is ((cur ^ v) & $C0) ^ v. The R7
                ; latch is repeated so the port sequence stays latch, latch, data
                ; (tests/test_sound.py pins it).
                di
                out     (PSG_ADDR),a        ; latch the register number
                cp      7                   ; register 7 (mixer) preserves its I/O bits
                jr      nz,snd_nomask
                out     (PSG_ADDR),a        ; latch 7 again (latch, latch, data)
                in      a,(PSG_DATR)        ; A = current R7 (BIOS I/O-direction bits in 6-7)
                xor     b
                and     $C0
                xor     b                   ; = (curR7 & $C0) | (val & $3F)
                ld      b,a                 ; B = merged byte to write
snd_nomask:
                ld      a,b
                out     (PSG_DATW),a        ; write the data byte
                ei
                jp      exec_stmt           ; out preserves HL (still the cursor); next stmt
; snd_illegal is an alias of gb_illegal; its equ is in basic/aliases-early.inc.

