; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; GENERATED FILE -- do not hand-edit. Produced by
; tools/gen_resident_abi.py from build/basic-reloc.sym (Makefile rule);
; regenerated on every build so a page-0-low shift can never leave this
; overflow ROM calling stale addresses. docs/spec-basic-overflow-rom-mathpack.md §4.
;
; Clean-room: every value below is an address inside THIS project's own
; main ROM, read out of our own build's symbol file. Nothing here is derived
; from a disassembly or byte-copy of any reference ROM.

fp_add equ 03663H
fp_sub equ 03659H
fp_mul equ 0379CH
mul_digits equ 037DBH
fp_div equ 03876H
de_x10 equ 03452H
fp_cmp equ 03914H
fp_trunc equ 03938H
dad_norm equ 03705H
domain_convert_core equ 033F2H
neg_de equ 032B3H
dop_round equ 036B5H
raf_zero_ok equ 033E3H
zero_fill equ 032E3H
dbl_int equ 0348CH
dbl_uint equ 0349BH
dac_dbl equ 0347FH
dac_sng equ 034EAH
flt_to_int16 equ 032BBH
raise_now equ 019EBH
raise_now8 equ 019E5H
err_illegal equ 019CFH
err_syntax equ 019D2H
err_missop equ 019E1H
ovf_isr_main equ 00B18H

; --- page-0 call-back (p0cb) targets: zerobas-overflow's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00194H   ; main's chrgtr
p0_req_operand equ 040FFH   ; main's req_operand
p0_gfx_mode_gate equ 05EA7H   ; main's gfx_mode_gate
p0_gr_c_line equ 06E0AH   ; main's gr_c_line
p0_gfx_eval_int16 equ 05EB0H   ; main's gfx_eval_int16
p0_stmt_must_end equ 051B5H   ; main's stmt_must_end
p0_str_eval_desc equ 04916H   ; main's str_eval_desc
p0_stk_room equ 03E49H   ; main's stk_room
