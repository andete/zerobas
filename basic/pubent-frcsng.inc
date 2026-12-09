; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-frcsng.inc -- FRCSNG ($2FB2) and str_cmp_bits, which fills the pad in front of it
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; --- str_cmp_bits: unsigned byte-by-byte compare of two descriptors --------
; in: HL = lhs descriptor, DE = rhs descriptor.
; out: A = 1 (lhs<rhs) / 2 (equal) / 4 (lhs>rhs), the encoding cmp16_bits
;      (expr.asm) produces for the numeric path, so the caller's `and c` (requested
;      vs actual) is unchanged. Corresponding bytes compare by raw unsigned value;
;      at the first differing byte the smaller byte's string is less (spec §2.1);
;      if all shared bytes match, the shorter string is less (§2.2); same length
;      and all bytes equal -> equal (§2.3). Case-sensitive (§2.4).
; Preserves BC (the caller keeps its requested-bits register in C across the call).
; Clobbers DE, HL, IX, flags.
;
; Thin glue for the string-heap tenant's CMP op (mirrors str_temp_alloc); the
; compare (sub/strheap.asm sh_cmp_bits) dereferences each descriptor's
; [len:1][ptr:2] to find the current body.
str_cmp_bits:
                ld      a,10                ; op = 10 (CMP): HL = lhs, DE = rhs. The
                jp      sh_go_g             ; bits come back in A; BC (the caller's C,
                                            ; the requested bits) comes back untouched:
                                            ; op 10 writes no blk+6. Guarded: a skip's
                                            ; A = 6 reads as -1/0 at the caller's `and c`
                                            ; with ERR 7 pending; no consumer raises
                                            ; on a relational value

; FRCSNG ($2FB2), the Math-Pack's "DAC to single precision" (MSX2 Technical Handbook, App. 2), for code outside
; BASIC: a disk ROM's MKS$ / MKD$ call it with the disk ROM in page 1, so it uses only low-region routines. An
; integer in DAC is MS-BASIC's shape (the value at DAC+2), a float the whole DAC; out: DAC the single, VALTYP 4.
    IF BASICINT_PINS
                ds      $2FB2 - $, $00
zb_frcsng:
                ld      a,(FACTYP)
                cp      2
                jr      nz,zfc_wide         ; a float: widen_rhs_operand reads DAC
                ld      de,(DAC+2)          ; an integer: widen_rhs_operand reads DE
zfc_wide:
                ld      hl,ARGA
                call    widen_rhs_operand
                jp      round_single_and_pack ; DAC := the single, FACTYP := 4
    ENDIF
