; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-ptrget.inc -- PTRGET ($5EA4) and ex_beep (the BEEP statement), which fills the pad in front of it
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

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

; ms_save_tok -- SAVE of the program tokenised: file 0 opened with mode $80, then H.BINS writes and closes it
; (it drops its return word and returns to the one under it). HL kept.
ms_save_tok:
                push    hl
                ld      c,$80
                call    ms_save_open
                pop     hl                  ; HL = the text after the name, as BASIC enters H.BINS
                push    hl                  ; (the NMS 1200's handler parses it)
                ld      bc,mst_back
                push    bc
                call    H_BINS
                pop     bc                  ; unclaimed: the continuation is still stacked
mst_back:
                ei
                pop     hl
                ret
; (ms_save_tok belongs with basic/mschan.inc; it sits here for room.)

; ms_clsall: MS-BASIC's close-all ($6C1C jumps here): every open file written and closed, then PTRFIL := 0,
; HL kept. A disk ROM calls it through CALBAS: the NMS 1200's BINL, our CALL SYSTEM before MSX-DOS takes over.
; Evidence: scratchpad/AE_clsall.out (both references: the file closed, its data on the disk).
ms_clsall:
                push    hl
                call    fch_close_all
                ld      hl,0
                ld      (PTRFIL),hl
                pop     hl
                ret

; PTRGET ($5EA4), MS-BASIC's "find a variable" (MSX2 Technical Handbook, App. 2), for code outside BASIC: HL =
; the variable's name. Body: zb_ptrget (basic/field.asm).
    IF BASICINT_PINS
                ds      $5EA4 - $, $00
ptrget_ent:     jp      zb_ptrget           ; fixed address $5EA4
    ENDIF
