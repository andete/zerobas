#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 2 (2026-12-03): H.DSKF end to end, MS-BASIC's way, on both hosts.
zerobas (basic/expr.asm ev_ff_dskf): a deferred argument error (FPERR, zerobas's own cell) answers 0 without the hook
(D-DSKFSLOW's rule, moved out of the handler -- FPERR is junk on an MS host); else DAC := 0, DAC+2 := the drive,
VALTYP 2, `call dskf_hook` (`call H_DSKF / jp gb_illegal`: MS-BASIC's shape, so the handler's drop of the CALLF frame
+ 1 word lands back after it), DE := DAC+2.
disk ROM: hk_dskf takes the drive from DAC+2, answers 5 / 62 through hk_err_exit (E := A, CALBAS into ERROR $406F;
ERROR resets the stack), the count to DAC+2 with DAC+0..1 := 0 and VALTYP 2, and leaves by hk_fn_exit (drop 3 / 7 + 1
words by this ROM's slot, then RDPRIM $F380 puts page 1 back on BASIC and returns into its evaluator).
Room: scratchpad/carve_fb2.py. Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


K = "disk/kernel.asm"
# the function exit, in front of the $4E4B pin
edit(K, """get_rr:
                ld      l, (ix+33)
                ld      h, (ix+34)
                ret
                ds      $4E4B - $, $00""", """get_rr:
                ld      l, (ix+33)
                ld      h, (ix+34)
                ret
; hk_fn_exit -- D-FOREIGNBASIC step 2 (2026-12-03): a FUNCTION hook's exit under any BASIC. The result is in DAC typed
; by VALTYP; SP = the handler's entry SP. Drops the CALLF frame -- 3 words, 7 when this ROM's slot is expanded: the
; references' (scratchpad/AE_xcallf.out), and C-BIOS's since D-CALSLTSTACK -- and BASIC's own `call` word (MS-BASIC's,
; measured: scratchpad/AE_fbdskf_all.out), then RDPRIM ($F380, page-3 RAM on every BIOS: `out ($A8),a / ld e,(hl) /
; ld a,d / out ($A8),a / ret`) puts page 1 back on BASIC (slot 0) and its `ret` lands in BASIC's evaluator.
hk_fn_exit:
                ld      hl, 8               ; 3 CALLF words + BASIC's
                ld      a, (HOOK_SLOT)
                rla                         ; Cy = this ROM's slot is expanded
                jr      nc, hfx_drop
                ld      l, 16               ; 7 + 1
hfx_drop:
                add     hl, sp
                ld      sp, hl
                in      a, ($A8)
                and     $F3                 ; page 1 := slot 0, BASIC's
                ld      d, a                ; RDPRIM writes A, then D: both the same
                jp      $F380               ; RDPRIM -> BASIC
                ds      $4E4B - $, $00""")
# hk_dskf, rewritten
old_start = "hk_dskf:\n"
p = os.path.join(REPO, K)
s = open(p).read()
i = s.index(old_start)
j = s.index("                jp      hk_claim_status     ; DISKOP_STATUS := A, CF=1 (the same body)\n", i)
j = j + len("                jp      hk_claim_status     ; DISKOP_STATUS := A, CF=1 (the same body)\n")
if s.count(old_start) != 1:
    sys.exit("REFUSED hk_dskf anchor")
new_body = """hk_dskf:
                ; 🏗️ D-FOREIGNBASIC step 2 (2026-12-03): MS-BASIC's convention, on any BASIC -- the drive comes
                ; EVALUATED in DAC+2 (VALTYP 2; measured on the VG-8020: scratchpad/AE_fbhook1.out), the count goes
                ; back there, errors through ERROR. (D-DSKFSLOW's deferred-error skip moved to zerobas's caller:
                ; FPERR is zerobas's own cell.)
                ei                          ; D-HOOKDI: the hook arrives DI (CALSLT);
                                            ; the FAT walk below reads sectors
                ld      de, (FAC + 2)       ; DAC+2: the drive
                ; 🔴 D-DSKFRANGE (2026-09-29): A BYTE FIRST, THEN A DRIVE. On the
                ; CF-3300 `DSKF(-1)` / `DSKF(256)` are 5 and `DSKF(9)` is 62
                ; (scratchpad/t6enum_b3.out); this read 62 for all three.
                ld      a, d
                or      a
                ld      a, 5                ; (flags kept) not a byte -> 5
                jr      nz, hk_err_exit
                ld      a, e
                cp      3                   ; 0..2 accepted, 3+ refused
                ld      a, 62               ; (flags kept) no such drive -> 62
                jr      nc, hk_err_exit
                ld      a, e                ; D-DSKIB: the drive DSKF named -- fat_mount's
                ld      (DK_FCB_DRV), a     ; drv_select prompts for B: (2) or back to A:
                call    fat_count_free      ; DE = free clusters (D-DSKFLOCAL)
                ld      (FAC + 2), de       ; the answer: an integer in DAC, as BASIC reads it
                ld      hl, 0
                ld      (FAC), hl
                ld      a, 2
                ld      (FACTYP), a         ; VALTYP 2
                jp      hk_fn_exit
; hk_err_exit -- D-FOREIGNBASIC step 2: an error from a hook handler under any BASIC, A = the code: E := it and
; CALBAS ($0159) into ERROR ($406F, MS-BASIC's published entry; zerobas's since step 1b). ERROR resets the stack, so
; the frames above are let go. Measured: scratchpad/AE_fbkill_err.out, AE_fbkill_err_zb.out.
hk_err_exit:
                ld      e, a
                ld      ix, $406F
                jp      $0159               ; CALBAS
"""
s = s[:i] + new_body + s[j:]
open(p, "w").write(s)
# zerobas's caller
edit("basic/expr.asm", """                ld      (FAC),de            ; the drive argument
                push    ix
                push    iy
                ld      hl,H_DSKF
                call    chan_gate           ; no disk ROM -> Illegal function call
                pop     iy
                pop     ix""", """                ; 🏗️ D-FOREIGNBASIC step 2 (2026-12-03): H.DSKF IS CALLED AS MS-BASIC CALLS IT, so one disk ROM
                ; serves both BASICs: the drive EVALUATED in DAC+2 with VALTYP 2, the answer back in DAC
                ; (measured on the VG-8020: scratchpad/AE_fbhook1.out), and from a routine whose `call` word the
                ; handler drops (dskf_hook). D-DSKFSLOW: a deferred argument error counts nothing and calls no hook.
                ld      a,(FPERR)
                or      a
                jr      nz,edf_zero
                ld      (FAC+2),de          ; DAC+2 := the drive
                ld      hl,0
                ld      (FAC),hl
                call    set_factyp2         ; VALTYP 2
                push    ix
                push    iy
                call    dskf_hook           ; the handler returns past it, the count in DAC
                pop     iy
                pop     ix
                ld      de,(FAC+2)          ; DE = free cluster count
                ret
edf_zero:
                ld      de,0
                ret
dskf_hook:
                call    H_DSKF              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      gb_illegal          ; no disk ROM -> Illegal function call""")
edit("basic/expr.asm", """                ld      a,(DISKOP_STATUS)
                or      a
                jp      nz,raise_error
ev_dskf_ok:
                ld      de,(FAC)            ; DE = free cluster count
                ret
ev_ff_cvs:""", """ev_ff_cvs:""")
print("edited")
