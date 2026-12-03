#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 2's room (2026-12-03), from a read-only review, each re-read against its code:
  $75A5 (hk_dskf's region): get_rr at WRBLK's two RR loads (HL reloaded / stored straight after), dbuf_flush's
         `ld hl,0 / ld (DBUF_DIRTY),hl` -> call dbuf_drop (HL reloaded just after), dsel_keep's pops -> jr dbf_out
         (the same pops, the same order, then ret).
  $4E4B: dsk_chan_ok's fail -> jp hof_bfn (the same 52 store; drops the return by `pop hl` -- A rewritten, hfm_fail
         reads neither HL nor the flags), fopen's +28..+31 stores -> call wzp_c28 (wzp_seed's tail: the same stores,
         A = 0 and an `xor a`'s flags back; WRBLK_CURVALID := 0 too, read only inside WRBLK, which clears it).
Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


K = "disk/kernel.asm"
before = carve_apply.pads()
edit(K, """                ld      l, (ix+33)          ; D-DISKREREAD (2026-11-26): the low word through HL
                ld      h, (ix+34)          ; (reloaded just below), 3 B
                ld      (WRBLK_REC), hl""", """                call    get_rr              ; the low word through HL (reloaded just below) -- D-FOREIGNBASIC's room
                ld      (WRBLK_REC), hl""")
edit(K, """                ld      l, (ix+33)          ; D-DISKREREAD (2026-11-26): straight into L / H, not
                ld      h, (ix+34)          ; through A (reloaded below), 2 B
                ld      de, (WRBLK_REQ)""", """                call    get_rr              ; straight into HL (reloaded below) -- D-FOREIGNBASIC's room
                ld      de, (WRBLK_REQ)""")
edit(K, """                jr      z, dbf_out
                ld      hl, 0
                ld      (DBUF_DIRTY), hl
                ld      hl, FAT_DBUF""", """                jr      z, dbf_out
                call    dbuf_drop           ; DBUF_DIRTY := 0 (HL kept; reloaded below) -- D-FOREIGNBASIC's room
                ld      hl, FAT_DBUF""")
edit(K, """                call    dsel_bdos
                pop     bc
                pop     de
                pop     hl
                ret
; p1n_tmpl""", """                call    dsel_bdos
                jr      dbf_out             ; pop bc / de / hl, ret (D-FOREIGNBASIC's room)
; p1n_tmpl""")
edit(K, """                ret     c
                pop     af                  ; not returning: the OPEN fails here
                ld      a, 52
                ld      (DISKOP_ERR), a
                jp      hfm_fail            ; (sited in the $4E4B pad for room)""", """                ret     c
                jp      hof_bfn             ; 52 pending, our return dropped, hfm_fail (disk/fat.asm; D-FOREIGNBASIC's room)""")
edit("disk/fat.asm", """                call    set_first           ; +26 / +27, HL = it (2026-12-03, 6 B)
                ld      (ix+28), l
                ld      (ix+29), h
                ; +30/31 relloc = 0 (D-DISKREREAD: through A, 1 B; fat_open sets its own)
                xor     a
                ld      (ix+30), a
                ld      (ix+31), a
""", """                call    set_first           ; +26 / +27, HL = it (2026-12-03, 6 B)
                call    wzp_c28             ; +28/29 := it, +30/31 := 0, A = 0 (disk/pageenv.asm; D-FOREIGNBASIC's
                                            ; room: WRBLK_CURVALID := 0 too, read only inside WRBLK, which clears it)
""")
edit("disk/pageenv.asm", """                call    wrblk_set_wrfirst   ; HL = FAT_FIRSTCLUS
                ld      (ix+28), l""", """                call    wrblk_set_wrfirst   ; HL = FAT_FIRSTCLUS
wzp_c28:                                    ; (an FCB's cluster cache := HL / 0 -- fopen's too, D-FOREIGNBASIC)
                ld      (ix+28), l""")
ok = carve_apply.build()
after = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED")
for k in sorted(set(before) | set(after)):
    if before.get(k) != after.get(k):
        print(hex(k), before.get(k), "->", after.get(k))
