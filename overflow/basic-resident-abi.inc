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

fp_add equ 03683H
fp_sub equ 03678H
fp_mul equ 037BFH
mul_digits equ 037FEH
fp_div equ 03899H
de_x10 equ 0345AH
fp_cmp equ 03939H
fp_trunc equ 0395DH
dad_norm equ 03725H
domain_convert_core equ 033FAH
neg_de equ 032B3H
dop_round equ 036D5H
raf_zero_ok equ 033EBH
zero_fill equ 032E3H
dbl_int equ 034A2H
dbl_uint equ 034B1H
dac_dbl equ 0348EH
dac_sng equ 03503H
flt_to_int16 equ 032BBH
raise_now equ 01A5CH
raise_now8 equ 01A56H
ovf_isr_main equ 00B18H

; --- page-0 call-back (p0cb) targets: zerobas-overflow's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00194H   ; main's chrgtr
p0_stmt_ret equ 04177H   ; main's stmt_ret
p0_gb_illegal equ 04429H   ; main's gb_illegal
p0_ex_key_stmt equ 07052H   ; main's ex_key_stmt
p0_stmt_error equ 04267H   ; main's stmt_error
p0_raise_error equ 0426FH   ; main's raise_error
p0_loc_missing equ 04108H   ; main's loc_missing
p0_str_arg equ 071B0H   ; main's str_arg
p0_eval_byte_arg equ 0440BH   ; main's eval_byte_arg
p0_cas_sel equ 05BF7H   ; main's cas_sel
p0_key_list equ 05AB0H   ; main's key_list
p0_req_operand equ 04105H   ; main's req_operand
p0_coord_first equ 0579CH   ; main's coord_first
p0_parse_coord equ 057ABH   ; main's parse_coord
p0_gfx_mode_gate equ 05EA7H   ; main's gfx_mode_gate
p0_gfx_attr_fg equ 05EC8H   ; main's gfx_attr_fg
p0_gfx_eval_int16 equ 05EB0H   ; main's gfx_eval_int16
p0_stmt_must_end equ 051B5H   ; main's stmt_must_end
p0_eval equ 04924H   ; main's eval
p0_str_eval_desc equ 04934H   ; main's str_eval_desc
p0_stk_room equ 03E6DH   ; main's stk_room
