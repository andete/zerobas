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

fp_add equ 03837H
fp_sub equ 0382CH
fp_mul equ 0399CH
mul_digits equ 039F2H
fp_div equ 03A92H
fp_cmp equ 03B87H
fp_trunc equ 03BABH
dop_round equ 0388BH
raf_zero_ok equ 03425H
zero_fill equ 032FBH
dbl_int equ 03531H
dbl_uint equ 03540H
dac_dbl equ 03522H
dac_sng equ 0358CH
flt_to_int16 equ 032B9H
vars_reset equ 03CFAH
raise_now equ 02C09H
flt_fmt equ 03184H
rl_vpeek equ 00B9AH
rl_vpoke equ 00BA5H
rl_vaddr equ 00BB2H
rl_lastrow equ 00BD9H
st_go equ 001E3H
sub_isr_main equ 00B95H
var_find_typed equ 00BEFH
ary_find equ 00C89H
scan_isbd equ 03E76H
crt_rows equ 033FFH
crt_cp equ 03409H

; --- page-0 call-back (p0cb) targets: zerobas-sub's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00168H   ; main's chrgtr
p0_outdo equ 0017AH   ; main's outdo
p0_bp_ret equ 069E6H   ; main's bp_ret
p0_skip_spaces equ 0426BH   ; main's skip_spaces
p0_exec_stmt equ 04177H   ; main's exec_stmt
p0_gb_illegal equ 0449BH   ; main's gb_illegal
p0_eval_addr equ 064D9H   ; main's eval_addr
p0_ztrap_entry equ 05AD2H   ; main's ztrap_entry
p0_skip_comma equ 04144H   ; main's skip_comma
p0_ex_key_stmt equ 07174H   ; main's ex_key_stmt
p0_stmt_error equ 04282H   ; main's stmt_error
p0_raise_error equ 04291H   ; main's raise_error
p0_pdf_badname equ 02BADH   ; main's pdf_badname
p0_oo_fail_bfn equ 0693AH   ; main's oo_fail_bfn
p0_dpl_dio equ 0683EH   ; main's dpl_dio
p0_dpl_direct equ 06839H   ; main's dpl_direct
p0_loc_missing equ 061B6H   ; main's loc_missing
p0_clr_wipe equ 0536FH   ; main's clr_wipe
p0_end_line_end equ 07050H   ; main's end_line_end
p0_disk_error equ 07444H   ; main's disk_error
p0_load_error equ 066E0H   ; main's load_error
p0_dev_lpt equ 07395H   ; main's dev_lpt
p0_dev_crt equ 06D0FH   ; main's dev_crt
p0_dev_grp equ 06D14H   ; main's dev_grp
p0_dev_cas equ 069EBH   ; main's dev_cas
p0_fname_expr equ 06D20H   ; main's fname_expr
p0_dev_cmp equ 06CF6H   ; main's dev_cmp
p0_nodisk_dev equ 02BE6H   ; main's nodisk_dev
p0_pdfcb_resume equ 06D19H   ; main's pdfcb_resume
p0_skipsp_test equ 02C94H   ; main's skipsp_test
p0_upcase equ 0414AH   ; main's upcase
p0_eval equ 049CBH   ; main's eval
p0_raise_now equ 02C09H   ; main's raise_now
p0_eval_byte_arg equ 04489H   ; main's eval_byte_arg
p0_stmt_bare_end equ 04272H   ; main's stmt_bare_end
p0_mxf_require_end equ 03E06H   ; main's mxf_require_end
p0_ms_open equ 06D42H   ; main's ms_open
p0_fch_check_d equ 06F78H   ; main's fch_check_d
p0_fch_check_nz equ 06F86H   ; main's fch_check_nz
p0_fch_modes_ptr equ 04C06H   ; main's fch_modes_ptr
p0_fch_ctx_addr equ 06F08H   ; main's fch_ctx_addr
p0_fch_do_close_ch equ 06F90H   ; main's fch_do_close_ch
p0_fch_close_all equ 06FD1H   ; main's fch_close_all
p0_fatprim_op equ 06305H   ; main's fatprim_op
p0_cas_capture_cut equ 03E2AH   ; main's cas_capture_cut
p0_cas_open_match equ 0675CH   ; main's cas_open_match
p0_cas_bufp_set equ 0676BH   ; main's cas_bufp_set
p0_cas_ascii_setup equ 067D3H   ; main's cas_ascii_setup
p0_cas_write_ea_header equ 068A2H   ; main's cas_write_ea_header
p0_cas_ascii_drive equ 067DAH   ; main's cas_ascii_drive
p0_ms_load_open equ 06D7CH   ; main's ms_load_open
p0_ms_close0 equ 051B2H   ; main's ms_close0
p0_ms_save_open equ 06D8AH   ; main's ms_save_open
p0_ms_save_tok equ 05C8AH   ; main's ms_save_tok
p0_ms_bsave equ 051C6H   ; main's ms_bsave
p0_ms_fname equ 06CB6H   ; main's ms_fname
p0_ms_fname_merg equ 06CAEH   ; main's ms_fname_merg
p0_ms_fname_save equ 06CB1H   ; main's ms_fname_save
p0_ms_bload equ 051CBH   ; main's ms_bload
p0_dsk_ascii_drive equ 07035H   ; main's dsk_ascii_drive
p0_run_prog_top equ 0671CH   ; main's run_prog_top
p0_disk_prog_load equ 0681AH   ; main's disk_prog_load
p0_sv_tenant equ 0692BH   ; main's sv_tenant
p0_bload_cont equ 0667DH   ; main's bload_cont
p0_fch_park equ 03C56H   ; main's fch_park
p0_list_all equ 061EEH   ; main's list_all
p0_cas_ascii_finish equ 068C5H   ; main's cas_ascii_finish
p0_cas_capture_name equ 0672EH   ; main's cas_capture_name
p0_cas_name_cut equ 03E2DH   ; main's cas_name_cut
p0_req_comma equ 0301AH   ; main's req_comma
p0_key_drain equ 059D2H   ; main's key_drain
p0_req_operand equ 04138H   ; main's req_operand
p0_eval_byte_checked equ 0447DH   ; main's eval_byte_checked
p0_spr_tenant equ 060ACH   ; main's spr_tenant
p0_key_repaint equ 059B2H   ; main's key_repaint
p0_key_op equ 059C4H   ; main's key_op
p0_cas_ascii_load equ 06789H   ; main's cas_ascii_load
p0_load_commit_prog equ 06776H   ; main's load_commit_prog
p0_dpl_oom equ 06846H   ; main's dpl_oom
p0_exa_loop equ 076B9H   ; main's exa_loop
p0_le_call_op equ 06E84H   ; main's le_call_op
p0_print_string equ 044F9H   ; main's print_string
p0_list_num equ 06228H   ; main's list_num
p0_print_in_hl equ 07613H   ; main's print_in_hl
p0_rn_undefined equ 001A5H   ; main's rn_undefined
