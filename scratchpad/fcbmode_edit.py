#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC, the boot order (2026-12-03): BASIC's FCB #0 / #1 mode bytes := 0 at our H.RUNC claims.

Measured (scratchpad/AE_bootgap_vg.out vs AE_bootgap_ref.out, VG-8020): after our last claim both FCBs held $FF
from the RAM's power-on fill; when H.RUNC returned, MS-BASIC's start-up "closed" #1 and #0 as open files -- H.GEND
twice, each ~5 s with interrupts off, the cassette motor on and its output toggling (PPI port C, $AA) -- 10 s
before BASIC's banner. The NMS 1200 leaves both mode bytes 0 at each of its claims.
NOT at INIT's claim: FCB #1 then lies on the live boot-scan stack ($F08C, under H.RUNC's SP $F09A) -- writing it
hung the boot (scratchpad/AE_bootfix_vg.out, the first attempt). FCB #0 ($EF83 then) is below it: zeroed at every
claim inside layout_rebuild; FCB #1 only by the last claim (hrunc_h's tail), through DE, which layout_rebuild now
returns as FCB #1 (its -5 / -200 steps go through BC).
Room, 7 B (+1 spare) for the $75A5 region: iw_fail (+ wz_out, its last `pop hl / ret`) to the $607B pad, its
three jr -> jp (4 B); ff_endmark / ff_notfound to the $4775 pad, its jr -> jp (3 B); FORMAT's `ld de,0 / xor a`
-> `xor a / ld d,a / ld e,a` (1 B). Anchored; every anchor checked before anything is written."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def get(p):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    return files[p]


def rep(p, old, new):
    s = get(p)
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


K = "disk/kernel.asm"
# --- layout_rebuild: FCB #0's mode at every claim; DE = FCB #1 out -----------------------------------------------
rep(K, """                ld      (HIMEM), hl
                ld      de, -265
                add     hl, de              ; FCB #1
                push    hl
                add     hl, de              ; FCB #0 (HIMEM - $212)
                push    hl
                ld      bc, 9
                add     hl, bc
""", """                ld      (HIMEM), hl
                ld      bc, 9               ; (B = 0: FCB #0's mode below)
                ld      de, -265
                add     hl, de              ; FCB #1
                push    hl
                add     hl, de              ; FCB #0 (HIMEM - $212)
                ld      (hl), b             ; its mode := 0, closed (D-FOREIGNBASIC 2026-12-03: the RAM's $FF fill
                push    hl                  ; read as an open file; FCB #1's is hrunc_h's -- see there)
                add     hl, bc
""")
rep(K, """                ld      (hl), d             ; HL = FILTAB + 3
                ld      de, -5
                add     hl, de
                ld      (MEMSIZ), hl        ; FILTAB - 2
                ld      de, -200
                add     hl, de
                ld      (STKTOP), hl
""", """                ld      (hl), d             ; HL = FILTAB + 3; DE = FCB #1, kept to the end (hrunc_h's tail)
                ld      bc, -5
                add     hl, bc
                ld      (MEMSIZ), hl        ; FILTAB - 2
                ld      bc, -200
                add     hl, bc
                ld      (STKTOP), hl
""")
rep(K, """; moves an MS-BASIC host's layout out of the claim. Clobbers AF? no: BC, DE, HL.""",
    """; moves an MS-BASIC host's layout out of the claim. Clobbers AF? no: BC, DE, HL. Out: DE = FCB #1; FCB #0's mode
; byte is 0 (D-FOREIGNBASIC 2026-12-03, scratchpad/AE_bootgap_vg.out: MS-BASIC's start-up closes a non-0 one).""")
# --- hrunc_h's tail: the last claim, then FCB #1's mode ----------------------------------------------------------
rep(K, """                call    init_p2             ; MSX-DOS: no return. Otherwise BASIC is next --
                pop     hl
""", """                call    init_p2             ; MSX-DOS: no return. Otherwise BASIC is next --
                pop     hl
                call    layout_rebuild      ; the last claim
                xor     a
                ld      (de), a             ; FCB #1's mode := 0 (closed). D-FOREIGNBASIC (2026-12-03): it held the
                ret                         ; RAM's $FF fill, and when H.RUNC returned MS-BASIC's start-up "closed"
                                            ; #1 and #0 as cassette files -- 5 s each, interrupts off, the motor on
                                            ; (scratchpad/AE_bootgap_vg.out); the NMS 1200 leaves both 0 at each
                                            ; claim (AE_bootgap_ref.out). Not in layout_rebuild: at INIT's claim
                                            ; FCB #1 lies on the boot-scan stack (writing it hung the boot).
""")
rep(K, """                                            ; -- so the last claim, and back to H.RUNC's caller (falls into layout_rebuild:
                                            ; its `jr` there jumped 0 bytes -- D-DISKCARVE 2026-12-02)
""", "")
# --- iw_fail (+ wz_out) to the $607B pad --------------------------------------------------------------------------
rep(K, """iw_fail:
                pop     hl                  ; drop the copy's frame and the read-back flag;
                pop     hl                  ; A and Cy = 1 are the failed transfer's
                pop     hl
                pop     hl
                ret
""", """; (iw_fail moved in front of the $607B pin, 2026-12-03: room before $75A5 for the FCB mode bytes)
""")
rep(K, """wz_out:
                pop     hl
                ret
""", """; (wz_out -- `pop hl / ret` -- is iw_fail's last two instructions now, in front of the $607B pin, 2026-12-03)
""")
rep(K, """                jr      nz, wz_out          ; its own error, A kept""",
    """                jp      nz, wz_out          ; its own error, A kept (jp: in front of $607B since 2026-12-03)""")
