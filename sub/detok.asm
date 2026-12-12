; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — detok.asm  (the detokeniser core)
; ===========================================================================
; The LIST / ASCII-SAVE detokeniser body, in sub-ROM page 0
; (docs/spec-basic-subrom-wave3-detok.md).
;
; Why sub-side: detok is cold, and with its I/O factored out it is pure
; computation over page-2/3 RAM, so it can run as a page-0 tenant under DI. The
; leaf audit (spec §0.1) found no BIOS reach in any dt_* path; the only external
; symbols were `pchar` (the I/O sink), `print_string` (a pchar loop) and `div10`.
; This file re-binds those three so the shared body (basic/detok.inc) appends
; into DETOKBUF instead of streaming to the screen/file:
;   * pchar        -> append A to the buffer window
;   * print_string -> append a 0-terminated NUMBUF string to the buffer
;   * div10        -> an own-design clone (16-bit shift/subtract)
;   * kwtable      -> the co-located sub copy (shared with the tokeniser, §2)
; The resident side (basic/list.asm `detok`) CALSLTs dtk_tenant once per line,
; then drains the buffer through the real pchar, honouring PRDEST, so one core
; feeds both LIST->screen and ASCII-SAVE->disk.
;
; RAM: the render window DB_WIN (DB_WINSZ = 94 B) and DB_CUR (the write cursor) are
; shared sysvars.inc equates, so their addresses are identical main/sub and nothing
; is marshalled. The worst-case line is about 1270 B (a 254-character source line;
; only `?`->PRINT expands, spec §0.2), far more than the window holds: pchar's
; window (below) renders it in pieces.
;
; CLEAN-ROOM: original code (copied verbatim from our own basic/list.asm via the
; shared detok.inc); div10 is our own basic/print.asm routine. No disassembly.
; ===========================================================================

; --- dtk_tenant: the SUBROM_IDX_DETOK entry (in: HL = token body pointer) ---
; Reset the buffer cursor, run the shared core, then 0-terminate the buffer so
; the resident drain (list.asm) can stream it through print_string. CALSLT
; returns to the caller with page 0 restored.
; Runs with interrupts live, like tokenise_ei (sub/sub.asm, whose header gives
; the argument: the page-0 $0038 trampoline, no alternate registers, the ISR
; saves what it touches). subrom_call enters every page-0 tenant under DI, and
; an ASCII `SAVE ...,A` runs this line after line: with IFF 0 the keyword search
; (dk_entry / detok_kw) held off the frame interrupt for 161..357 ms against the
; CF-3300's 223 at most. An abort (DB_SP) unwinds to dtk_body's own frame and
; returns here, so it still leaves under DI.
; Evidence: evidence/asavedi_pc.out.
dtk_tenant:
                ei
                call    dtk_body
                di
                ret
dtk_body:
                call    db_begin            ; cursor -> DB_WIN, DB_MORE = 0
                                            ; (DB_SKIP is the resident loop's)
                ld      a,1
                ld      (DB_RESUME),a       ; LIST may abort + resume at a token
                ld      (DB_SP),sp          ; the SP pchar aborts back to
                call    detok               ; render the line through the window
dtk_end:
                ld      hl,(DB_CUR)
                ld      (hl),0              ; 0-terminate for the resident drain
                ret

; --- pchar (sub-local re-bind): append A to DETOKBUF ------------------------
; Every `call pchar` in the shared detok.inc means "append to the buffer" here
; instead of "send to the PRDEST sink". Like the resident pchar it preserves
; every register and flag. Windowed: the first DB_SKIP bytes are discarded, the
; next DB_WINSZ-1 are stored, and the byte after that sets DB_MORE instead of
; being stored, so a re-runnable renderer can be driven window by window from the
; resident side and a 94 B window serves a 1271-char line. The window must sit in
; one page (sysvars.inc asserts it): the bound test compares the low byte only.
pchar:
                push    hl
                push    af
                ld      hl,(DT_TOKN)
                inc     hl
                ld      (DT_TOKN),hl        ; this token's output so far (resume skip)
                ld      hl,(DB_SKIP)
                ld      a,h
                or      l
                jr      nz,pc_skip          ; still before the window
                ld      hl,(DB_CUR)
                ld      a,l
                cp      low(DB_WIN + DB_WINSZ - 1)
                jr      nc,pc_full          ; past the window (last byte: the NUL)
                pop     af
                ld      (hl),a
                inc     hl
                ld      (DB_CUR),hl
                pop     hl
                ret
pc_skip:
                dec     hl
                ld      (DB_SKIP),hl
                jr      pc_out
pc_full:
                ld      a,(DB_RESUME)
                or      a
                jr      z,pc_more           ; KEY LIST: just flag (skip-from-start)
                ld      hl,(DT_TOK)         ; LIST: resume at this token, skipping
                ld      (DB_RESPTR),hl      ; the bytes of it already drained;
                ld      hl,(DT_TOKN)        ; DT_TOKN counted THIS byte, which was
                dec     hl                  ; not stored
                ld      (DB_RESSKIP),hl
                ld      a,1
                ld      (DB_MORE),a
                ld      sp,(DB_SP)          ; abort the render: the rest of the
                jr      dtk_end             ; line is the next window's
pc_more:
                ld      a,1
                ld      (DB_MORE),a
pc_out:
                pop     af
                pop     hl
                ret
; db_begin -- a renderer's entry: cursor at the window, DB_MORE clear.
;   out: DE = DB_WIN, A = 0; HL is preserved (it is dtk_tenant's token body).
; db_begin0 -- the same for a renderer that is never re-run (PRINT USING): also
;   DB_SKIP = 0, so a stale skip from an earlier LIST cannot eat its output.
db_begin0:
                push    hl
                ld      hl,0
                ld      (DB_SKIP),hl
                pop     hl
db_begin:
                xor     a
                ld      (DB_MORE),a
                ld      (DB_RESUME),a       ; not resumable unless the tenant says so
                ld      de,DB_WIN
                ld      (DB_CUR),de
                ret

; --- print_string (sub-local re-bind): append 0-terminated (HL) to DETOKBUF -
; The number renderers (ln_div_entry / detok_hex16 / detok_oct16) build their text
; in NUMBUF and tail `jp print_string`; here that appends NUMBUF to the buffer and
; returns to the renderer's caller. Walks A/HL only, so BC/DE survive.
print_string:
                ld      a,(hl)
                or      a
                ret     z
                call    pchar
                inc     hl
                jr      print_string

; --- div10 (sub-local clone of basic/print.asm div10) ----------------------
; HL = HL/10, A = remainder (0..9). Shift-and-subtract; the resident copy
; (page 1) is invisible to a page-0 tenant. Used by ln_div_entry. Clobbers A, B, HL.
div10:
                xor     a
                ld      b,16
                inc     h
                dec     h                   ; Z iff H = 0
                jr      nz,sd10_lp          ; (8 steps for a dividend under 256)
                ld      h,l
                ld      l,a
                ld      b,8
sd10_lp:
                add     hl,hl
                rla
                cp      10
                jr      c,sd10_skip
                sub     10
                inc     l
sd10_skip:
                djnz    sd10_lp
                ret

; --- the shared detok body -----
; Binds pchar/print_string/div10 (above), kwtable (the co-located sub copy) and
; NUMBUF (shared RAM). Defines detok/dt_*/detok_op/detok_kw*/the number
; renderers + ln_div_entry.
                include "basic/detok.inc"
