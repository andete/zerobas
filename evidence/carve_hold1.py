#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BLKIOPERCALL's room (2026-12-02): ten carves in the $607B..$75A5 region, from a read-only reviewer's list, each
re-read against its callers before applying (the ledger is in the item): 27 B for the WRBLK held sector (~31 B).
Anchored on text, refusing a missing or non-unique anchor; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
# C1 wroe_incluster, 6 B: wf_walk's test (CF iff not a data cluster) for the two-step one
edit(K, """                ld      hl, (FAT_CURCLUS)
                ld      de, 2
                or      a
                sbc     hl, de
                jr      c, wroe_need_extend ; cluster < 2 (free / empty file)
                add     hl, de              ; D-DISKREREAD (2026-11-26): HL = the cluster again (the
                                            ; sbc did not borrow), not a reload, 2 B
                call    hl_cmp_eoc
                jr      c, wroe_have_valid  ; cluster < $0FF8; else end-of-chain, falling into
                                            ; wroe_need_extend (D-DISKREREAD: one `jr`, not two, 2 B)
""", """                ld      hl, (FAT_CURCLUS)
                dec     hl
                dec     hl
                ld      de, -$0FF6
                add     hl, de              ; NC iff a data cluster (2 .. $0FF7) -- wf_walk's test
                jr      nc, wroe_have_valid ; else free / empty (< 2) or the end, falling into
                                            ; wroe_need_extend (D-BLKIOPERCALL's room, 2026-12-02: 6 B)
""")
# C2 fdl_free, 4 B
edit("basic/fat-delete-body.inc", """                ld      a, h
                or      a
                jr      nz, fdl_hi
                ld      a, l
                cp      2
                jr      c, fdl_done         ; cluster 0/1 -> nothing more to free
                jr      fdl_isdata          ; 2..255 -> data cluster
fdl_hi:
                cp      $0F
""", """                ld      a, l
                and     $FE
                or      h
                jr      z, fdl_done         ; cluster 0/1 -> nothing more to free
                ld      a, h                ; (D-BLKIOPERCALL's room, 2026-12-02: 4 B)
                cp      $0F
""")
# C4 / C5 / C6 hdl_walk, 6 B
edit(K, """                ld      a,b                 ; past END it is never used)
                or      a
                jr      nz,hw_link
                ld      a,c
                cp      2
                jr      c,hw_ok             ; fewer than 2 left: EOF in the link
""", """                ld      a,c                 ; past END it is never used)
                and     $FE
                or      b
                jr      z,hw_ok             ; fewer than 2 left: EOF in the link
""")
edit(K, """                jr      z,hw_scan           ; a body of $FFFF: scanned, as hdl_line's
                cp      4
                jr      c,hw_eof            ; header + body >= 64 KB: past END
hw_cmp:         ex      de,hl
                ld      h,b
                ld      l,c
                or      a
                sbc     hl,de
""", """                jr      z,hw_scan           ; a body of $FFFF: scanned, as hdl_line's
                jr      c,hw_eof            ; (L < 3: cp 3's carry) header + body >= 64 KB: past END
hw_cmp:         ex      de,hl               ; (Cy = 0 on both ways in: `or a` / cp 3 with L > 3)
                ld      h,b
                ld      l,c
                sbc     hl,de
""")
# C7 wpe_fresh, 3 B
edit(K, """                ld      hl, (FAT_FIRSTCLUS)
                ld      a, h
                or      a
                jr      nz, wpe_seek
                ld      a, l
                cp      2
                jr      c, wpe_head
wpe_seek:
""", """                ld      hl, (FAT_FIRSTCLUS)
                ld      a, l
                and     $FE
                or      h
                jr      z, wpe_head         ; cluster 0 / 1: empty
wpe_seek:
""")
# C8 cinl_ctl tail, 3 B
edit(K, """                jp      cinl_getchar        ; ^R: nothing
cc_prn:         sub     $0E                 ; ^N 0, ^P 2 (no borrow: CF = 0)
                rra                         ; ^N 0, ^P 1 -- the CF-3300's values
                ld      (PRN_ECHO), a
                jp      cinl_getchar
cc_skip:        call    innoe_body          ; ^X: the next key goes too
                jp      cinl_getchar
cc_erase:       ld      hl, CONIN_COUNT     ; ^U / ESC: un-echo and drop every stored key
                ld      a, (hl)
                or      a
                jp      z, cinl_getchar
""", """cc_get:         jp      cinl_getchar        ; ^R: nothing
cc_prn:         sub     $0E                 ; ^N 0, ^P 2 (no borrow: CF = 0)
                rra                         ; ^N 0, ^P 1 -- the CF-3300's values
                ld      (PRN_ECHO), a
                jr      cc_get
cc_skip:        call    innoe_body          ; ^X: the next key goes too
                jr      cc_get
cc_erase:       ld      hl, CONIN_COUNT     ; ^U / ESC: un-echo and drop every stored key
                ld      a, (hl)
                or      a
                jr      z, cc_get
""")
# C10 dbuf_chk, 2 B
edit(K, """dck_flush:
                call    dbuf_flush
dck_go:
                pop     hl
                ret
""", """dck_go:
                pop     hl
                ret
dck_flush:
                pop     hl                  ; dbuf_flush keeps HL / DE: the same exit (2 B)
""")
# C12 dpb_geo, 2 B
edit(K, """                ld      a, (hl)
                ld      (FAT_NUMFATS), a
                inc     hl
                inc     hl                  ; +12
                ld      de, FAT_FIRSTDATA
                ldi
                ldi                         ; FIRSTDATA; HL = +14
""", """                ld      a, (hl)             ; NUMFATS, stored after FIRSTDATA: DE ends on it (2 B)
                inc     hl
                inc     hl                  ; +12
                ld      de, FAT_FIRSTDATA
                ldi
                ldi                         ; FIRSTDATA; HL = +14
                ld      (de), a             ; FAT_NUMFATS
    IF FAT_NUMFATS - FAT_FIRSTDATA - 2
                db      DPB_GEO_NUMFATS_MUST_FOLLOW_FIRSTDATA
    ENDIF
""")
# C14 fsize, 1 B
edit(K, """                ld      b, 7
fsize_shift:
                srl     d
                rr      e
                rr      h
                rr      l
                djnz    fsize_shift
""", """                add     hl, hl              ; (DE:HL << 1) >> 8 = DE:HL >> 7: B = 0 from `ld bc, 127`
                rl      e                   ; (D-BLKIOPERCALL's room, 2026-12-02: 1 B, no loop)
                rl      d
                ld      l, h
                ld      h, e
                ld      e, d
                ld      d, b
                rl      d                   ; D = bit 31
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
