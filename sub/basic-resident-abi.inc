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

fp_add equ 035B4H
fp_sub equ 03653H
fp_mul equ 03682H
fp_div equ 036FFH
fp_cmp equ 037BFH
dig15_iszero equ 0330CH
arga_pack_fac equ 034F7H
widen_fac_to equ 038F5H
widen_uint_to equ 03B92H
flt_to_int16 equ 032B9H
vars_reset equ 03D38H
penderr_set equ 02C32H
flt_fmt equ 031ECH
rl_vpeek equ 00B9AH
rl_vpoke equ 00BA5H
rl_vaddr equ 00BB2H
rl_lastrow equ 00BD9H
st_go equ 001F0H
sub_isr_main equ 00B95H
scan_isbd equ 03F5BH
crt_rows equ 03460H
crt_cp equ 0346AH

; --- page-0 call-back (p0cb) targets: zerobas-sub's p0cb / p1cb reach these through CLPRIM, never by absolute address ---
p0_chrgtr equ 00168H   ; main's chrgtr
p0_outdo equ 0017AH   ; main's outdo
p0_bp_ret equ 069E6H   ; main's bp_ret
p0_skip_spaces equ 04271H   ; main's skip_spaces
p0_exec_stmt equ 04177H   ; main's exec_stmt
p0_gb_illegal equ 044D3H   ; main's gb_illegal
p0_eval_addr equ 06598H   ; main's eval_addr
p0_ztrap_entry equ 05BFAH   ; main's ztrap_entry
p0_skip_comma equ 04144H   ; main's skip_comma
p0_ex_key_stmt equ 07177H   ; main's ex_key_stmt
p0_stmt_error equ 04288H   ; main's stmt_error
p0_raise_error equ 042A8H   ; main's raise_error
p0_pdf_badname equ 02BC2H   ; main's pdf_badname
p0_oo_fail_bfn equ 0693AH   ; main's oo_fail_bfn
p0_dpl_dio equ 0683EH   ; main's dpl_dio
p0_dpl_direct equ 06839H   ; main's dpl_direct
p0_loc_missing equ 061D8H   ; main's loc_missing
p0_clr_wipe equ 05394H   ; main's clr_wipe
p0_end_line_end equ 07053H   ; main's end_line_end
p0_disk_error equ 07444H   ; main's disk_error
p0_load_error equ 066DCH   ; main's load_error
p0_dev_lpt equ 073A7H   ; main's dev_lpt
p0_dev_crt equ 06D0FH   ; main's dev_crt
p0_dev_grp equ 06D14H   ; main's dev_grp
p0_dev_cas equ 069F2H   ; main's dev_cas
p0_fname_expr equ 06D20H   ; main's fname_expr
p0_dev_cmp equ 06CF6H   ; main's dev_cmp
p0_nodisk_dev equ 02C15H   ; main's nodisk_dev
p0_pdfcb_resume equ 06D19H   ; main's pdfcb_resume
p0_skipsp_test equ 02CCBH   ; main's skipsp_test
p0_upcase equ 0414AH   ; main's upcase
p0_eval equ 04A89H   ; main's eval
p0_eval_byte_arg equ 044C1H   ; main's eval_byte_arg
p0_stmt_bare_end equ 04278H   ; main's stmt_bare_end
p0_mxf_require_end equ 03ED5H   ; main's mxf_require_end
p0_ms_open equ 06D45H   ; main's ms_open
p0_fch_check_d equ 06F78H   ; main's fch_check_d
p0_fch_check_nz equ 06F89H   ; main's fch_check_nz
p0_fch_modes_ptr equ 04C5BH   ; main's fch_modes_ptr
p0_fch_ctx_addr equ 06F08H   ; main's fch_ctx_addr
p0_fch_do_close_ch equ 06F93H   ; main's fch_do_close_ch
p0_fch_close_all equ 06FD4H   ; main's fch_close_all
p0_fatprim_op equ 0632AH   ; main's fatprim_op
p0_cas_capture_cut equ 03EF9H   ; main's cas_capture_cut
p0_cas_open_match equ 06758H   ; main's cas_open_match
p0_cas_bufp_set equ 06767H   ; main's cas_bufp_set
p0_cas_ascii_setup equ 067D3H   ; main's cas_ascii_setup
p0_cas_write_ea_header equ 068A2H   ; main's cas_write_ea_header
p0_cas_ascii_drive equ 067DAH   ; main's cas_ascii_drive
p0_ms_load_open equ 06D7FH   ; main's ms_load_open
p0_ms_close0 equ 051D8H   ; main's ms_close0
p0_ms_save_open equ 06D8DH   ; main's ms_save_open
p0_ms_save_tok equ 05DB2H   ; main's ms_save_tok
p0_ms_bsave equ 051ECH   ; main's ms_bsave
p0_ms_fname equ 06CBCH   ; main's ms_fname
p0_ms_fname_merg equ 06CB4H   ; main's ms_fname_merg
p0_ms_fname_save equ 06CB7H   ; main's ms_fname_save
p0_ms_bload equ 051F1H   ; main's ms_bload
p0_dsk_ascii_drive equ 07038H   ; main's dsk_ascii_drive
p0_run_prog_top equ 06718H   ; main's run_prog_top
p0_disk_prog_load equ 0681AH   ; main's disk_prog_load
p0_sv_tenant equ 0692BH   ; main's sv_tenant
p0_bload_cont equ 06679H   ; main's bload_cont
p0_fch_park equ 03C8FH   ; main's fch_park
p0_list_all equ 06210H   ; main's list_all
p0_cas_ascii_finish equ 068C5H   ; main's cas_ascii_finish
p0_cas_capture_name equ 0672AH   ; main's cas_capture_name
p0_cas_name_cut equ 03EFCH   ; main's cas_name_cut
p0_req_comma equ 03022H   ; main's req_comma
p0_check_expr_errors equ 04389H   ; main's check_expr_errors
p0_key_drain equ 05AF3H   ; main's key_drain
p0_req_operand equ 04138H   ; main's req_operand
p0_eval_byte_checked equ 044B5H   ; main's eval_byte_checked
p0_spr_tenant equ 060C5H   ; main's spr_tenant
p0_key_repaint equ 05AD3H   ; main's key_repaint
p0_key_op equ 05AE5H   ; main's key_op
p0_cas_ascii_load equ 06792H   ; main's cas_ascii_load
p0_load_commit_prog equ 06772H   ; main's load_commit_prog
p0_dpl_err equ 06834H   ; main's dpl_err
p0_dpl_oom equ 06846H   ; main's dpl_oom
p0_print_msg equ 0763DH   ; main's print_msg
p0_err_verify equ 06785H   ; main's err_verify
p0_exa_loop equ 076B9H   ; main's exa_loop
p0_le_call_op equ 06E84H   ; main's le_call_op
p0_print_string equ 04534H   ; main's print_string
p0_list_num equ 0624AH   ; main's list_num
p0_print_in_hl equ 07613H   ; main's print_in_hl
p0_rn_undefined equ 001B2H   ; main's rn_undefined
