; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; arrays.asm -- the sub ROM's view of the variables. Main makes and changes them (basic/varfind.asm,
; basic/files.asm); DEF FN looks a definition and its formals up here, and the string collector walks them
; (sub/strheap.asm). The layout is in docs/concepts/variables.md.
; CLEAN-ROOM: own-design (basic/PROVENANCE.md); the search is main's own source, assembled a second time.

; fn_find: BC = the name, A = the type -> CF and HL = the running FN call's formal, or no carry and
; HL = the end of its formals. Keeps BC. Clobbers A, DE.
fn_find:
                ld      hl,FN_PAREA
                ld      (ARY_TYPE),a
                ld      a,(FN_FEND)
                ld      e,a
                ld      d,h                 ; the area never crosses a page
                jr      vt_find
; scalar_find: the same over the simple variables; no FN formal is looked at.
scalar_find:
                ld      (ARY_TYPE),a
                ld      hl,(VARTAB)
                ld      de,(ARYTAB)
                include "basic/varwalk.inc"
