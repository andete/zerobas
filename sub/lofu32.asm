; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; lofu32.asm -- LOF's 32-bit size -> ARGA as a sub-ROM tenant
; (SUBROM_IDX_LOFU32, index 13), included in sub PAGE 1. Its body calls
; nothing outside itself, so it is legal on either island.
;
; Clean-room: own design. The observable it serves was measured black-box on
; the CF-3300 (scratchpad/putdomain_probe.py, scratchpad/loftype_probe.py):
; LOF(1) after PUT#1,300 prints 76800 and LOF(1)/7 prints 10971.428571429 --
; fourteen significant digits, a DOUBLE carrying the whole 32-bit size.
; Nothing here is derived from a disassembly or byte-copy of any reference
; ROM. Basis: basic/PROVENANCE.md.
;
; A tenant because the resident version in basic/expr.asm cost 98 B (measured
; with `make basic-reloc`). The resident half is the channel checks, the zero
; case, one subrom_call, arga_pack_fac and the FACTYP/DE tail.
;
; CONTRACT. in: DE:HL = the value, unsigned 32-bit (D = the high byte), passed
; through subrom_call / CALSLT untouched, and NON-ZERO: the caller handles 0
; itself, because the FPNUM zero form is `zero_fill 18`, which lives in the
; main low region and a page-0 tenant may not call it (closure rule).
; out: ARGA = the unpacked FPNUM of the size: sign 0, DEXP = the digit count,
; dig[0..n-1] the decimal digits most-significant first, dig[n..14] zero
; (guard included). The caller packs it (arga_pack_fac). Clobbers everything
; (tenant convention).
;
; PAGE-0 CLEAN, transitively: registers in, RAM out, no BIOS, no low region;
; the digit array is cleared by its own loop for that reason.
;
; HOW. Peel decimal digits, least significant first, into ARGA's digit array
; from its END: after n peels the n digits sit at dig[15-n..14]
; most-significant first, the order the FPNUM wants, so no WIDIG scratch (five
; bytes, too small for ten digits) and no reversal loop. Then one LDIR slides them to dig[0..n-1] (dest below
; source, so the overlap is safe) and the tail is cleared.
; The value arrives in DE:HL, not in FAT_FILESIZE: LOF / LOC get the FCB's
; value from disk.rom in DE:HL (H_CHIN ops 6 / 8), which main hands straight on.
lofu32_tenant:
                ld      bc,ARGA+FPNUM_DIG+14 ; BC = descending write pointer
lu32_peel:
                push    bc                  ; div10_32 counts in B
                call    div10_32
                pop     bc
                ld      (bc),a
                dec     bc
                ld      a,h
                or      l
                or      d
                or      e
                jr      nz,lu32_peel
                ld      hl,ARGA+FPNUM_DIG+14
                or      a
                sbc     hl,bc               ; HL = n, the digit count (1..10)
                ld      a,l
                ld      (ARGA+FPNUM_DEXP),a ; decimal exponent = integer digits
                xor     a
                ld      (ARGA+FPNUM_DEXP+1),a
                ld      (ARGA+FPNUM_SIGN),a ; a size is never negative
                push    hl                  ; [n]
                inc     bc
                ld      h,b
                ld      l,c                 ; HL -> the most significant digit
                ld      de,ARGA+FPNUM_DIG
                pop     bc                  ; BC = n
                push    bc                  ; [n]
                ldir                        ; dig[0..n-1] := the digits; DE -> dig[n]
                pop     bc                  ; C = n
                ld      a,15
                sub     c
                ld      b,a                 ; B = 15 - n bytes: dig[n..14], guard included
                xor     a
lu32_clr:
                ld      (de),a
                inc     de
                djnz    lu32_clr
                ret

; --- div10_32: DE:HL (unsigned 32-bit) := DE:HL / 10, A := remainder. -------
; 32-iteration restoring division, as basic/float-arith.asm's div10. Clobbers A, B.
div10_32:
                xor     a
                ld      b,32
d1032_lp:
                add     hl,hl               ; shift the dividend left, into the
                rl      e                   ;   quotient bit by bit ...
                rl      d
                rla                         ; A = running remainder<<1 | carry
                cp      10
                jr      c,d1032_skip
                sub     10
                inc     l                   ; set quotient bit
d1032_skip:
                djnz    d1032_lp
                ret
