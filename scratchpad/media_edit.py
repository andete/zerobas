#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKIOMEDIA (2026-12-02): the $4010 DSKIO refuses a media byte below $F8 (A 12, Cy 1), as the CF-3300 -- zerobas's
own callers (C 0: "keep the media") call dskio, not $4010. Room before $4FB8 from the third read-only reviewer pass,
each row re-read here: R2-2 (bdos_setdta_body's second store through setdta_cache_body), R2-3 (fat_media's BPB writer
by a shared fmd_02c), R2-4 (co_ctl's `or a` after const_body: its `sbc a,a` already sets Z), R2-5 (wr_sbuf's hold
clear through dbuf_drop). Anchored; refuses on a missing / non-unique anchor; a real build, the pad printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:60]!r}")
    open(p, "w").write(s.replace(old, new))


K = "disk/kernel.asm"
edit(K, """bdos_setdta_body:
                ld      (BDOS_DTA), de
                ld      (DOS_DTAPTR), de
                ret
""", """bdos_setdta_body:
                ld      (BDOS_DTA), de
                jp      setdta_cache_body   ; ($F23D) := DE; ret (D-DISKCARVE 2026-12-02, 2 B)
""")
edit(K, """                call    const_body          ; A = $FF a key is pending (B / C / D / E / HL kept)
                or      a
                jr      z, co_out
""", """                call    const_body          ; A = $FF a key is pending (B / C / D / E / HL kept; Z iff none:
                jr      z, co_out           ; its `sbc a,a` -- D-DISKCARVE 2026-12-02, 1 B)
""")
edit(K, """wr_sbuf:
                ld      hl, 0               ; D-WPFILE (a) S4: WRBLK / WRRND write the buffer: a held sector can only
                ld      (DBUF_DIRTY), hl    ; be THIS one (their read passed dbuf_chk) -- the write covers it
""", """wr_sbuf:
                call    dbuf_drop           ; D-WPFILE (a) S4: WRBLK / WRRND write the buffer: a held sector can only
                                            ; be THIS one (their read passed dbuf_chk) -- the write covers it (3 B)
""")
edit(K, """                ld      hl, FAT_MBUF + 11   ; D-WPFILE (a) S2
                ld      (hl), 0
                inc     hl
                ld      (hl), 2             ; +11 bytes per sector, $0200
                inc     hl
                call    fmd_copy            ; +13 sectors per cluster
                ld      (hl), 1
                inc     hl
                ld      (hl), 0             ; +14 reserved sectors, 1
                inc     hl
                ld      (hl), 2             ; +16 FATs, 2
                inc     hl
                call    fmd_copy0           ; +17 root entries
                call    fmd_copy
                call    fmd_copy            ; +19 total sectors
                ld      a, c
                add     a, $F8
                ld      (hl), a             ; +21 the media ID
                inc     hl
                ; --- intentional fall-through: +22 sectors per FAT ---
fmd_copy0:
                call    fmd_copy            ; one byte from the entry, a 0 above it
                ld      (hl), 0
                inc     hl
                or      a                   ; CF = 0
                ret
fmd_copy:
""", """                ld      hl, FAT_MBUF + 11   ; D-WPFILE (a) S2
                call    fmd_02c             ; +11 $0200 bytes per sector, +13 sectors per cluster
                ld      (hl), 1
                inc     hl                  ; +14 reserved sectors, 1
                call    fmd_02c             ; +15 0 (its high byte), +16 FATs 2, +17 root entries
                ld      (hl), 0
                inc     hl                  ; +18 root entries' high byte
                call    fmd_copy
                call    fmd_copy            ; +19 total sectors
                ld      a, c
                add     a, $F8
                ld      (hl), a             ; +21 the media ID
                inc     hl
                call    fmd_copy            ; +22 sectors per FAT
                ld      (hl), 0             ; +23
                ret                         ; CF = 0: nothing from the `sub $F8` on sets it (D-DISKCARVE 2026-12-02, 5 B)
fmd_02c:
                ld      (hl), 0
                inc     hl
                ld      (hl), 2
                inc     hl
fmd_copy:
""")
edit(K, """dskio_ext:
                jp      nc, dskio           ; a read
                push    af
                call    img_inval
                pop     af                  ; Cy = 1 again: the write
                jp      dskio
""", """dskio_ext:
                push    af                  ; Cy = the direction
                ld      a, c                ; 🔨 D-DSKIOMEDIA (2026-12-02): a media byte below $F8 is refused, A 12,
                cp      $F8                 ; Cy 1, B as asked -- the CF-3300's, with a disk or without
                jr      c, dxe_bad          ; (scratchpad/AE_media_sweep.out). zerobas's own C 0 calls go to dskio.
                pop     af
                push    af
                call    c, img_inval        ; a write: the image first
                pop     af
                jp      dskio
dxe_bad:
                pop     af
                ld      a, 12
                scf
                ret
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x4FB8,)})
