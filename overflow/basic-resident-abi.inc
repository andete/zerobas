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

fp_add equ 03671H
fp_sub equ 03667H
fp_mul equ 037AAH
mul_digits equ 037E9H
fp_div equ 03884H
de_x10 equ 0345CH
fp_cmp equ 03922H
fp_trunc equ 03946H
dad_norm equ 03713H
domain_convert_core equ 033FCH
neg_de equ 032B3H
dop_round equ 036C3H
raf_zero_ok equ 033EDH
zero_fill equ 032E3H
dbl_int equ 03496H
dbl_uint equ 034A5H
dac_dbl equ 03489H
dac_sng equ 034F4H
flt_to_int16 equ 032BBH
raise_now equ 01A72H
raise_now8 equ 01A6CH
err_illegal equ 01A56H
err_syntax equ 01A59H
err_missop equ 01A68H
ovf_isr_main equ 00B18H

; --- page-0 call-back (p0cb) targets: zerobas-overflow's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00194H   ; main's chrgtr
p0_stmt_ret equ 04177H   ; main's stmt_ret
p0_ex_key_stmt equ 06FD4H   ; main's ex_key_stmt
p0_str_arg equ 071B0H   ; main's str_arg
p0_eval_byte_arg equ 043E0H   ; main's eval_byte_arg
p0_cas_sel equ 05BF1H   ; main's cas_sel
p0_key_list equ 05AB0H   ; main's key_list
p0_req_operand equ 040FFH   ; main's req_operand
p0_coord_first equ 0579CH   ; main's coord_first
p0_parse_coord equ 057ABH   ; main's parse_coord
p0_gfx_mode_gate equ 05EA7H   ; main's gfx_mode_gate
p0_gfx_attr_fg equ 05EC8H   ; main's gfx_attr_fg
p0_gfx_eval_int16 equ 05EB0H   ; main's gfx_eval_int16
p0_stmt_must_end equ 051B5H   ; main's stmt_must_end
p0_eval equ 0490AH   ; main's eval
p0_str_eval_desc equ 04916H   ; main's str_eval_desc
p0_stk_room equ 03E64H   ; main's stk_room
