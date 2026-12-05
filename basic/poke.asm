; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; poke.asm — the POKE statement handler.
;
;   POKE addr,value
;
; Writes `value` to memory address `addr`. The address is evaluated by eval_addr
; (the address domain, which wraps), and the value by eval_byte_checked: it must be
; 0..255 or the statement raises Illegal function call and writes nothing. PEEK is
; the read counterpart and lives in the evaluator, not here.
;
; Clean-room: original code. POKE *semantics* (write one byte to an address)
; from the public MSX-BASIC language reference. No disassembly.
;
; Entry: do_poke, HL -> the bytes after the POKE token. On success continues the
; statement loop (jp exec_stmt), so `poke ...:poke ...` chains on one line.

ex_poke:                                    ; (D-REREAD batch 11: was a trampoline in
                inc     hl                  ; interp.asm) HL -> args (past the POKE token)
do_poke:
                call    eval_addr           ; spec §10.3: POKE's arguments are the
                push    de                  ; save address
                call    req_comma           ; comma required, consumed; none -> ERR 2
                                            ; (C5-lite, space plan B-12: this was the
                                            ; open-coded `skip_comma / jp nz,poke_err
                                            ; / inc hl`, and poke_err = ex_let_err is
                                            ; the same Syntax error -- raise_error
                                            ; resets SP, so the pushed address is moot)
                call    eval_byte_checked   ; DE = value 0..255, HL = cursor
                                            ; 🔴 D-RAWVAL: the VALUE is a BYTE, not an
                                            ; address. `eval_addr` applies the ADDRESS
                                            ; domain -- which WRAPS by design -- so
                                            ; `,256` wrote 0 and `,-1` wrote 255 with no
                                            ; error, where both references raise ERR 5
                                            ; and write nothing. `eval_byte_checked` is
                                            ; the same 3 bytes and already existed.
                                            ; 🎯 ORDER PRESERVED, AND MEASURED:
                                            ; its int16 stage runs check_fperr_only on
                                            ; the STICKY FPERR first, so `POKE 99999,256`
                                            ; stays ERR 6 (overflow beats domain) --
                                            ; the row nobody had, because every existing
                                            ; row pairs a bad address with a legal value.
                pop     bc                  ; BC = address
                                            ; (no check_fperr_only: eval_byte_checked's own
                                            ; check_expr_errors already raised any fault the
                                            ; address left pending -- D-REREAD batch 11)
                ld      a,e                 ; low byte of value
                ld      (bc),a              ; the POKE
                jp      exec_stmt           ; HL = cursor; run the next statement
; (poke_err -- D-DUPSPAN2's alias of ex_let_err -- is gone: space plan B-12 routed
; its one user through req_comma, and make dead-alias-check caught the orphan.)
