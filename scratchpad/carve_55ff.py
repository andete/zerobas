#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Room in the $55FF..$5C11 region (2026-12-03): twelve carves from a read-only reviewer's list, each re-read against its
callers (its items 2, 4-13, 18; left out: 1 -- a new fall-through into dout_write that moves a knife's plant text --,
3 -- a 36 B rewrite of a 24-bit borrow --, 14, 15, and the two that move an `ei`). 27 B predicted. Anchored on
text; a real build, the pads printed."""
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
# 2: dwr_copy's length from the ldir's end (6 B)
edit("""                ldir
                ld      hl, 256
                bit     0, (ix+34)
                jr      z, dwr_len
                inc     h                   ; + the first half
dwr_len:
                ld      (FWR_BUFLEN), hl""", """                ldir
                ld      hl, -FAT_DBUF
                add     hl, de              ; 256, or 512 with the first half (DE = FAT_DBUF(+256) + 256; 6 B)
                ld      (FWR_BUFLEN), hl""")
# 4 + 5: hfa_divd's first cluster from FAT_FIRSTCLUS (set_first's source, set_rr between) and the walk by djnz (6 B)
edit("""                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                ld      a, c
hfa_walk:
                or      a
                jr      z, hfa_clus
                push    af
                call    fat_next_cluster    ; HL = the next cluster
                pop     af
                dec     a
                jr      hfa_walk
hfa_clus:""", """                ld      hl, (FAT_FIRSTCLUS) ; = the row's DOUT_FIRST (set_first above; 3 B)
                ld      b, c                ; C clusters on (C <= 127: inc b cannot wrap; 3 B)
                inc     b
                jr      hfa_wn
hfa_walk:
                call    fat_next_cluster    ; HL = the next cluster (BC kept)
hfa_wn:
                djnz    hfa_walk
hfa_clus:""")
# 6 + 9: hcc_entry's root_pos_ix and ix_fwr_first; 9 at dout_write too (3 + 2 B)
edit("""hcc_entry:
                ld      a, (ix+25)
                call    root_pos
                ld      (FWR_DIRSEC), de
                ld      (FWR_DIROFF), hl
                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                ld      (FWR_FIRST), hl
""", """hcc_entry:
                call    root_pos_ix
                ld      (FWR_DIRSEC), de
                ld      (FWR_DIROFF), hl
                call    ix_fwr_first
""")
edit("""                ld      (FWR_CLUS), hl
                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                ld      (FWR_FIRST), hl
                call    dwr_secidx""", """                ld      (FWR_CLUS), hl
                call    ix_fwr_first
                call    dwr_secidx""")
edit("""                call    fcb_fatst           ; the chain and the size, from the FCB
                ld      a, (ix+25)          ; the entry's root index
                call    root_pos
""", """                call    fcb_fatst           ; the chain and the size, from the FCB
                call    root_pos_ix         ; the entry's root index (ix+25)
""")
edit("""; (2026-11-10): the same arithmetic stood inline in close_read and wfs_geom.
root_pos:""", """; (2026-11-10): the same arithmetic stood inline in close_read and wfs_geom.
; root_pos_ix / ix_fwr_first -- 2026-12-03 (3 + 2 B): A := the FCB row's +25 (its root index) first; FWR_FIRST := the
; row's DOUT_FIRST (HL = it). The code above ends in `ret`: nothing falls in.
ix_fwr_first:
                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                ld      (FWR_FIRST), hl
                ret
root_pos_ix:
                ld      a, (ix+25)
root_pos:""")
# 7: dk_clus through set_first's tail (3 B)
edit("""                ld      hl, (FWR_FIRST)
                ld      (ix+DOUT_FIRST), l
                ld      (ix+DOUT_FIRST+1), h
                ld      l, (ix+33)""", """                ld      hl, (FWR_FIRST)
                call    set_hl_first        ; (3 B)
                ld      l, (ix+33)""")
edit("""set_first:
                ld      hl, (FAT_FIRSTCLUS)
                ld      (ix+DOUT_FIRST), l""", """set_first:
                ld      hl, (FAT_FIRSTCLUS)
set_hl_first:                               ; (dk_clus: HL = FWR_FIRST)
                ld      (ix+DOUT_FIRST), l""")
# 8: two `ld c,11 / ldir` (B = 0) -> ldir_11 (2 B)
edit("""                ld      hl,DISK_FCB_NAME
                ld      c,11
                ldir                        ; +11: the destination pattern""", """                ld      hl,DISK_FCB_NAME
                call    ldir_11             ; +11: the destination pattern""")
edit("""                ld      de,DISK_FCB_NAME
                ld      c,11                ; (B = 0 after the ldir)
                ldir                        ; the destination pattern, afresh""", """                ld      de,DISK_FCB_NAME
                call    ldir_11             ; the destination pattern, afresh (HL = SP+11 taken before the call)""")
# 10: close_read's -3 (1 B)
edit("""                jr      c, cr_end           ; (A $FF)
                ld      de, -3
                add     hl, de              ; HL = the FCB + 22 (its time)""", """                jr      c, cr_end           ; (A $FF)
                dec     hl
                dec     hl
                dec     hl                  ; HL = the FCB + 22 (its time)""")
# 11: fac_mag32's `or a` (both ways into fmg_next have CF = 0; exx / djnz keep it) (1 B)
edit("""fmg_next:
                exx
                djnz    fmg_dig
                exx
                or      a                   ; CF = 0
                ret""", """fmg_next:
                exx
                djnz    fmg_dig
                exx                         ; CF = 0: `jr nc` / `or e` on both ways in (1 B)
                ret""")
# 12: dout_blk's loop `or a` (xor a, then jr nc) (1 B)
edit("""                xor     a
dbk_ch:
                or      a
                sbc     hl, de""", """                xor     a                   ; (CF = 0 here and at every loop-back: 1 B)
dbk_ch:
                sbc     hl, de""")
# 13: dwr_keep's `or a` after `or e` (1 B)
edit("""                jr      z, dk_clus          ; the first cluster: its index stays 0
                or      a
                sbc     hl, de""", """                jr      z, dk_clus          ; the first cluster: its index stays 0 (CF = 0 from the or e)
                sbc     hl, de""")
# 18: hkmi_ovf through HL (1 B)
edit("""hkmi_ovf:
                ld      a,(FPERR)
                or      a
                jr      nz,hkmi_zero        ; an earlier error wins
                inc     a
                ld      (FPERR),a           ; 1 = Overflow -> ERR 6, deferred""", """hkmi_ovf:
                ld      hl,FPERR            ; (HL: hkmi_zero loads it; 1 B)
                ld      a,(hl)
                or      a
                jr      nz,hkmi_zero        ; an earlier error wins
                inc     a
                ld      (hl),a              ; 1 = Overflow -> ERR 6, deferred""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
