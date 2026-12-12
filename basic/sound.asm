; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sound.asm -- the contract of the SOUND statement, and psg_silence.
;
; The SOUND and BEEP handlers (ex_sound, ex_beep) are in basic/soundstmt.asm. The
; only code in this file is psg_silence, which stops the music queue and silences
; the three tone channels. The notes below document SOUND.
;
;   SOUND register, value    write one byte to a PSG register
;
; SOUND is a synchronous single register write: no interrupt, no queue, no
; sub-ROM tenant (spec-basic-audio-play.md §3.D). C-BIOS's boot GICINI leaves the
; PSG quiet (amplitudes 0), so a fresh SOUND needs no init of ours. Stopping the
; music on abort is psg_silence below (docs/spec-basic-gicini.md).
;
; Contract, every boundary black-box-captured (measured) from the Philips VG-8020
; reference:
;   * register: 0..13 valid. 14..255 -> Illegal function call (ERR 5); the reference
;     raises on them (SOUND 14,0 -> ERR5, SOUND 16,0 -> ERR5), it does
;     not mask them.
;   * register / value coercion: >int16 -> Overflow (ERR 6); in-int16 but >255 or
;     negative -> Illegal function call (ERR 5). Same byte-arg leaf (get_byte_arg)
;     as STRING$/SPACE$/ON/WIDTH (docs/spec-basic-df2-2-intarg-coercion.md).
;   * value: byte 0..255, written whole to registers 0..6, 8..13.
;   * register 7 (mixer): the top two bits are the PSG I/O-direction bits the BIOS
;     configured (port A input / port B output, "10"); SOUND must not change them.
;     Confirmed: SOUND 7,192 -> R7=$80, SOUND 7,255 -> R7=$bf (top 2 bits stay the
;     current R7's; low 6 come from the value). So R7' = (curR7 & $C0) | (val & $3F).
;
; PSG access is direct port I/O: latch the register number on port $A0, write the
; data on $A1 (read-back for R7 via the data-read port $A2). The PSG ports are
; slot-independent (spec §2.3, MSX BIOS list map.grauw.nl). ex_sound brackets its
; latch/access sequence in DI/EI, as the reference WRTPSG does, so a play_service
; frame cannot land between a latch and its access (see basic/soundstmt.asm).
;
; Clean-room: original code, modelled on vdpio.asm's arg-parse. SOUND semantics,
; the register/value ranges and the R7 mask are from the public MSX-BASIC language
; reference / MSX Wiki and the black-box VG-8020 captures above; the PSG port
; protocol is from the MSX Assembly Page BIOS list (see PROVENANCE.md). No
; disassembly.
;
; Entry: ex_sound (basic/soundstmt.asm), HL on the SOUND token. On success continue
; the statement loop (jp exec_stmt) so verbs chain on one `:`-separated line.
PSG_ADDR        equ     $A0                 ; PSG register-latch port (write reg number)
PSG_DATW        equ     $A1                 ; PSG data-write port
PSG_DATR        equ     $A2                 ; PSG data-read port
; BEEP_DELAY_ITERS and beep_delay are defined only in sub/beep.asm, so the
; calibrated constant cannot drift between two copies
; (docs/spec-basic-input-devices.md §7).

; ex_sound and ex_beep are in basic/soundstmt.asm, in main page 1. What stays here
; must stay low: psg_silence, which the abort funnel reaches, and the port equates.

; --- psg_silence: the GICINI-equivalent teardown ----------------------------
; docs/spec-basic-gicini.md. Stop the PLAY drain and silence the three tone
; amplitudes. Preserves HL (every caller holds a live pointer across it);
; clobbers AF and B only. Measured on both references: the music stops on an
; untrapped abort, on a break, and on BEEP.
;
; MUSICF is cleared first, with interrupts off around both halves. Clearing MUSICF
; makes play_service's fast-out (playsvc.asm) skip the PSG, so the amplitude
; writes below cannot be fought. The `di` closes the one remaining window: an ISR
; that fired just before the MUSICF store is already past its fast-out and would
; write one more frame of amplitude after ours.
; Reached only from statement level and from the abort funnel, both of which run
; with interrupts enabled, so the unconditional `ei` restores the true state.
psg_silence:
                di
                xor     a
                ld      (MUSICF),a          ; the drain's fast-out: no more PSG writes
                ld      b,8                 ; R8/R9/R10 = the three tone amplitudes
psgs_lp:        ld      a,b
                out     (PSG_ADDR),a        ; latch the amplitude register
                xor     a
                out     (PSG_DATW),a        ; amplitude 0
                inc     b
                ld      a,b
                cp      11
                jr      c,psgs_lp
                call    psv_flush           ; the queues empty and the
                                            ; PLAY settings reset (basic/playsvc.asm)
                ei
                ret

