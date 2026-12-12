#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WRZERHL (2026-12-03): WRZER writes 128-byte records whatever the FCB's record size, and keeps +15 (+14 ends 0) --
the references' (R-BK-ROUND2 / ROUND4; separated on the CF-3300: scratchpad/AE_wzhl_v1.out / v2.out). The $47D1 entry
goes to wrz_ent: +15 := 0 for the call (wrrnd_body clears +14; RS 0 is 128), restored after (A, F, HL kept). Room in
$50E0..$53A7 from a read-only reviewer's list, each re-read (its items 1, 2, 3, 4, 6, 8: 20 B). Anchored; a real build."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"


def edit(old, new, path=K):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
# 1: dsm_p1_pre (5 B)
edit("""dsm_p1_pre:
                push    hl
                ld      de, (DOS_DTAPTR)
                ld      (P1_DEST), de       ; the real DTA
                ld      de, FAT_MBUF + 256  ; D-WPFILE (a) S1: the directory buffer's other half
                or      a
                sbc     hl, de              ; CF: the entry is in the first half
                ld      hl, FAT_MBUF + 256
                jr      c, dpp_set
                ld      hl, FAT_MBUF
dpp_set:
                ld      (DOS_DTAPTR), hl    ; the fill goes to the scratch
                pop     hl
                ret""", """dsm_p1_pre:
                ld      de, (DOS_DTAPTR)
                ld      (P1_DEST), de       ; the real DTA
                ld      de, FAT_MBUF + 256  ; D-WPFILE (a) S1: the directory buffer's other half
                or      a
                sbc     hl, de              ; CF: the entry is in the first half
                add     hl, de              ; HL back (the carry is the sbc's; 2026-12-03, 5 B)
                jr      c, dpp_set
                dec     d                   ; FAT_MBUF (+256 - 256)
dpp_set:
                ld      (DOS_DTAPTR), de    ; the fill goes to the scratch
                ret""")
# 2: dsm_p1_post's B = 0 (4 B)
edit("""                push    hl
                ld      bc, 13
                add     hl, bc
                ld      a, (hl)             ; the attribute (+13)
                ld      (hl), 0
                dec     hl
                ld      (hl), a             ; -> +12
                inc     hl
                inc     hl
                inc     hl
                ld      (hl), 0             ; +15: no record count in the raw form
                pop     hl
                inc     hl                  ; from +1
                inc     de                  ; to DTA+1
                ld      bc, 32
                jp      P1_BLIT""", """                push    hl
                ld      c, 13               ; (B = 0 from the `ld bc, 33` above; 2026-12-03, 4 B)
                add     hl, bc
                ld      a, (hl)             ; the attribute (+13)
                ld      (hl), b
                dec     hl
                ld      (hl), a             ; -> +12
                inc     hl
                inc     hl
                inc     hl
                ld      (hl), b             ; +15: no record count in the raw form
                pop     hl
                inc     hl                  ; from +1
                inc     de                  ; to DTA+1
                ld      c, 32
                jp      P1_BLIT""")
# 3: hkf_raise is hdg_raise (4 B)
edit("""hkf_raise:
                ld      ix,raise_error
                jp      calbak              ; raises; never returns""", """hkf_raise:
                jp      hdg_raise           ; raises; never returns (the same two instructions; 2026-12-03, 4 B)""")
# 4: hk_field's row through dout_ix (3 B)
edit("""                push    bc
                call    dout_row            ; HL = the channel's row
                push    hl
                pop     ix
                call    rnd_rec""", """                push    bc
                call    dout_ix             ; HL = IX = the channel's row (2026-12-03, 3 B)
                call    rnd_rec""")
edit("""dout_live:
                ld      a, (FCH_ACTIVE)
                call    dout_row""", """dout_live:
                ld      a, (FCH_ACTIVE)
dout_ix:                                    ; (A = the channel: HL = IX = its row)
                call    dout_row""")
# 6: hkd_st through hka_st (2 B)
edit("""hkd_st:
                sbc     a,a             ; CF -> $FF, clear -> 0
                ld      (DISKOP_STATUS),a
                pop     hl              ; HL = the cursor after `s`
                scf                     ; claimed
                ret""", """hkd_st:
                sbc     a,a             ; CF -> $FF, clear -> 0
                pop     hl              ; HL = the cursor after `s`
                jp      hka_st          ; DISKOP_STATUS := A, claimed (2026-12-03, 2 B)""")
# 8: bb_gtime through gtime_body (2 B)
edit("""bb_gtime:
                xor     a                   ; no clock: 00:00:00.00
                ld      b, a
                ld      c, a
                ld      d, a
                ld      e, a
                ld      h, a
                ld      l, a
                ret""", """bb_gtime:
                ld      hl, 0               ; no clock: 00:00:00.00 (2026-12-03: gtime_body's zeros, 2 B)
                jp      gtime_body""")
# the WRZER wrapper
edit("""                ld      a, (ix+35)
                cp      (ix+18)
                ret
                ds      $53A7 - $, $00""", """                ld      a, (ix+35)
                cp      (ix+18)
                ret
; wrz_ent -- the $47D1 WRZER entry. 🔨 D-WRZERHL (2026-12-03): WRZER writes 128-byte records whatever the FCB's record size,
; and keeps +15 (+14 ends 0) -- the references' (docs/bdos/BLOCKS.md R-BK-ROUND2 / ROUND4; separated on the CF-3300:
; scratchpad/AE_wzhl_v1.out, v2.out). wrzer_body's zero fill writes through wrblk_body, whose record size is +14 / +15:
; 384 B records for $0180. +15 := 0 for the call (wrrnd_body clears +14; size 0 is 128), restored after; A, F, HL kept.
wrz_ent:
                call    fcb_ix
                ld      a, (ix+15)
                push    af
                ld      (ix+15), 0
                call    wrzer_body
                pop     bc
                ld      (ix+15), b
                ret
                ds      $53A7 - $, $00""")
edit("k_47D1:         jp      wrzer_body", "k_47D1:         jp      wrz_ent    ", path="disk/fat.asm")
edit("                dw      wrzer_body\n", "                dw      wrz_ent             ; ($28 WRZER: the record-size wrapper, D-WRZERHL)\n")  # the $F37D table
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
