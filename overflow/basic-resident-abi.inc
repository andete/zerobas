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

fp_add equ 037E8H
fp_sub equ 037DDH
fp_mul equ 03943H
mul_digits equ 03999H
fp_div equ 03A39H
fp_cmp equ 03B2EH
fp_trunc equ 03B52H
dop_round equ 0383CH
raf_zero_ok equ 0340DH
zero_fill equ 032FBH
dbl_int equ 03510H
dbl_uint equ 0351FH
dac_dbl equ 03501H
dac_sng equ 03577H
flt_to_int16 equ 032B9H
vars_reset equ 03D0DH
raise_now equ 01A67H
flt_fmt equ 031B3H
rl_vpeek equ 00B1DH
rl_vpoke equ 00B28H
rl_vaddr equ 00B35H
rl_lastrow equ 00B5CH
ovf_isr_main equ 00B18H
crt_rows equ 033E9H
crt_cp equ 033F3H

; --- page-0 call-back (p0cb) targets: zerobas-overflow's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00194H   ; main's chrgtr
p0_outdo equ 001B4H   ; main's outdo
p0_bp_ret equ 0696FH   ; main's bp_ret
p0_skip_spaces equ 04263H   ; main's skip_spaces
p0_exec_stmt equ 04177H   ; main's exec_stmt
p0_gb_illegal equ 04488H   ; main's gb_illegal
p0_eval_addr equ 063E1H   ; main's eval_addr
p0_skip_comma equ 0412FH   ; main's skip_comma
p0_ex_key_stmt equ 07074H   ; main's ex_key_stmt
p0_stmt_error equ 0427AH   ; main's stmt_error
p0_raise_error equ 04282H   ; main's raise_error
p0_pdf_badname equ 02BA0H   ; main's pdf_badname
p0_oo_fail_bfn equ 068CFH   ; main's oo_fail_bfn
p0_dpl_dio equ 0681AH   ; main's dpl_dio
p0_loc_missing equ 07E3CH   ; main's loc_missing
p0_maxf_set equ 03EABH   ; main's maxf_set
p0_clr_wipe equ 05366H   ; main's clr_wipe
p0_end_line_end equ 06FADH   ; main's end_line_end
p0_str_arg equ 071BDH   ; main's str_arg
p0_cas_name equ 06681H   ; main's cas_name
p0_skipsp_test equ 02C3FH   ; main's skipsp_test
p0_upcase equ 04135H   ; main's upcase
p0_raise_now equ 01A67H   ; main's raise_now
p0_eval_byte_arg equ 0446AH   ; main's eval_byte_arg
p0_stmt_bare_end equ 04274H   ; main's stmt_bare_end
p0_mxf_require_end equ 03DFCH   ; main's mxf_require_end
p0_fch_check_nz equ 06F3DH   ; main's fch_check_nz
p0_ms_blk equ 06C52H   ; main's ms_blk
p0_fch_do_close_ch equ 06F47H   ; main's fch_do_close_ch
p0_fch_close_all equ 06F7FH   ; main's fch_close_all
p0_hrunc_stke equ 06929H   ; main's hrunc_stke
p0_cas_open_match equ 0669FH   ; main's cas_open_match
p0_cas_write_ea_header equ 06849H   ; main's cas_write_ea_header
p0_run_prog equ 07618H   ; main's run_prog
p0_sv_tenant equ 068C0H   ; main's sv_tenant
p0_bload_cont equ 06642H   ; main's bload_cont
p0_list_all equ 060F1H   ; main's list_all
p0_cas_ascii_finish equ 06869H   ; main's cas_ascii_finish
p0_req_comma equ 0301DH   ; main's req_comma
p0_key_list equ 05A99H   ; main's key_list
p0_req_operand equ 04123H   ; main's req_operand
p0_eval_byte_checked equ 04456H   ; main's eval_byte_checked
p0_load_commit_prog equ 066AAH   ; main's load_commit_prog
p0_dpl_oom equ 06822H   ; main's dpl_oom
p0_le_call_op equ 06E79H   ; main's le_call_op
p0_print_string equ 04514H   ; main's print_string
p0_list_num equ 0612BH   ; main's list_num
p0_print_in_hl equ 076A4H   ; main's print_in_hl
p0_rn_undefined equ 03E15H   ; main's rn_undefined
p0_coord_first equ 0579CH   ; main's coord_first
p0_parse_coord equ 057ABH   ; main's parse_coord
p0_gfx_mode_gate equ 05EA7H   ; main's gfx_mode_gate
p0_gfx_attr_fg equ 05ECCH   ; main's gfx_attr_fg
p0_gfx_eval_int16 equ 05EB0H   ; main's gfx_eval_int16
p0_end_or_syntax equ 07E34H   ; main's end_or_syntax
p0_eval equ 049B3H   ; main's eval
p0_str_eval_desc equ 049DDH   ; main's str_eval_desc
p0_stk_room equ 03E30H   ; main's stk_room
