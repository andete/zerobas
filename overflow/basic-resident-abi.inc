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

fp_add equ 037A3H
fp_sub equ 03798H
fp_mul equ 038FEH
mul_digits equ 03954H
fp_div equ 039F4H
fp_cmp equ 03AE9H
fp_trunc equ 03B0DH
dop_round equ 037F7H
raf_zero_ok equ 033EEH
zero_fill equ 032E6H
dbl_int equ 034F6H
dbl_uint equ 03505H
dac_dbl equ 034E2H
dac_sng equ 03560H
flt_to_int16 equ 032BBH
raise_now equ 01A53H
ovf_isr_main equ 00B18H

; --- page-0 call-back (p0cb) targets: zerobas-overflow's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00194H   ; main's chrgtr
p0_outdo equ 001B4H   ; main's outdo
p0_bp_ret equ 06938H   ; main's bp_ret
p0_skip_spaces equ 04256H   ; main's skip_spaces
p0_stmt_ret equ 04177H   ; main's stmt_ret
p0_gb_illegal equ 0444AH   ; main's gb_illegal
p0_eval_addr equ 06455H   ; main's eval_addr
p0_skip_comma equ 0410BH   ; main's skip_comma
p0_ex_key_stmt equ 0705BH   ; main's ex_key_stmt
p0_stmt_error equ 04267H   ; main's stmt_error
p0_raise_error equ 0426FH   ; main's raise_error
p0_pdf_badname equ 02B8AH   ; main's pdf_badname
p0_oo_fail_bfn equ 068CFH   ; main's oo_fail_bfn
p0_dpl_dio equ 0681AH   ; main's dpl_dio
p0_loc_missing equ 07EBBH   ; main's loc_missing
p0_maxf_set equ 02D9DH   ; main's maxf_set
p0_clr_wipe equ 05331H   ; main's clr_wipe
p0_end_line_end equ 06F9EH   ; main's end_line_end
p0_str_arg equ 071B0H   ; main's str_arg
p0_cas_name equ 06676H   ; main's cas_name
p0_skipsp_test equ 02C33H   ; main's skipsp_test
p0_upcase equ 04111H   ; main's upcase
p0_raise_now equ 01A53H   ; main's raise_now
p0_eval_byte_arg equ 0442CH   ; main's eval_byte_arg
p0_fch_check_nz equ 06F3DH   ; main's fch_check_nz
p0_ms_blk equ 06C52H   ; main's ms_blk
p0_fch_do_close_ch equ 06F47H   ; main's fch_do_close_ch
p0_cas_open_match equ 06694H   ; main's cas_open_match
p0_cas_write_ea_header equ 06849H   ; main's cas_write_ea_header
p0_run_prog equ 075FCH   ; main's run_prog
p0_sv_tenant equ 068C0H   ; main's sv_tenant
p0_bload_cont equ 06642H   ; main's bload_cont
p0_list_all equ 060B0H   ; main's list_all
p0_cas_ascii_finish equ 06869H   ; main's cas_ascii_finish
p0_key_list equ 05AB0H   ; main's key_list
p0_req_operand equ 04105H   ; main's req_operand
p0_load_commit_prog equ 0669FH   ; main's load_commit_prog
p0_dpl_oom equ 06822H   ; main's dpl_oom
p0_lines_to_numbers equ 04548H   ; main's lines_to_numbers
p0_coord_first equ 0579CH   ; main's coord_first
p0_parse_coord equ 057ABH   ; main's parse_coord
p0_gfx_mode_gate equ 05EA7H   ; main's gfx_mode_gate
p0_gfx_attr_fg equ 05ECCH   ; main's gfx_attr_fg
p0_gfx_eval_int16 equ 05EB0H   ; main's gfx_eval_int16
p0_stmt_must_end equ 051B5H   ; main's stmt_must_end
p0_eval equ 0498BH   ; main's eval
p0_str_eval_desc equ 049B5H   ; main's str_eval_desc
p0_stk_room equ 03F7BH   ; main's stk_room
