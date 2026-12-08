; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; varfind.asm -- var_find_typed's fast walk, var_alloc_or_find, and getypr (the
; published BIOS GETYPR entry). The contract is the one in
; basic/vars.asm's header: BC = key (name0, name1), A = type -> CF set + HL = the
; entry, CF clear = not found (HL undefined). Clobbers A, D, E, H, L.
; LAST in the low region, after every low-region pin (basic/main.asm), so no label moves.
; CLEAN-ROOM: own-design (basic/PROVENANCE.md) -- a read-only copy of zerobas's own
; scalar-chain walk (sub/arrays.asm scv_find); no reference byte read.

; The walk runs here when no FN call is live: a scalar read through the sub ROM cost a ~370 T
; walk plus ~1500 T of crossing, three of them in `GOSUB 100` / `H(M)=H(M)+1:RETURN`
; (scratchpad/trapcost_prof4.out). Read-only, so the copy cannot disagree with the tenant's:
; same region [PRGEND+2, ARYTAB), same key (name0, name1, type), stride 3 + elsize_from_type
; (a string's is 3). While an FN call is live (FN_FEND past FN_PAREA's low byte,
; fn_shadow_find's own fast test) a formal may shadow the name, so that case takes the tenant.
var_find_typed:
                ld      d,a                 ; D = the type
                ld      a,(FN_FEND)
                cp      low FN_PAREA
                ld      a,d
                jp      nz,vft_engine       ; an FN call is live: the tenant (vars.asm)
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = the scalar region's base
vft_lp:
                ld      a,(ARYTAB+1)
                cp      h
                jr      nz,vft_go
                ld      a,(ARYTAB)
                cp      l
                ret     z                   ; HL == ARYTAB: not found, CF clear
vft_go:
                ld      a,(hl)              ; name0
                inc     hl
                cp      b
                ld      a,(hl)              ; name1 (`ld` keeps the flags)
                inc     hl
                ld      e,(hl)              ; type
                jr      nz,vft_skip
                cp      c
                jr      nz,vft_skip
                ld      a,e
                cp      d
                jr      nz,vft_skip
                dec     hl
                dec     hl                  ; HL = the entry
                scf
                ret
vft_skip:
                ld      a,e
                cp      1
                jr      nz,vft_num
                ld      a,3                 ; a string's [len][ptr]
vft_num:
                inc     a                   ; HL is at +2: elsize + 1 more
                add     a,l
                ld      l,a
                jr      nc,vft_lp
                inc     h
                jr      vft_lp

; Round 3: var_alloc_or_find (contract in basic/vars.asm) asks the walk above first. An entry that
; exists is what op 5 (aeng_scalar_alloc -> scv_alloc -> scv_find, sub/arrays.asm) returns too,
; shadow included, since the walk hands a live FN call to the same scv_find; only a miss
; pays the tenant's find-or-insert. `A=I+7` is stored through the sub ROM once per pass.
var_alloc_or_find:
                push    af                  ; the type, for the tenant on a miss
                call    var_find_typed      ; BC kept; CF + HL = the entry
                jr      nc,vaof_miss
                pop     af
                scf
                ret
vaof_miss:
                pop     af
                jp      vaof_engine

; getypr -- RST 28h, the published MSX BIOS GETYPR: the type of the value in DAC (VALTYP,
; $F663 = FACTYP) in the FLAGS: integer M, string Z, single PO, double NC. Measured on the VG-8020 and CF-3300
; alike through a USR routine (scratchpad/getypr_probe.py -> getypr_run.out): F = $AD / $01 / $04
; for an integer / single / double, which the classic `cp 8 / sub 3 / or a / scf` below gives;
; C-BIOS's $0028 gave $42 / $02 / $02.
getypr:
                ld      a,(FACTYP)
                cp      8
                jr      nc,gty_dbl          ; a double: NC
                sub     3                   ; 2 -> $FF (M), 3 -> 0 (Z), 4 -> 1 (PO)
                or      a
                scf
                ret
gty_dbl:
                sub     3
                or      a                   ; 8 -> 5 (PE), NC
                ret

