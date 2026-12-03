#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1c (2026-12-03): FRMEVL at its published address $4C64 (MSX2 TH ch.2): HL = the text in, the
value in DAC typed by VALTYP ($F663) and HL past the expression out -- the reference's shapes (Joost 2026-12-03: match
the reference at the interface): an integer at DAC+2 (DAC+0..1 = 0), VALTYP 2; a float the whole DAC (zerobas's FAC
is DAC, already BCD), VALTYP 4 / 8; a string's [len][address] descriptor's address at DAC+2, VALTYP 3. The same
marshalling USR's argument has had since D-ADDR29 (basic/usr.asm ev_usr). An instruction starts exactly at $4C64 in
eff_chain and the region in front of $4EF8 has exactly 5 B: a `jr` over the pinned `jp zb_frmevl`. zb_frmevl sits in
the $6CF3 pin's pad (basic/files.asm). Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


edit("basic/expr.asm", """                cp      PLUS_TOKEN          ; unary plus (D-UNARYPLUS)
                jr      z,ev_f_pos          ; just above ev_f, falls into it
                cp      '('""", """                cp      PLUS_TOKEN          ; unary plus (D-UNARYPLUS)
                jr      z,ev_f_pos          ; just above ev_f, falls into it
                jr      ec_paren            ; (over FRMEVL's pinned entry)
                ; D-FOREIGNBASIC step 1c (2026-12-03): FRMEVL, MS-BASIC's published expression evaluator (MSX2 TH
                ; ch.2), for code outside BASIC -- a Disk BASIC handler evaluates its arguments through it. zb_frmevl
                ; (basic/files.asm) hands back the reference's DAC / VALTYP shapes.
                ds      $4C64 - $, $00
frmevl_ent:     jp      zb_frmevl           ; $4C64
ec_paren:
                cp      '('""")
edit("basic/files.asm", """; zb_error -- ERROR ($406F, basic/interp.asm)""", """; zb_frmevl -- FRMEVL ($4C64, basic/expr.asm) for code outside BASIC: HL = the text in; out: HL past the expression,
; the value in DAC typed by VALTYP ($F663 = FACTYP) in the reference's shapes -- a string: DAC+2 = its [len][address]
; descriptor, VALTYP 3 (only when the string IS the expression: anything after it but an end -- `"A"="B"` -- is the
; numeric path from the start, as ev_usr does); a number: ev_logic's FACTYP, an integer at DAC+2 with DAC+0..1 = 0, a
; float already the whole DAC (FAC is DAC, BCD). IX kept. Clobbers A, BC, DE. (D-FOREIGNBASIC step 1c, 2026-12-03)
zb_frmevl:
                push    ix
                push    hl
                pop     ix
                push    ix                  ; the expression's start
                call    str_eval_ix         ; CF = a string, HL past it
                jr      nc,zf_num
                push    hl
                pop     ix
                call    ev_sp               ; A = the byte after it
                or      a
                jr      z,zf_str
                cp      ':'
                jr      z,zf_str
                cp      ','
                jr      z,zf_str
                cp      ')'
                jr      nz,zf_num           ; more: a comparison or the like -- the numeric way
zf_str:
                pop     af                  ; drop the start
                ld      de,(STRPTR)
                ld      (DAC+2),de          ; the descriptor's address
                ld      a,3
                ld      (FACTYP),a          ; VALTYP 3
                jr      zf_out
zf_num:
                pop     ix                  ; back to the start
                call    set_factyp2         ; as eval: ev_logic writes FACTYP only for a non-integer
                call    ev_logic            ; DE = the value, FACTYP its type
                call    factyp_is2          ; Z iff an integer
                jr      nz,zf_out           ; a float is already in DAC
                ld      hl,0
                ld      (DAC),hl
                ld      (DAC+2),de
zf_out:
                push    ix
                pop     hl                  ; HL past the expression
                pop     ix
                ret
; zb_error -- ERROR ($406F, basic/interp.asm)""")
print("edited")
