#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 3b (2026-12-03): CHRGTR at its published address $4666 (MSX2 TH ch.2) -- a Disk BASIC statement
handler walks its arguments with it: HL advanced to the next non-blank, A = it, Z = the statement's end (':' or 0), C =
a digit. An instruction starts exactly at $4666 in vst_suffix (basic/vars.asm): a `jr` over the pinned `jp zb_chrgtr`
at $4664, 5 B of the $475A pad; zb_chrgtr in the $6CF3 pad (basic/files.asm). Anchored."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


edit("basic/vars.asm", """vst_suffix:
                cp      '$'
                jr      z,vst_yes
                cp      '%'""", """vst_suffix:
                cp      '$'
                jr      vst_pct             ; (over CHRGTR's pinned entry; jr leaves the flags)
                ; D-FOREIGNBASIC step 3b (2026-12-03): CHRGTR, MS-BASIC's published text walker (MSX2 TH ch.2), for
                ; code outside BASIC -- a Disk BASIC handler parses its statement with it. Body: basic/files.asm.
                ds      $4666 - $, $00
chrgtr_ent:     jp      zb_chrgtr           ; $4666
vst_pct:
                jr      z,vst_yes
                cp      '%'""")
edit("basic/files.asm", """; zb_frestr -- FRESTR ($67D0, basic/cload.asm)""", """; zb_chrgtr -- CHRGTR ($4666, basic/vars.asm) for code outside BASIC: HL advanced past blanks to the next byte, A = it;
; Z = the statement's end (':' or 0), C = a digit '0'..'9' (the TH's contract). Clobbers nothing else.
; (D-FOREIGNBASIC step 3b, 2026-12-03)
zb_chrgtr:
                inc     hl
zc_lp:
                ld      a,(hl)
                cp      ' '
                jr      nz,zc_got
                inc     hl
                jr      zc_lp
zc_got:
                cp      ':'                 ; Z on ':'; NC from ':' up
                ret     nc
                or      a                   ; Z (and P/V, NC) on the end byte -- the VG-8020's F $44
                ret     z
                cp      '0'
                ccf                         ; C on '0'..'9' (F $23, the VG-8020's)
                ret
; zb_frestr -- FRESTR ($67D0, basic/cload.asm)""")
print("edited")
