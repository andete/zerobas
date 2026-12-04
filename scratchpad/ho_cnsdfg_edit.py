#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1b, CURLIN and CNSDFG (2026-12-04): the work area at the first H.CRUN differs from the NMS 1200's
on the CF-2000 (scratchpad/AE_1b_cf2000_wa_*.out, AE_1b_cf2000_cellw_Philips_NMS_1200.out): the reference's hand-over
writes CURLIN := $FFFF (direct mode -- ours left the boot's 0, so an error read "in 0") and CNSDFG := $FF (the
function-key row shown -- MS-BASIC's start-up does not do it on this path). 9 B, in the room step 1a round 2 carved.
Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def rep(p, old, new):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    s = files[p]
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


rep("disk/kernel.asm", """                ret     z                   ; zerobas's main: back, as before
                ld      sp, (STKTOP)        ; the H.RUNC frames abandoned, as the references do
""", """                ret     z                   ; zerobas's main: back, as before
                dec     a                   ; A = $FF (the xor's 0)
                ld      (CNSDFG), a         ; the function-key row on, as the references (AE_1b_cf2000_wa_*.out)
                ld      l, a
                ld      h, a
                ld      (CURLIN), hl        ; $FFFF: direct mode -- else an error reads "in 0" (the CF-2000)
                ld      sp, (STKTOP)        ; the H.RUNC frames abandoned, as the references do
""")
rep("disk/equates.inc", """STKTOP          equ     $F674   ; PUBLISHED: top of BASIC's stack
""", """STKTOP          equ     $F674   ; PUBLISHED: top of BASIC's stack
CNSDFG          equ     $F3DE   ; PUBLISHED (MSX2 TH): the function-key row shown (non-zero)
CURLIN          equ     $F41C   ; PUBLISHED (MSX2 TH): the line being run, $FFFF in direct mode
""")
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
