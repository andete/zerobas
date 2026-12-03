#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1d (2026-12-03): FRESTR at its published address $67D0 (MSX2 TH ch.2): a Disk BASIC handler
frees the temporary string its argument arrived as -- DAC+2 = the descriptor, VALTYP 3 -- and gets HL = the
descriptor back (measured on the VG-8020: without it a 500-pass CVI(A$+"") loop dies "String formula too complex").
zerobas's temporaries are the published TEMPST stack ($F67A, TEMPPT $F678): the top one is popped. cas_ascii_setup
starts exactly at $67D0, so the pinned `jp zb_frestr` goes in front of it (3 B of the $6CF3 pin's pad); zb_frestr sits
in that pad (basic/files.asm). Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


edit("basic/cload.asm", """; --- cas_ascii_setup: prime data blocks 1 AND 2 of an $EA cassette file -------""",
     """; --- FRESTR ($67D0, MSX2 TH ch.2): free a temporary string, for code outside BASIC ------------------------------
; D-FOREIGNBASIC step 1d (2026-12-03): a Disk BASIC handler frees its string argument's temporary through it. The
; body is zb_frestr (basic/files.asm); cas_ascii_setup, which starts here, moved up 3 B.
                ds      $67D0 - $, $00
frestr_ent:     jp      zb_frestr           ; $67D0

; --- cas_ascii_setup: prime data blocks 1 AND 2 of an $EA cassette file -------""")
edit("basic/files.asm", """; zb_error -- ERROR ($406F, basic/interp.asm)""", """; zb_frestr -- FRESTR ($67D0, basic/cload.asm) for code outside BASIC: VALTYP ($F663) must be 3 (else Type mismatch,
; as the reference); DAC+2 = a string descriptor; if it is the top temporary (TEMPPT - 3, the published TEMPST stack)
; it is popped. out: HL = the descriptor. Clobbers A, DE. (D-FOREIGNBASIC step 1d, 2026-12-03)
zb_frestr:
                ld      a,(FACTYP)
                cp      3
                jp      nz,type_mismatch_error
                ld      hl,(TEMPPT)
                dec     hl
                dec     hl
                dec     hl                  ; HL = the top temporary's slot
                ld      de,(DAC+2)          ; DE = the descriptor
                or      a
                sbc     hl,de
                ex      de,hl               ; HL = the descriptor
                ret     nz                  ; not the top temporary: nothing to free
                ld      (TEMPPT),hl         ; popped: TEMPPT := its slot
                ret
; zb_error -- ERROR ($406F, basic/interp.asm)""")
print("edited")
