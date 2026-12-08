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

ex_poke:
                inc     hl                  ; HL -> args (past the POKE token)
do_poke:
                call    eval_addr           ; address domain, wraps (spec §10.3)
                push    de                  ; save address
                call    req_comma           ; comma required, consumed; none -> ERR 2 (raise_error
                                            ; resets SP, so the pushed address is moot)
                call    eval_byte_checked   ; DE = value 0..255, HL = cursor
                                            ; The value is a byte, not an address: the wrapping
                                            ; address domain would let `,256` write 0 and `,-1`
                                            ; write 255, where both references raise ERR 5 and
                                            ; write nothing. Its int16 stage checks the sticky
                                            ; FPERR first, so `POKE 99999,256` stays ERR 6
                                            ; (measured: overflow beats domain).
                pop     bc                  ; BC = address
                                            ; (no check_fperr_only: eval_byte_checked already
                                            ; raised any fault the address left pending)
                ld      a,e                 ; low byte of value
                ld      (bc),a              ; the POKE
                jp      exec_stmt           ; HL = cursor; run the next statement
