; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; vdpio.asm -- the VPOKE, OUT and WAIT statement handlers.
;
;   VPOKE addr,value   write one byte to VDP VRAM address `addr`
;   OUT   port,value   write one byte to Z80 I/O `port`
;   WAIT  port,mask[,xor]   wait until the port read, xor-ed and masked, is non-zero
;
; VPOKE and OUT take two integer expressions and write `value`, which must be a byte.
; VPOKE addresses the VDP's video RAM through the BIOS (so the VRAM access
; protocol stays the BIOS's job); OUT issues a raw Z80 port write. The read
; counterparts VPEEK / INP live in the expression evaluator (expr.asm).
;
; Clean-room: original code, modelled on poke.asm's arg-parse. VPOKE / OUT
; *semantics* (write one byte to VRAM / to a port) from the public MSX-BASIC
; language reference; WRTVRM ($004D) is from the MSX Assembly Page / MSX2
; Technical Handbook (see sysvars.inc, PROVENANCE.md). No disassembly.
;
; Entry: do_vpoke / do_out, HL -> the bytes after the statement token. On success
; continue the statement loop (jp exec_stmt) so the verbs chain on one line.

; --- do_vpoke: VPOKE addr,value -------------------------------------------
; addr = VRAM address (full 16-bit, 0..&H3FFF used on TMS9918); value low byte.
ex_vpoke:
                inc     hl                  ; HL -> args (past the VPOKE token)
do_vpoke:
                call    eval                ; the address is the VRAM domain 0..16383:
                call    get_vram_arg        ; >int16 is ERR 6, 16384.. is ERR 5
                call    vdp_comma_byte      ; BC = the address, DE = the byte value
                                            ; (checked inside; see vdp_comma_byte)
                call    check_fperr_only    ; out-of-domain address or value -> ERR 6
                ld      a,e                 ; A = low byte of value
                push    hl                  ; save the executor's cursor
                ld      h,b
                ld      l,c                 ; HL = VRAM address (WRTVRM wants it here)
                call    WRTVRM              ; write A to VRAM[HL]
                jp      pop_exec            ; run the next statement

; --- do_out: OUT port,value -----------------------------------------------
; port = Z80 I/O port (BC = port for `out (c),a`), value low byte.
; --- ex_wait: WAIT port,mask[,xor] -------------------------------------------
; Spin until `(INP(port) XOR xor) AND mask` is non-zero.
; `mask = 0` never terminates, on the reference too: that is the documented
; behaviour (WAIT blocks on a hardware line), not a bug to guard.
; Registers in the loop: D = mask, E = xor, C = port.
;   in:  HL -> the WAIT token (the stmt_table contract, as for ex_out)
ex_wait:
                inc     hl                  ; past the token
                call    eval_addr           ; DE = port (checked, as OUT's is)
                call    vdp_comma_byte      ; BC = the port, DE = the mask
                push    bc                  ; wt_go pops it after the optional xor
                                            ; (the mask is NOT optional)
                                            ; DE = mask, 0..255: the byte check
                                            ; matches the VG-8020, which raises 5 for
                                            ; `WAIT 1,256`; its sticky-FPERR check
                                            ; keeps `WAIT 256*256,1` at 6
                                            ; Evidence: scratchpad/t6enum_b9.out.
                ld      d,e                 ; D = mask
                ld      e,0                 ; E = xor, defaulted
                call    skip_comma
                jr      nz,wt_go            ; two-argument form
                inc     hl
                push    de                  ; guard mask+default across the eval
                call    eval_byte_checked   ; DE = xor, 0..255 (`WAIT 1,1,256` is 5)
                ld      a,e
                pop     de
                ld      e,a                 ; E = the given xor
wt_go:
                pop     bc                  ; BC = port (C = the port number)
                call    check_fperr_only    ; an out-of-domain port/mask/xor ->
                                            ; Overflow, exactly as do_out treats it
wt_lp:
                in      a,(c)
                xor     e
                and     d
                jr      z,wt_lp             ; still masked off -> keep waiting
                jp      exec_stmt           ; `in` preserves HL, so no guard is
                                            ; needed (as in do_out below)

ex_out:
                inc     hl                  ; HL -> args (past the OUT token)
do_out:
                ; The port keeps the ADDRESS domain on purpose (measured): `OUT 256,0` and
                ; `OUT -1,0` are both accepted (ERR 0) on the VG-8020 and the
                ; CF-3300, the port wrapping where the VALUE raises ERR 5.
                ; Applying the byte domain to both arguments would be a regression
                ; on the port.
                call    eval_addr           ; port, checked
                call    vdp_comma_byte      ; BC = the port, DE = the byte value
                call    check_fperr_only    ; an out-of-domain port or value (FPERR sticky
                                            ; across both evals, set-only) -> Overflow
                                            ; abort (ERR 6). SP-clean tail-jumped-driver
                                            ; shape as ex_if/ex_let: on abort it discards our
                                            ; dead resume addr; on OK it returns here. No
                                            ; HL guard around `out (c),a` (out preserves HL).
                ld      a,e                 ; A = low byte of value
                out     (c),a               ; raw Z80 port write
                jp      exec_stmt           ; HL still the cursor (out preserves it)

; --- vdp_comma_byte: `,<byte>` after a first argument -----
; in: DE = the first argument (already checked by the caller's own domain),
; HL = the cursor on the comma. out: BC = the first argument, DE = the byte
; (eval_byte_checked: ERR 5 outside 0..255, ERR 6 outside int16), HL past it.
; The VALUE is a byte, not an address: the address domain wraps by design, so
; `,256` would write 0 and `,-1` would write 255 with no error, where both
; references raise ERR 5 and write nothing. The int16 stage of eval_byte_checked
; runs check_fperr_only on the sticky FPERR first, so a bad address with a bad
; value (`POKE 99999,256`) stays ERR 6 (measured): overflow beats domain.
; The first argument is popped into BC here, before the check, so the stack is
; SP-clean for check_fperr_only. A missing comma raises Syntax error from inside
; req_comma, and raise_error resets SP, so the extra return addresses on that
; path are harmless.
vdp_comma_byte:
                push    de
                call    req_comma           ; comma required, consumed; none -> ERR 2
                call    eval_byte_checked   ; DE = 0..255, HL = cursor
                pop     bc
                ret
