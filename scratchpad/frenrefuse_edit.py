#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BDOSCARRY's last case (2026-12-02): FREN refusing a name that exists answers A $FF with the carry CLEAR (F $44,
both references, XB2 13) -- a fren_refuse exit beside fren_miss -- and its 5 B before $4E4B: lsec_chs's second
DSK_MEDIA load (A still holds it) and fr_entry's bound tested against FAT_FIRSTDATA (fat_rootsecs is FIRSTDATA -
FIRSTROOT). The read-only reviewer's rows 3 and 4, re-read here. Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

F = "disk/fat.asm"
EDITS = [
    ("""                ld      e, 0
                ld      a, (DSK_MEDIA)
                rra                         ; bit 0: two sides?
""", """                ld      e, 0
                rra                         ; bit 0: two sides? (A = DSK_MEDIA still: nothing above writes A --
                                            ; D-DISKCARVE 2026-12-02, 3 B)
"""),
    ("""                push    hl
                call    fat_rootsecs
                pop     de
                scf
                sbc     hl, de              ; Cy: past the root (sector >= rootsecs)
""", """                ex      de, hl              ; DE = the sector within the root (D-DISKCARVE 2026-12-02: the bound
                ld      hl, (FAT_FIRSTROOT) ; is FAT_FIRSTDATA, fat_rootsecs' own difference undone, 2 B)
                add     hl, de
                ex      de, hl              ; DE = the sector
                ld      hl, (FAT_FIRSTDATA)
                scf
                sbc     hl, de              ; Cy: past the root (sector >= FAT_FIRSTDATA)
"""),
]
s = open(os.path.join(carve_apply.REPO, F)).read()
for old, new in EDITS:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:50]!r}")
    s = s.replace(old, new)
# fr_entry's old tail after the bound: the FIRSTROOT add is done above, and `or a` is dead (Cy = 0 past `jr c`)
old = """                jr      c, fre_out
                ld      hl, (FAT_FIRSTROOT)
                add     hl, de
                ex      de, hl              ; DE = the sector
                ld      hl, (FAT_DIRSEC)
                or      a
                sbc     hl, de
"""
if s.count(old) != 1:
    sys.exit(f"REFUSED: fr_entry tail x{s.count(old)}")
s = s.replace(old, """                jr      c, fre_out
                ld      hl, (FAT_DIRSEC)
                sbc     hl, de              ; (Cy = 0: the `jr c` above)
""")
old = """fren_miss:
                call     clr_f306   ; M20 dispatcher-flag rule
                scf
                ld      a, $FF
                ret
"""
if s.count(old) != 1:
    sys.exit("REFUSED: fren_miss")
s = s.replace(old, """; fren_refuse -- D-BDOSCARRY (2026-12-02): FREN refusing a name that EXISTS answers A $FF with the carry CLEAR -- F $44,
; clr_f306's flags -- on both references (docs/bdos/FILES.md R-BF-RENEX, XB2 13); a not-found answer sets it (fren_miss).
fren_refuse:
                call     clr_f306
                jr      frm_ff
fren_miss:
                call     clr_f306   ; M20 dispatcher-flag rule
                scf
frm_ff:
                ld      a, $FF
                ret
""")
old = """                add     hl, sp
                ld      sp, hl
                jp      fren_miss
"""
if s.count(old) != 1:
    sys.exit(f"REFUSED: fw_refuse x{s.count(old)}")
s = s.replace(old, """                add     hl, sp
                ld      sp, hl
                jp      fren_refuse         ; the name exists: A $FF, carry CLEAR (D-BDOSCARRY)
""")
open(os.path.join(carve_apply.REPO, F), "w").write(s)
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x4C29, 0x4E4B)})
