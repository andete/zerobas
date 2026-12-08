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

; --- BEEP -------------------------------------------------------------------
; BEEP  (no arguments) -- one short fixed tone on PSG channel A, synchronous.
;
; Contract, black-box-captured from the VG-8020 (docs/spec-basic-audio-beep.md §2):
; tone A period $0055 (85, ~1316 Hz), mixer R7' = (R7 & $C0) | $3E (mute B/C + all
; noise, keep tone A + the two I/O-direction bits), channel-A amplitude $07 (fixed
; volume 7, not the hardware envelope; R11-13 are left untouched), a short fixed delay
; (~2 VBLANK frames), then silence (R8=0) and restore R7 to its saved value. The tone
; period (R0/R1) is deliberately left set afterwards (matches the reference trace).
; Direct-PSG, not CALL $00C0: C-BIOS's $00C0 is silent on our runtime (§3).
;
; Interrupt discipline: each PSG latch+access pair is DI-guarded (atomic vs
; play_service, which programs the PSG from the $0038 ISR); the delay loop runs EI, so
; VBLANK/VDP servicing continues, matching the reference's live-interrupt software
; delay (§4.1).
;
; HL (the statement cursor) is preserved throughout (beep_delay touches only AF/BC),
; so `jp exec_stmt` chains the next `:`-separated statement.
ex_beep:
                ; BEEP stops an active PLAY drain on both references (row `m.beep`),
                ; which SOUND, including a mixer write to R7, does not (`m.sound2`/
                ; `m.sound7`). Done before the sub-ROM call; the ordering is not
                ; black-box separable at the trace's ~1-frame resolution.
                call    psg_silence
                ; The body is a sub-ROM tenant (sub/beep.asm, page 1;
                ; docs/spec-basic-input-devices.md §7): direct PSG port I/O plus a
                ; busy-wait, no BIOS, no page-0 low region. BEEP takes no argument,
                ; returns no result, and cannot fail. HL (the statement cursor) is
                ; guarded across the call.
                inc     hl                  ; past the BEEP token
                push    hl
                ld      ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_BEEP
                call    subrom_call
                pop     hl
                jp      c,subrom_absent_error
                jp      exec_stmt           ; chain the next statement (HL preserved)
