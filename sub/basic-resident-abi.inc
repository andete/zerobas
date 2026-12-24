; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; GENERATED FILE -- do not hand-edit. Produced by
; tools/gen_resident_abi.py from build/basic-reloc.sym (Makefile rule);
; regenerated on every build so a page-0-low shift can never leave this
; sub-ROM calling stale addresses. docs/spec-basic-subrom-mathpack.md §4.
;
; Clean-room: every value below is an address inside THIS project's own
; main ROM, read out of our own build's symbol file. Nothing here is derived
; from a disassembly or byte-copy of any reference ROM.

fp_add equ 037E3H
fp_sub equ 037D8H
fp_mul equ 03948H
mul_digits equ 0399EH
fp_div equ 03A3EH
fp_cmp equ 03B33H
fp_trunc equ 03B57H
dop_round equ 03837H
raf_zero_ok equ 03423H
zero_fill equ 032FBH
dbl_int equ 03526H
dbl_uint equ 03535H
dac_dbl equ 03517H
dac_sng equ 03581H
flt_to_int16 equ 032B9H
vars_reset equ 03D8FH
raise_now equ 02C15H
flt_fmt equ 031B3H
rl_vpeek equ 00B9AH
rl_vpoke equ 00BA5H
rl_vaddr equ 00BB2H
rl_lastrow equ 00BD9H
st_go equ 001ECH
sub_isr_main equ 00B95H
var_find_typed equ 00BEFH
ary_find equ 00C89H
scan_isbd equ 03F0EH
crt_rows equ 033FFH
crt_cp equ 03409H

; --- page-0 call-back (p0cb) targets: zerobas-sub's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00168H   ; main's chrgtr
p0_outdo equ 00188H   ; main's outdo
p0_bp_ret equ 069D8H   ; main's bp_ret
p0_skip_spaces equ 04263H   ; main's skip_spaces
p0_exec_stmt equ 04177H   ; main's exec_stmt
p0_gb_illegal equ 044BFH   ; main's gb_illegal
p0_eval_addr equ 06504H   ; main's eval_addr
p0_ztrap_entry equ 05B96H   ; main's ztrap_entry
p0_skip_comma equ 04147H   ; main's skip_comma
p0_ex_key_stmt equ 0713AH   ; main's ex_key_stmt
p0_stmt_error equ 04284H   ; main's stmt_error
p0_raise_error equ 04293H   ; main's raise_error
p0_pdf_badname equ 02BB4H   ; main's pdf_badname
p0_oo_fail_bfn equ 06933H   ; main's oo_fail_bfn
p0_dpl_dio equ 06837H   ; main's dpl_dio
p0_dpl_direct equ 06832H   ; main's dpl_direct
p0_loc_missing equ 061B6H   ; main's loc_missing
p0_maxf_set equ 03F93H   ; main's maxf_set
p0_clr_wipe equ 05366H   ; main's clr_wipe
p0_end_line_end equ 07045H   ; main's end_line_end
p0_disk_error equ 0743FH   ; main's disk_error
p0_load_error equ 066DFH   ; main's load_error
p0_dev_lpt equ 07B31H   ; main's dev_lpt
p0_dev_crt equ 07B36H   ; main's dev_crt
p0_dev_grp equ 07B3BH   ; main's dev_grp
p0_dev_cas equ 069DDH   ; main's dev_cas
p0_fname_expr equ 06D16H   ; main's fname_expr
p0_dev_cmp equ 06CF6H   ; main's dev_cmp
p0_nodisk_dev equ 02BEDH   ; main's nodisk_dev
p0_pdfcb_resume equ 06D0FH   ; main's pdfcb_resume
p0_skipsp_test equ 02CB8H   ; main's skipsp_test
p0_upcase equ 0414DH   ; main's upcase
p0_raise_now equ 02C15H   ; main's raise_now
p0_eval_byte_arg equ 044A1H   ; main's eval_byte_arg
p0_stmt_bare_end equ 04274H   ; main's stmt_bare_end
p0_mxf_require_end equ 03E98H   ; main's mxf_require_end
p0_ms_open equ 06D38H   ; main's ms_open
p0_fch_check_nz equ 06F6EH   ; main's fch_check_nz
p0_fch_modes_ptr equ 04C26H   ; main's fch_modes_ptr
p0_fch_ctx_addr equ 03FB9H   ; main's fch_ctx_addr
p0_fch_do_close_ch equ 06F78H   ; main's fch_do_close_ch
p0_fch_close_all equ 06FC1H   ; main's fch_close_all
p0_fatprim_op equ 06330H   ; main's fatprim_op
p0_cas_capture_cut equ 03EBCH   ; main's cas_capture_cut
p0_cas_open_match equ 0675DH   ; main's cas_open_match
p0_cas_bufp_set equ 0676CH   ; main's cas_bufp_set
p0_cas_ascii_setup equ 067D3H   ; main's cas_ascii_setup
p0_cas_write_ea_header equ 0689BH   ; main's cas_write_ea_header
p0_cas_ascii_drive equ 067DAH   ; main's cas_ascii_drive
p0_ms_load_open equ 06D7BH   ; main's ms_load_open
p0_ms_close0 equ 051B4H   ; main's ms_close0
p0_ms_save_open equ 06D89H   ; main's ms_save_open
p0_ms_save_tok equ 05D4FH   ; main's ms_save_tok
p0_ms_bsave equ 051CDH   ; main's ms_bsave
p0_ms_fname equ 06CABH   ; main's ms_fname
p0_ms_fname_merg equ 06CA3H   ; main's ms_fname_merg
p0_ms_fname_save equ 06CA6H   ; main's ms_fname_save
p0_ms_bload equ 051D2H   ; main's ms_bload
p0_dsk_ascii_drive equ 0702AH   ; main's dsk_ascii_drive
p0_run_prog_top equ 0671DH   ; main's run_prog_top
p0_disk_prog_load equ 0681AH   ; main's disk_prog_load
p0_sv_tenant equ 06924H   ; main's sv_tenant
p0_bload_cont equ 0667DH   ; main's bload_cont
p0_fch_park equ 03CEBH   ; main's fch_park
p0_list_all equ 061EEH   ; main's list_all
p0_cas_ascii_finish equ 068BEH   ; main's cas_ascii_finish
p0_cas_capture_name equ 0672FH   ; main's cas_capture_name
p0_cas_name_cut equ 03EBFH   ; main's cas_name_cut
p0_req_comma equ 0301AH   ; main's req_comma
p0_key_drain equ 05AA9H   ; main's key_drain
p0_req_operand equ 0413BH   ; main's req_operand
p0_eval_byte_checked equ 0448DH   ; main's eval_byte_checked
p0_spr_tenant equ 060ACH   ; main's spr_tenant
p0_key_repaint equ 05A89H   ; main's key_repaint
p0_key_op equ 05A9BH   ; main's key_op
p0_cas_ascii_load equ 0678BH   ; main's cas_ascii_load
p0_load_commit_prog equ 06777H   ; main's load_commit_prog
p0_dpl_oom equ 0683FH   ; main's dpl_oom
p0_exa_loop equ 077E6H   ; main's exa_loop
p0_le_call_op equ 06E84H   ; main's le_call_op
p0_print_string equ 04517H   ; main's print_string
p0_list_num equ 06228H   ; main's list_num
p0_print_in_hl equ 07763H   ; main's print_in_hl
p0_rn_undefined equ 001AEH   ; main's rn_undefined