s = get(K)
if s.count("                jr      c, iw_fail\n") != 2:
    sys.exit("REFUSED: iw_fail jr x%d" % s.count("                jr      c, iw_fail\n"))
files[K] = s.replace("                jr      c, iw_fail\n", "                jp      c, iw_fail          ; (jp: in front of $607B)\n")
rep(K, """                or      a
                ret
                ds      $607B - $, $00
""", """                or      a
                ret
; iw_fail -- the image writer's failure exit (img_wr, below $75A5): the copy's frame and the read-back flag
; dropped; A and Cy = 1 are the failed transfer's. Moved here 2026-12-03 (room before $75A5, the FCB mode bytes).
iw_fail:
                pop     hl
                pop     hl
                pop     hl
wz_out:                                     ; (wrrnd's zero-fill exit: `pop hl / ret`, the same bytes)
                pop     hl
                ret
                ds      $607B - $, $00
""")
# --- FORMAT: DE = 0 through A ------------------------------------------------------------------------------------
rep(K, """                ld      c, (ix+5)           ; the media ID: DSKIO seats the sectors by it
                ld      de, 0
                xor     a
                scf
""", """                ld      c, (ix+5)           ; the media ID: DSKIO seats the sectors by it
                xor     a
                ld      d, a
                ld      e, a                ; DE = 0 (2026-12-03: 1 B for the FCB mode bytes)
                scf
""")
# --- ff_endmark / ff_notfound to the $4775 pad -------------------------------------------------------------------
B = "basic/fat-prim-body.inc"
rep(B, """                jr      z, ff_endmark       ; $00 = end of directory""",
    """                jp      z, ff_endmark       ; $00 = end of directory (jp: in front of $4775, disk/fat.asm)""")
rep(B, """ff_endmark:
                pop     hl
                pop     bc
ff_notfound:
                scf
                ret
""", """; (ff_endmark / ff_notfound moved in front of the disk ROM's $4775 pin, disk/fat.asm, 2026-12-03: room before $75A5)
""")
F = "disk/fat.asm"
rep(F, """pg0_mainrom_out:
                ld      a, (PG_SV_A8)
                out     ($A8), a
                ret
                ds      $4775 - $, $00
""", """pg0_mainrom_out:
                ld      a, (PG_SV_A8)
                out     ($A8), a
                ret
; ff_endmark -- fat_find's end-of-directory exit (basic/fat-prim-body.inc): the entry's frame dropped, Cy = 1 not
; found. Moved here 2026-12-03 (room before $75A5, the FCB mode bytes).
ff_endmark:
                pop     hl
                pop     bc
ff_notfound:
                scf
                ret
                ds      $4775 - $, $00
""")
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
