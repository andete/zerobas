; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; tokskip-body.inc -- tok_skip, shared by the resident (basic/interp.asm) and the
; page-0 overflow ROM tenant that needs it (overflow/readdata.asm's data_item); see
; docs/spec-eviction-g7-space.md. One source keeps the token strides identical in
; both: a stale stride would let a float literal's $00 mantissa byte be read as a
; line terminator. overflow/lineedit.asm keeps its own page-1 copy under `le_` labels
; (page 0 and page 1 are never mapped together).
;
; Clean-room: zerobas's own code. Token strides follow this project's own token
; table (kwtable.inc, oracle-sourced by observation); nothing here is derived
; from a disassembly or byte-copy of any reference ROM.

; --- tok_skip: advance HL past one token, including its operand bytes -------
tok_skip:
                ld      a,(hl)
                inc     hl
                cp      HEX_TOKEN           ; $0C ,word
                jr      z,tsk2
                cp      INT2_TOKEN          ; $1C ,word
                jr      z,tsk2
                cp      LINENO_TOKEN        ; $0E ,word
                jr      z,tsk2
                cp      LINEADDR_TOKEN      ; $0D ,word
                jr      z,tsk2
                cp      OCT_TOKEN           ; $0B ,word
                jr      z,tsk2
                cp      INT1_TOKEN          ; $0F ,byte
                jr      z,tsk1
                cp      PEEK_PREFIX         ; $FF ,function-token byte
                jr      z,tsk1
                cp      SNG_TOKEN           ; $1D ,4 float value bytes
                jr      z,tsk4
                cp      DBL_TOKEN
                jr      z,tsk8              ; $1F ,8 float value bytes. A mantissa byte
                                            ; can be $00 (.5 -> 1D 40 50 00 00); the stride
                                            ; keeps it from reading as a terminator
                                            ; (else a stored `10 A=1.5` never RUNs).
                cp      '"'                 ; string literal
                jr      z,tsk_str
                cp      REM_TOKEN           ; REM -> rest of line
                jr      z,tsk_rem
                cp      DATA_TOKEN          ; DATA -> verbatim body to ':' / EOL
                jr      z,tsk_data
                ret                         ; 0-operand token / plain byte
tsk1:
                inc     hl
                ret
tsk2:
                inc     hl
                inc     hl
                ret
tsk8:                                       ; DBL_TOKEN: 8 value bytes (4 here, 4 in tsk4)
                inc     hl
                inc     hl
                inc     hl
                inc     hl
tsk4:                                       ; SNG_TOKEN: 4 value bytes
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ret
tsk_str:
                ld      a,(hl)
                or      a
                ret     z
                inc     hl
                cp      '"'
                jr      nz,tsk_str
                ret
tsk_rem:
                ld      a,(hl)
                or      a
                ret     z
                inc     hl
                jr      tsk_rem
tsk_data:                                   ; DATA body: ASCII up to ':' or EOL, left
                ld      a,(hl)              ; un-consumed (the caller's outer loop steps
                or      a                   ; the ':' / 00). Skipping it as a unit keeps
                ret     z                   ; a stray control byte in it from being read
                cp      COLON               ; as an operand-bearing token.
                ret     z
                inc     hl
                jr      tsk_data

