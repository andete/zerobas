; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; aliases-early.inc -- label ALIASES that must be defined before any use.
; ===========================================================================
; Clean-room: own code. The `equ` lines here were moved verbatim from the files each
; comment names; nothing here is derived from a disassembly or byte-copy of any
; reference ROM. Basis: basic/PROVENANCE.md.
; ===========================================================================
; pasmo 0.5.3 (the Debian / Ubuntu version) assembles in two passes and evaluates
; an alias `X equ lbl` in pass 1, before `lbl` exists, so it is 0 then. In pass 2
; every use of X above its equ line still reads that 0, and 0.5.3 silently built a
; main ROM with 13 jump and pointer operands of $0000. pasmo 0.5.5 resolves it. So these aliases are included
; right after sysvars.inc, above every use. (Plain forward references to labels are
; fine on both versions; only an alias of a label defined later bites.)
; A new alias used above its own definition needs the same treatment; the CI build
; with pasmo 0.5.3, checked against the committed images, catches one that does not.
; Each comment names the file the alias came from.
; ===========================================================================
err_illegal_fn  equ     err_illegal_fn_arr
                                ; (from basic/interp.asm)
err_subrom_absent equ   err_illegal_fn  ; shares interp.asm's identical "illegal
                                ; (from basic/subromcall.asm)
flt_int_result  equ     evsgn_settype
                                ; (from basic/float.asm)
inpc_synpop     equ     ex_let_err
                                ; (from basic/input.asm)
vlf_unset_int   equ     vptr_none
                                ; (from basic/vars.asm)
; (rn_in, `equ in_msg`, is not here: RENUM's report loop in sub/pgmedit.asm
; imports in_msg itself, as p0_rn_in.)
; (eoi_err5, ON INTERVAL=0's ERR 5, is not here either: basic/trapstmt.asm,
; once sub2/trapstmt.asm, jumps to gb_illegal itself.)
; `jp stmt_error`, which prints and aborts the RUN, so an `ON ERROR GOTO` program
; would never see it. The reference raises a trappable ERR 2 for every malformed
; trap statement (VG-8020-measured for `ON STRIG` and `ON STRIG GOTO`,
; spec-traps-t2-strig.md §1.3, cases S6/S7). An ALIAS of play.asm's
; byte-identical pl_syntax; un-alias it for a distinct face and nothing moves.
trap_syntax     equ     pl_syntax   ; ERR 2 (malformed trap statement)
                                ; (from basic/program.asm; basic/trapstmt.asm and
                                ; interp.asm use it above program.asm)
fchk_ifc        equ     gb_illegal  ; ERR 5 (err_msgtab[5])
                                ; (from basic/files.asm)
ex_donothing    equ     gb_illegal
                                ; (from basic/interp.asm)
ev_f_attr       equ     gb_illegal
                                ; (from basic/interp.asm)
elg_syntax      equ     pl_syntax   ; ERR 2 (bad LINE form)
                                ; (from basic/graphics.asm)
ep_syntax       equ     pl_syntax   ; ERR 2 (a 4th PAINT argument)
                                ; (from basic/graphics.asm)
gfx_syntax      equ     pl_syntax   ; ERR 2 (malformed SPRITE statement)
                                ; (from basic/graphics.asm)
exp_pos_syn     equ     pl_syntax           ; ERR 2 syntax error
                                ; (from basic/print.asm)
gfx_err5        equ     gb_illegal  ; ERR 5 (PSET/PRESET in SCREEN 0/1)
                                ; (from basic/graphics.asm)
gfx_absent      equ     gfx_err5
                                ; (from basic/graphics.asm)
pl_absent       equ     gb_illegal  ; defensive: merged ROM always ships the tenant
                                ; (from basic/play.asm)
pu_ifc          equ     gb_illegal
                                ; (from basic/printusing.asm)
snd_illegal     equ     gb_illegal  ; ERR 5 (register out of 0..13)
                                ; (from basic/sound.asm)
; (strig_illegal, STRIG(n) / KEY(n)'s ERR 5, is not here either.)
